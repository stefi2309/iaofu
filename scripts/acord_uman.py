"""Calculează acordul dintre cei doi adnotatori pe subsetul dublu adnotat.

Rulare (din rădăcina proiectului), după ce ambele foi sunt completate:
    python scripts/acord_uman.py

Compară adnotare/adnotare_A.csv cu adnotare/adnotare_B.csv pe răspunsurile comune.
Ieșiri:
    rezultate/acord_uman.json              metricile
    rezultate/acord_uman_dezacorduri.csv   rândurile la care adnotatorii diferă
Acordul uman este plafonul realist cu care se compară sistemul (Metrica 1).
"""
import json

import numpy as np
import pandas as pd

from common import ADNOTARE, ETICHETE, REZULTATE, citeste_foaie_adnotare, incarca_intrebari, incarca_raspunsuri


def cohen_kappa(a, b, etichete, ponderat=False):
    """Cohen's kappa; cu ponderat=True folosește ponderi liniare (etichete ordonate)."""
    idx = {e: i for i, e in enumerate(etichete)}
    k = len(etichete)
    obs = np.zeros((k, k))
    for x, y in zip(a, b):
        obs[idx[x], idx[y]] += 1
    n = obs.sum()
    exp = np.outer(obs.sum(1), obs.sum(0)) / n
    if ponderat:
        w = np.abs(np.subtract.outer(np.arange(k), np.arange(k))) / (k - 1)
    else:
        w = 1 - np.eye(k)
    num, den = (w * obs).sum(), (w * exp).sum()
    return float("nan") if den == 0 else float(1 - num / den)


def main():
    et_a, at_a = citeste_foaie_adnotare(ADNOTARE / "adnotare_A.csv")
    et_b, at_b = citeste_foaie_adnotare(ADNOTARE / "adnotare_B.csv")

    m = et_b.merge(et_a, on=["id_raspuns", "id_criteriu"], suffixes=("_B", "_A"), how="left")
    if m["eticheta_A"].isna().any():
        raise ValueError("Unele rânduri din foaia B lipsesc din foaia A.")
    acord = (m["eticheta_A"] == m["eticheta_B"]).mean()
    kappa = cohen_kappa(m["eticheta_A"], m["eticheta_B"], ETICHETE)
    kappa_w = cohen_kappa(m["eticheta_A"], m["eticheta_B"], ETICHETE, ponderat=True)

    a = at_b.merge(at_a, on="id_raspuns", suffixes=("_B", "_A"))
    acord_at = (a["atipic_A"] == a["atipic_B"]).mean()
    kappa_at = cohen_kappa(a["atipic_A"], a["atipic_B"], ["nu", "da"])

    conf = pd.crosstab(m["eticheta_A"], m["eticheta_B"], rownames=["A"], colnames=["B"]).reindex(
        index=ETICHETE, columns=ETICHETE, fill_value=0)

    rez = {
        "n_raspunsuri": int(m["id_raspuns"].nunique()),
        "n_criterii": int(len(m)),
        "criterii": {"acord_procent": round(acord, 4), "cohen_kappa": round(kappa, 4),
                     "cohen_kappa_ponderat_liniar": round(kappa_w, 4)},
        "atipic": {"acord_procent": round(acord_at, 4), "cohen_kappa": round(kappa_at, 4)},
        "matrice_confuzie": {"randuri_A": ETICHETE, "coloane_B": ETICHETE, "valori": conf.values.tolist()},
    }
    REZULTATE.mkdir(exist_ok=True)
    with open(REZULTATE / "acord_uman.json", "w", encoding="utf-8") as f:
        json.dump(rez, f, ensure_ascii=False, indent=2)

    raspunsuri = incarca_raspunsuri(incarca_intrebari()).set_index("id_raspuns")
    dez = m[m["eticheta_A"] != m["eticheta_B"]].copy()
    dez["raspuns"] = dez["id_raspuns"].map(raspunsuri["raspuns"])
    dez.to_csv(REZULTATE / "acord_uman_dezacorduri.csv", index=False, encoding="utf-8-sig")

    print(f"Răspunsuri comune: {rez['n_raspunsuri']}  |  criterii comparate: {rez['n_criterii']}")
    print(f"Criterii: acord {acord:.1%}, kappa {kappa:.3f}, kappa ponderat {kappa_w:.3f}")
    print(f"Atipic:   acord {acord_at:.1%}, kappa {kappa_at:.3f}")
    print("\nMatrice de confuzie (rânduri = A, coloane = B):")
    print(conf)
    print(f"\nDezacorduri: {len(dez)} -> rezultate/acord_uman_dezacorduri.csv")


if __name__ == "__main__":
    main()
