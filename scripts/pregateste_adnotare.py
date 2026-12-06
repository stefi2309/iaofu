"""Împarte răspunsurile în calibrare / test și generează foile de adnotare.

Rulare (din rădăcina proiectului):
    python scripts/pregateste_adnotare.py            # nu suprascrie foi existente
    python scripts/pregateste_adnotare.py --force    # le regenerează (pierdeți adnotările!)

Ieșiri:
    data/split.csv              set (calibrare/test) și dublu (da/nu) pentru fiecare răspuns
    adnotare/adnotare_A.csv    toate răspunsurile, pentru adnotatorul principal
    adnotare/adnotare_B.csv    subsetul dublu adnotat, pentru al doilea adnotator

Împărțirea este deterministă (SEED), stratificată pe întrebare și categorie.
Categoria răspunsului NU apare în foile de adnotare, ca să nu influențeze eticheta.
"""
import argparse
import random

import pandas as pd
from common import ADNOTARE, CATEGORII, DATA, incarca_intrebari, incarca_raspunsuri

SEED = 42
CALIBRARE_PE_INTREBARE = 3   # 6 întrebări x 3 = 18 răspunsuri de calibrare
N_DUBLU = 20                 # răspunsuri adnotate de ambii adnotatori (din setul de test)


def imparte(df, intrebari):
    rng = random.Random(SEED)
    rotatie = ["gresit_cuvinte_cheie", "incomplet", "atipic"]
    calibrare = []
    for i, qid in enumerate(sorted(intrebari)):
        sub = df[df["id_intrebare"] == qid]
        alese = []
        # câte unul corect apropiat și unul parafrazat, plus o categorie dificilă prin rotație
        dorite = ["corect_apropiat", "corect_parafraza", rotatie[i % len(rotatie)]]
        for cat in dorite[:CALIBRARE_PE_INTREBARE]:
            cand = sorted(sub[(sub["categorie"] == cat) & ~sub["id_raspuns"].isin(alese)]["id_raspuns"])
            if cand:
                alese.append(rng.choice(cand))
        rest = sorted(set(sub["id_raspuns"]) - set(alese))
        while len(alese) < CALIBRARE_PE_INTREBARE and rest:
            x = rng.choice(rest)
            alese.append(x)
            rest.remove(x)
        calibrare += alese

    test = df[~df["id_raspuns"].isin(calibrare)]
    # subsetul dublu: round-robin pe categorii, ca să conțină toate tipurile
    cozi = {c: sorted(test[test["categorie"] == c]["id_raspuns"]) for c in CATEGORII}
    for c in cozi:
        rng.shuffle(cozi[c])
    dublu = []
    while len(dublu) < min(N_DUBLU, len(test)):
        for c in CATEGORII:
            if cozi[c] and len(dublu) < N_DUBLU:
                dublu.append(cozi[c].pop())

    split = df[["id_raspuns", "id_intrebare", "categorie"]].copy()
    split["set"] = split["id_raspuns"].map(lambda x: "calibrare" if x in calibrare else "test")
    split["dublu"] = split["id_raspuns"].map(lambda x: "da" if x in dublu else "nu")
    return split


def scrie_foaie(cale, df, intrebari, seed):
    """Scrie foaia de adnotare ca CSV (UTF-8 cu BOM, separator virgulă).

    Un rând pentru fiecare (răspuns, criteriu). Coloana atipic se completează doar
    pe primul rând al fiecărui răspuns; pe celelalte rânduri este pus „-”.
    """
    df = df.sample(frac=1, random_state=seed)  # ordine amestecată
    randuri = []
    for _, r in df.iterrows():
        q = intrebari[r["id_intrebare"]]
        for j, crit in enumerate(q["criterii"]):
            randuri.append({
                "id_raspuns": r["id_raspuns"],
                "id_criteriu": crit["id"],
                "eticheta": "",
                "atipic": "" if j == 0 else "-",
                "observatii": "",
                "intrebare": q["intrebare"],
                "raspuns": r["raspuns"],
                "criteriu": crit["descriere"],
            })
    pd.DataFrame(randuri).to_csv(cale, index=False, encoding="utf-8-sig")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="suprascrie foile de adnotare existente")
    args = ap.parse_args()

    intrebari = incarca_intrebari()
    df = incarca_raspunsuri(intrebari)
    split = imparte(df, intrebari)
    split.to_csv(DATA / "split.csv", index=False)

    ADNOTARE.mkdir(exist_ok=True)
    foi = {
        ADNOTARE / "adnotare_A.csv": (df, 1),
        ADNOTARE / "adnotare_B.csv": (df[df["id_raspuns"].isin(split[split["dublu"] == "da"]["id_raspuns"])], 2),
    }
    for cale, (sub, seed) in foi.items():
        if cale.exists() and not args.force:
            print(f"[sărit] {cale.name} există deja (folosiți --force ca să o regenerați).")
            continue
        scrie_foaie(cale, sub, intrebari, seed)
        print(f"[scris] {cale.relative_to(cale.parent.parent)}: {len(sub)} răspunsuri")

    print()
    print(pd.crosstab(split["categorie"], split["set"], margins=True, margins_name="total"))
    print(f"\nSubset dublu adnotat: {(split['dublu'] == 'da').sum()} răspunsuri (toate din test)")
    print(split[split["dublu"] == "da"]["categorie"].value_counts().to_string())


if __name__ == "__main__":
    main()
