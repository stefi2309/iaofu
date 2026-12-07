"""Combină întrebările, răspunsurile, adnotările și predicțiile într-un singur tabel.

Folosit de explorare.py (pagina Streamlit) și de scripts/exporta_tabel.py (CSV).
"""
import pandas as pd

from common import ADNOTARE, DATA, REZULTATE, calculeaza_nota, incarca_intrebari

NORMAL = {"i": "indeplinit", "p": "partial", "n": "neindeplinit",
          "îndeplinit": "indeplinit", "parțial": "partial", "neîndeplinit": "neindeplinit"}
ETICHETE_VALIDE = set(NORMAL.values())


def _citeste(cale):
    if not cale.exists():
        return None
    return pd.read_csv(cale, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def _adnotare(nume):
    df = _citeste(ADNOTARE / f"adnotare_{nume}.csv")
    if df is None:
        return None, None
    df["eticheta"] = df["eticheta"].str.strip().str.lower().replace(NORMAL)
    at = df[~df["atipic"].isin(["", "-"])].drop_duplicates("id_raspuns").set_index("id_raspuns")["atipic"]
    return df.set_index(["id_raspuns", "id_criteriu"]), at


def _ia(df, cheie, col="eticheta"):
    if df is None:
        return ""
    try:
        return df.loc[cheie, col]
    except KeyError:
        return ""


def construieste_tabel(set_llm="test"):
    """Întoarce (intrebari, DataFrame) cu un rând pe răspuns.

    Coloanele care încep cu „_” sunt pentru uz intern (filtre, detalii)."""
    intrebari = incarca_intrebari()
    r = _citeste(DATA / "raspunsuri.csv")
    split = _citeste(DATA / "split.csv")
    if split is not None:
        r = r.merge(split[["id_raspuns", "set", "dublu"]], on="id_raspuns", how="left")
    a, at_a = _adnotare("A")
    b, at_b = _adnotare("B")
    kw = _citeste(REZULTATE / "predictii_cuvinte_cheie.csv")
    kw = kw.set_index(["id_raspuns", "id_criteriu"]) if kw is not None else None
    llm = _citeste(REZULTATE / f"predictii_llm_{set_llm}.csv")
    ind = _citeste(REZULTATE / f"indicii_llm_{set_llm}.csv")
    ind = ind.set_index("id_raspuns") if ind is not None else None

    llm1, llm_toate = None, None
    if llm is not None:
        llm1 = llm[llm["rulare"] == "1"].set_index(["id_raspuns", "id_criteriu"])
        llm_toate = llm.groupby(["id_raspuns", "id_criteriu"])["eticheta"].apply(list)

    randuri = []
    for _, x in r.iterrows():
        q = intrebari[x["id_intrebare"]]
        rid = x["id_raspuns"]
        rand = {
            "id": rid, "întrebare": x["id_intrebare"], "text întrebare": q["intrebare"],
            "materie": q["materie"], "set": x.get("set", ""), "dublu": x.get("dublu", ""),
            "categorie": x["categorie"], "sursa": x["sursa"], "răspuns": x["raspuns"],
        }
        et = {"A": {}, "B": {}, "LLM": {}, "KW": {}}
        for k, c in enumerate(q["criterii"], 1):
            cheie = (rid, c["id"])
            rand[f"C{k} criteriu"] = f"{c['id']}: {c['descriere']}"
            et["A"][c["id"]] = _ia(a, cheie)
            et["B"][c["id"]] = _ia(b, cheie)
            et["LLM"][c["id"]] = _ia(llm1, cheie)
            et["KW"][c["id"]] = _ia(kw, cheie)
            for s in et:
                rand[f"C{k} {s}"] = et[s][c["id"]]
            rand[f"C{k} LLM toate rulările"] = (" / ".join(llm_toate[cheie])
                                               if llm_toate is not None and cheie in llm_toate.index else "")
            rand[f"_C{k} instabil"] = (llm_toate is not None and cheie in llm_toate.index
                                       and len(set(llm_toate[cheie])) > 1)
            rand[f"C{k} justificare LLM"] = _ia(llm1, cheie, "justificare")
        c0 = (rid, q["criterii"][0]["id"])
        rand["atipic A"] = at_a.get(rid, "") if at_a is not None else ""
        rand["atipic B"] = at_b.get(rid, "") if at_b is not None else ""
        rand["atipic LLM"] = _ia(llm1, c0, "atipic")
        rand["nesigur"] = _ia(llm1, c0, "nesigur")
        rand["motive nesigur"] = _ia(llm1, c0, "motive_nesigur")
        for s in ["A", "LLM", "KW"]:
            ok = all(v in ETICHETE_VALIDE for v in et[s].values())
            rand[f"notă {s}"] = calculeaza_nota(et[s], q) if ok else None
        crit = list(et["A"])
        rand["dezacord A-LLM"] = any(et["A"][c] and et["LLM"][c] and et["A"][c] != et["LLM"][c] for c in crit)
        rand["dezacord A-B"] = any(et["A"][c] and et["B"][c] and et["A"][c] != et["B"][c] for c in crit)
        rand["dezacord A-KW"] = any(et["A"][c] and et["KW"][c] and et["A"][c] != et["KW"][c] for c in crit)
        rand["observații A"] = " | ".join(
            o for o in (_ia(a, (rid, c["id"]), "observatii") for c in q["criterii"]) if o)
        rand["indiciu criteriu"] = _ia(ind, rid, "criteriu_vizat")
        rand["indiciu"] = _ia(ind, rid, "indiciu")
        randuri.append(rand)
    return intrebari, pd.DataFrame(randuri)
