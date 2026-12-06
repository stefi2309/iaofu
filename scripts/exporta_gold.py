"""Exportă adnotarea principală (foaia A) ca set de referință pentru evaluare.

Rulare (din rădăcina proiectului), după ce foaia A e completată:
    python scripts/exporta_gold.py

Ieșire: data/adnotare_gold.csv, cu un rând pentru fiecare (răspuns, criteriu):
    id_raspuns, id_intrebare, categorie, set, id_criteriu, eticheta, atipic
Scriptul refuză exportul dacă lipsesc etichete.
"""
from common import ADNOTARE, DATA, citeste_foaie_adnotare, incarca_intrebari, incarca_raspunsuri

import pandas as pd


def main():
    intrebari = incarca_intrebari()
    raspunsuri = incarca_raspunsuri(intrebari)
    split = pd.read_csv(DATA / "split.csv", dtype=str)
    et, at = citeste_foaie_adnotare(ADNOTARE / "adnotare_A.csv")

    asteptate = {(r["id_raspuns"], c["id"]) for _, r in raspunsuri.iterrows()
                 for c in intrebari[r["id_intrebare"]]["criterii"]}
    gasite = set(zip(et["id_raspuns"], et["id_criteriu"]))
    if asteptate != gasite:
        lipsa = sorted(asteptate - gasite)[:10]
        raise ValueError(f"Foaia A nu corespunde cu data/raspunsuri.csv (ex. lipsă: {lipsa}). "
                         "Ați adăugat răspunsuri după generarea foilor?")

    gold = (et.merge(at, on="id_raspuns")
              .merge(split[["id_raspuns", "id_intrebare", "categorie", "set"]], on="id_raspuns"))
    gold = gold[["id_raspuns", "id_intrebare", "categorie", "set", "id_criteriu", "eticheta", "atipic"]]
    gold = gold.sort_values(["id_raspuns", "id_criteriu"])
    gold.to_csv(DATA / "adnotare_gold.csv", index=False)
    print(f"[scris] data/adnotare_gold.csv: {gold['id_raspuns'].nunique()} răspunsuri, {len(gold)} criterii")
    print(pd.crosstab(gold["set"], gold["eticheta"]))


if __name__ == "__main__":
    main()
