"""Metrica 2: proporția de feedback util, din evaluarea manuală a indiciilor.

În rezultate/indicii_llm_test.csv completați, pentru fiecare indiciu, coloanele
    corect        da/nu  indiciul e corect față de criteriul lipsă?
    concret       da/nu  îl ajută pe elev să știe la ce să se gândească?
    fara_solutie  da/nu  evită să dea soluția completă?
Un indiciu este UTIL dacă are „da” la toate trei. Rândurile fără criteriu vizat
(toate criteriile îndeplinite) nu se evaluează.

Rulare:
    python scripts/evalueaza_indicii.py rezultate/indicii_llm_test.csv
"""
import argparse
import json

import pandas as pd

from common import REZULTATE

COLOANE = ["corect", "concret", "fara_solutie"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("indicii")
    args = ap.parse_args()

    df = pd.read_csv(args.indicii, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df = df[df["criteriu_vizat"] != ""]
    for c in COLOANE:
        df[c] = df[c].str.strip().str.lower()
    completate = df[df[COLOANE].isin(["da", "nu"]).all(axis=1)]
    if len(completate) < len(df):
        print(f"[atenție] {len(df) - len(completate)} indicii necompletate (se ignoră)")
    if completate.empty:
        print("Niciun indiciu evaluat încă.")
        return

    rez = {"n_evaluate": int(len(completate))}
    for c in COLOANE:
        rez[f"proportie_{c}"] = round(float((completate[c] == "da").mean()), 4)
    util = (completate[COLOANE] == "da").all(axis=1)
    rez["proportie_utile"] = round(float(util.mean()), 4)

    with open(REZULTATE / "evaluare_indicii.json", "w", encoding="utf-8") as f:
        json.dump(rez, f, ensure_ascii=False, indent=2)
    print(json.dumps(rez, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
