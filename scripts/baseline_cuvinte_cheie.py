"""Varianta de referință: potrivire pe cuvinte cheie.

Pentru fiecare criteriu, data/cuvinte_cheie.json conține una sau mai multe grupe de expresii.
    toate grupele găsite      -> indeplinit
    doar o parte din grupe    -> partial
    nicio grupă               -> neindeplinit
Textul este adus la litere mici și fără diacritice înainte de căutare.

Rulare (din rădăcina proiectului):
    python scripts/baseline_cuvinte_cheie.py

Ieșire: rezultate/predictii_cuvinte_cheie.csv
    id_raspuns, id_criteriu, eticheta, potriviri, nota_propusa
"""
import json
import re
import unicodedata

import pandas as pd

from common import DATA, REZULTATE, calculeaza_nota, incarca_intrebari, incarca_raspunsuri


def normalizeaza(text):
    text = text.lower().replace("ș", "s").replace("ş", "s").replace("ț", "t").replace("ţ", "t")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def evalueaza_criteriu(text, grupe):
    """Întoarce (eticheta, lista expresiilor găsite)."""
    gasite, grupe_ok = [], 0
    for grupa in grupe:
        potriviri = [p for p in grupa if re.search(p, text)]
        if potriviri:
            grupe_ok += 1
            gasite += potriviri
    if grupe_ok == len(grupe):
        eticheta = "indeplinit"
    elif grupe_ok > 0:
        eticheta = "partial"
    else:
        eticheta = "neindeplinit"
    return eticheta, gasite


def main():
    intrebari = incarca_intrebari()
    raspunsuri = incarca_raspunsuri(intrebari)
    with open(DATA / "cuvinte_cheie.json", encoding="utf-8") as f:
        cuvinte = json.load(f)["criterii"]

    randuri = []
    for _, r in raspunsuri.iterrows():
        q = intrebari[r["id_intrebare"]]
        text = normalizeaza(r["raspuns"])
        etichete = {}
        for c in q["criterii"]:
            eticheta, gasite = evalueaza_criteriu(text, cuvinte[c["id"]])
            etichete[c["id"]] = eticheta
            randuri.append({"id_raspuns": r["id_raspuns"], "id_criteriu": c["id"],
                            "eticheta": eticheta, "potriviri": "|".join(gasite)})
        nota = calculeaza_nota(etichete, q)
        for rd in randuri[-len(q["criterii"]):]:
            rd["nota_propusa"] = nota

    REZULTATE.mkdir(exist_ok=True)
    out = pd.DataFrame(randuri)
    out.to_csv(REZULTATE / "predictii_cuvinte_cheie.csv", index=False)
    print(f"[scris] rezultate/predictii_cuvinte_cheie.csv: {out['id_raspuns'].nunique()} răspunsuri")
    print(out["eticheta"].value_counts().to_string())


if __name__ == "__main__":
    main()
