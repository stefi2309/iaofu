"""Funcții comune pentru încărcarea datelor proiectului."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ADNOTARE = ROOT / "adnotare"
REZULTATE = ROOT / "rezultate"

ETICHETE = ["neindeplinit", "partial", "indeplinit"]  # ordonate, pentru kappa ponderat
CATEGORII = ["corect_apropiat", "corect_parafraza", "gresit_cuvinte_cheie", "incomplet", "atipic"]
SURSE = ["simulat_llm", "manual"]


def incarca_intrebari():
    with open(DATA / "intrebari.json", encoding="utf-8") as f:
        data = json.load(f)
    intrebari = {q["id"]: q for q in data["intrebari"]}
    for q in intrebari.values():
        suma = sum(c["pondere"] for c in q["criterii"])
        if abs(suma - 1.0) > 1e-6:
            raise ValueError(f"Ponderile pentru {q['id']} au suma {suma}, nu 1.")
    return intrebari


def incarca_raspunsuri(intrebari=None):
    intrebari = intrebari or incarca_intrebari()
    df = pd.read_csv(DATA / "raspunsuri.csv", dtype=str, keep_default_na=False)
    erori = []
    dubluri = df["id_raspuns"][df["id_raspuns"].duplicated()].tolist()
    if dubluri:
        erori.append(f"id_raspuns duplicate: {dubluri}")
    for _, r in df.iterrows():
        if r["id_intrebare"] not in intrebari:
            erori.append(f"{r['id_raspuns']}: întrebare necunoscută {r['id_intrebare']}")
        if r["categorie"] not in CATEGORII:
            erori.append(f"{r['id_raspuns']}: categorie necunoscută {r['categorie']}")
        if r["sursa"] not in SURSE:
            erori.append(f"{r['id_raspuns']}: sursă necunoscută {r['sursa']}")
        if not r["raspuns"].strip():
            erori.append(f"{r['id_raspuns']}: răspuns gol")
    if erori:
        raise ValueError("Probleme în data/raspunsuri.csv:\n  " + "\n  ".join(erori))
    return df


PRESCURTARI = {"i": "indeplinit", "p": "partial", "n": "neindeplinit",
               "îndeplinit": "indeplinit", "parțial": "partial", "neîndeplinit": "neindeplinit"}


def citeste_foaie_adnotare(cale):
    """Citește o foaie de adnotare completată (CSV) și o validează.

    Acceptă și prescurtările i / p / n pentru etichete.
    Întoarce (etichete_criterii, atipic): două DataFrame-uri.
    """
    df = pd.read_csv(cale, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    for col in ["eticheta", "atipic"]:
        df[col] = df[col].str.strip().str.lower()
    df["eticheta"] = df["eticheta"].replace(PRESCURTARI)
    erori = []
    for _, r in df.iterrows():
        if r["eticheta"] not in ETICHETE:
            erori.append(f"{r['id_raspuns']} / {r['id_criteriu']}: etichetă lipsă sau invalidă '{r['eticheta']}'")
    atipic = df[~df["atipic"].isin(["", "-"])][["id_raspuns", "atipic"]].drop_duplicates("id_raspuns")
    for _, r in atipic.iterrows():
        if r["atipic"] not in ("da", "nu"):
            erori.append(f"{r['id_raspuns']}: valoare atipic invalidă '{r['atipic']}'")
    lipsa = set(df["id_raspuns"]) - set(atipic["id_raspuns"])
    for rid in sorted(lipsa):
        erori.append(f"{rid}: câmpul atipic necompletat")
    if erori:
        raise ValueError(f"Probleme în {cale}:\n  " + "\n  ".join(erori))
    return df[["id_raspuns", "id_criteriu", "eticheta", "observatii"]], atipic


VALOARE_ETICHETA = {"indeplinit": 1.0, "partial": 0.5, "neindeplinit": 0.0}


def calculeaza_nota(etichete_pe_criteriu, intrebare, nota_maxima=10):
    """Nota orientativă = nota_maxima * suma(pondere * valoare etichetă).

    etichete_pe_criteriu: dict {id_criteriu: eticheta}. Calculată în cod, nu de model.
    """
    total = 0.0
    for c in intrebare["criterii"]:
        total += c["pondere"] * VALOARE_ETICHETA[etichete_pe_criteriu[c["id"]]]
    return round(nota_maxima * total, 2)
