"""Sistemul de feedback: evaluare pe criterii (apelul 1), indiciu (apelul 2), notă (în cod),
regula pentru „nesigur”. Folosit de scripts/ruleaza_llm.py și de app.py.
"""
import json
from typing import List, Literal

from pydantic import BaseModel, ValidationError

from common import DATA, ROOT, calculeaza_nota
import config

ETICHETA = Literal["indeplinit", "partial", "neindeplinit"]
INCREDERE = Literal["ridicata", "medie", "scazuta"]


class EvalCriteriu(BaseModel):
    id_criteriu: str
    justificare: str
    eticheta: ETICHETA
    incredere: INCREDERE


class EvalRaspuns(BaseModel):
    criterii: List[EvalCriteriu]
    atipic: bool
    motiv_atipic: str


class Indiciu(BaseModel):
    indiciu: str


def _citeste_prompt(nume):
    return (ROOT / "prompts" / f"{nume}.md").read_text(encoding="utf-8")


def _format_criterii(q):
    return "\n".join(f"- {c['id']}: {c['descriere']}" for c in q["criterii"])


def construieste_exemple(intrebari, raspunsuri, split):
    """Textul cu exemplele few-shot. Verifică că provin doar din setul de calibrare."""
    with open(DATA / "exemple_prompt.json", encoding="utf-8") as f:
        exemple = json.load(f)["exemple"]
    seturi = dict(zip(split["id_raspuns"], split["set"]))
    texte = dict(zip(raspunsuri["id_raspuns"], raspunsuri["raspuns"]))
    intr = dict(zip(raspunsuri["id_raspuns"], raspunsuri["id_intrebare"]))
    blocuri = []
    for i, ex in enumerate(exemple, 1):
        rid = ex["id_raspuns"]
        if seturi.get(rid) != "calibrare":
            raise ValueError(f"Exemplul {rid} nu este în setul de calibrare.")
        q = intrebari[intr[rid]]
        iesire = {"criterii": ex["criterii"], "atipic": ex["atipic"], "motiv_atipic": ""}
        blocuri.append(
            f"Exemplul {i}\nÎntrebarea: {q['intrebare']}\nCriterii:\n{_format_criterii(q)}\n"
            f"Răspunsul elevului: „{texte[rid]}”\nEvaluarea corectă:\n{json.dumps(iesire, ensure_ascii=False, indent=1)}"
        )
    return "Exemple (la alte întrebări):\n\n" + "\n\n".join(blocuri)


def evalueaza_criterii(client, q, raspuns, exemple_text, rulare=1, id_raspuns=None):
    """Apelul 1. Întoarce dict cu criterii, atipic, invalid, utilizare."""
    prompt = _citeste_prompt("evaluare").format(
        exemple=exemple_text, intrebare=q["intrebare"], criterii=_format_criterii(q), raspuns=raspuns)
    asteptate = [c["id"] for c in q["criterii"]]
    meta = {"tip": "evaluare", "id_raspuns": id_raspuns, "rulare": rulare, "criterii": asteptate}
    utilizare = {"intrare": 0, "iesire": 0}
    for incercare in range(2):  # o reîncercare dacă ieșirea e invalidă
        text, u, _ = client.genereaza(prompt, EvalRaspuns, cheie_extra=f"rulare={rulare}|incercare={incercare}", meta=meta)
        utilizare = {k: utilizare[k] + u[k] for k in utilizare}
        try:
            ev = EvalRaspuns.model_validate_json(text)
            ids = [c.id_criteriu for c in ev.criterii]
            if sorted(ids) != sorted(asteptate):
                raise ValueError(f"criterii {ids} în loc de {asteptate}")
            return {
                "criterii": {c.id_criteriu: c.model_dump() for c in ev.criterii},
                "atipic": ev.atipic, "motiv_atipic": ev.motiv_atipic,
                "invalid": False, "utilizare": utilizare,
            }
        except (ValidationError, ValueError) as e:
            eroare = str(e)[:200]
    # ieșire invalidă și după reîncercare: criterii neîndeplinite, marcat pentru verificare
    return {
        "criterii": {cid: {"id_criteriu": cid, "justificare": f"Ieșire invalidă: {eroare}",
                           "eticheta": "neindeplinit", "incredere": "scazuta"} for cid in asteptate},
        "atipic": False, "motiv_atipic": "", "invalid": True, "utilizare": utilizare,
    }


def alege_criteriu_lipsa(q, criterii_eval):
    """Cel mai important criteriu care nu e îndeplinit (importanța 1 = cea mai mare)."""
    lipsa = [c for c in q["criterii"] if criterii_eval[c["id"]]["eticheta"] != "indeplinit"]
    if not lipsa:
        return None
    return min(lipsa, key=lambda c: (c["importanta"], criterii_eval[c["id"]]["eticheta"] == "partial"))


def genereaza_indiciu(client, q, raspuns, criteriu, ev_criteriu, id_raspuns=None):
    """Apelul 2: primește doar criteriul lipsă cel mai important."""
    prompt = _citeste_prompt("indiciu").format(
        intrebare=q["intrebare"], raspuns=raspuns, criteriu=criteriu["descriere"],
        eticheta=ev_criteriu["eticheta"], justificare=ev_criteriu["justificare"])
    meta = {"tip": "indiciu", "id_raspuns": id_raspuns}
    text, u, _ = client.genereaza(prompt, Indiciu, cheie_extra="indiciu", meta=meta)
    try:
        return Indiciu.model_validate_json(text).indiciu.strip(), u
    except ValidationError:
        return "", u


def motive_nesigur(rulari):
    """Aplică regula (a) SAU (b) SAU (c) SAU (d) pe lista de evaluări (una pe rulare)."""
    motive = []
    if any(c["incredere"] in config.NESIGUR_INCREDERE for r in rulari for c in r["criterii"].values()):
        motive.append("(a) încredere scăzută")
    if len(rulari) > 1:
        for cid in rulari[0]["criterii"]:
            if len({r["criterii"][cid]["eticheta"] for r in rulari}) > 1:
                motive.append("(b) etichete diferite între rulări")
                break
    if any(r["atipic"] for r in rulari):
        motive.append("(c) răspuns atipic")
    if any(r["invalid"] for r in rulari):
        motive.append("(d) ieșire invalidă")
    return motive


def evalueaza_raspuns(client, q, raspuns, exemple_text, n_rulari=1, cu_indiciu=True, id_raspuns=None):
    """Tot fluxul pentru un răspuns. Eticheta, nota și indiciul se iau din prima rulare;
    celelalte rulări servesc doar la regula (b) și la măsurarea stabilității."""
    rulari = [evalueaza_criterii(client, q, raspuns, exemple_text, rulare=r, id_raspuns=id_raspuns)
              for r in range(1, n_rulari + 1)]
    principal = rulari[0]
    etichete = {cid: c["eticheta"] for cid, c in principal["criterii"].items()}
    nota = calculeaza_nota(etichete, q)
    utilizare = {k: sum(r["utilizare"][k] for r in rulari) for k in ("intrare", "iesire")}

    criteriu_vizat, indiciu = None, ""
    if cu_indiciu:
        criteriu_vizat = alege_criteriu_lipsa(q, principal["criterii"])
        if criteriu_vizat is None:
            indiciu = "Toate ideile cerute sunt prezente în răspuns. Bravo!"
        else:
            indiciu, u = genereaza_indiciu(client, q, raspuns, criteriu_vizat,
                                           principal["criterii"][criteriu_vizat["id"]], id_raspuns=id_raspuns)
            utilizare = {k: utilizare[k] + u[k] for k in utilizare}

    motive = motive_nesigur(rulari)
    return {
        "rulari": rulari,
        "criterii": principal["criterii"],
        "atipic": principal["atipic"],
        "motiv_atipic": principal["motiv_atipic"],
        "nota_propusa": nota,
        "criteriu_vizat": criteriu_vizat["id"] if criteriu_vizat else "",
        "indiciu": indiciu,
        "nesigur": bool(motive),
        "motive_nesigur": motive,
        "utilizare": utilizare,
    }
