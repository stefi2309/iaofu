"""Rulează sistemul cu LLM pe un set de răspunsuri și salvează predicțiile.

Rulare (din rădăcina proiectului):
    python scripts/ruleaza_llm.py --set calibrare --rulari 1     # reglarea promptului
    python scripts/ruleaza_llm.py --set test                       # evaluarea finală (3 rulări)
    python scripts/ruleaza_llm.py --set test --simulat             # test al fluxului, fără API

Ieșiri (sufixul _simulat pentru --simulat):
    rezultate/predictii_llm_<set>.csv   un rând pe (rulare, răspuns, criteriu); format compatibil cu evalueaza.py
    rezultate/indicii_llm_<set>.csv     indiciile (din rularea 1), cu coloane goale pentru evaluarea manuală
    rezultate/cost_llm_<set>.json       tokeni folosiți și cost estimat
Apelurile reale sunt salvate în rezultate/cache_llm.jsonl: o rulare întreruptă se reia fără costuri.
"""
import argparse
import json
import time

import pandas as pd

from common import DATA, REZULTATE, incarca_intrebari, incarca_raspunsuri
import config
from llm import ClientGemini, ClientSimulat
from sistem import construieste_exemple, evalueaza_raspuns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="test", choices=["test", "calibrare", "toate"])
    ap.add_argument("--rulari", type=int, default=config.N_RULARI)
    ap.add_argument("--simulat", action="store_true", help="model simulat, fără API (doar pentru test)")
    ap.add_argument("--limita", type=int, default=None, help="doar primele N răspunsuri (pentru probă)")
    args = ap.parse_args()

    intrebari = incarca_intrebari()
    raspunsuri = incarca_raspunsuri(intrebari)
    split = pd.read_csv(DATA / "split.csv", dtype=str)
    exemple = construieste_exemple(intrebari, raspunsuri, split)

    if args.simulat:
        gold_cale = DATA / "adnotare_gold.csv"
        client = ClientSimulat(pd.read_csv(gold_cale, dtype=str) if gold_cale.exists() else None)
        sufix = "_simulat"
    else:
        client = ClientGemini()
        sufix = ""
    print(f"Model: {client.model} | set: {args.set} | rulări: {args.rulari}")

    ids = split if args.set == "toate" else split[split["set"] == args.set]
    lucru = raspunsuri[raspunsuri["id_raspuns"].isin(ids["id_raspuns"])]
    if args.limita:
        lucru = lucru.head(args.limita)

    predictii, indicii = [], []
    total = {"intrare": 0, "iesire": 0}
    start = time.time()
    for k, (_, r) in enumerate(lucru.iterrows(), 1):
        q = intrebari[r["id_intrebare"]]
        rez = evalueaza_raspuns(client, q, r["raspuns"], exemple, n_rulari=args.rulari,
                                cu_indiciu=True, id_raspuns=r["id_raspuns"])
        total = {x: total[x] + rez["utilizare"][x] for x in total}
        for nr, ev in enumerate(rez["rulari"], 1):
            for cid, c in ev["criterii"].items():
                predictii.append({
                    "rulare": nr, "id_raspuns": r["id_raspuns"], "id_criteriu": cid,
                    "eticheta": c["eticheta"], "incredere": c["incredere"], "justificare": c["justificare"],
                    "atipic": "da" if ev["atipic"] else "nu", "invalid": "da" if ev["invalid"] else "nu",
                    "nesigur": "da" if rez["nesigur"] else "nu", "motive_nesigur": "; ".join(rez["motive_nesigur"]),
                    "nota_propusa": rez["nota_propusa"] if nr == 1 else "",
                })
        indicii.append({
            "id_raspuns": r["id_raspuns"], "intrebare": q["intrebare"], "raspuns": r["raspuns"],
            "criteriu_vizat": rez["criteriu_vizat"], "indiciu": rez["indiciu"],
            "corect": "", "concret": "", "fara_solutie": "", "observatii": "",
        })
        semn = " [NESIGUR]" if rez["nesigur"] else ""
        print(f"[{k}/{len(lucru)}] {r['id_raspuns']}: nota {rez['nota_propusa']}{semn}")

    REZULTATE.mkdir(exist_ok=True)
    pd.DataFrame(predictii).to_csv(REZULTATE / f"predictii_llm_{args.set}{sufix}.csv", index=False, encoding="utf-8-sig")
    # păstrăm evaluarea manuală deja făcută pentru indiciile care au rămas identice
    cale_ind = REZULTATE / f"indicii_llm_{args.set}{sufix}.csv"
    nou = pd.DataFrame(indicii)
    pastrate = 0
    if cale_ind.exists():
        vechi = pd.read_csv(cale_ind, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        vechi = vechi.set_index(["id_raspuns", "indiciu"])
        for i, rd in nou.iterrows():
            cheie = (rd["id_raspuns"], rd["indiciu"])
            if rd["indiciu"] and cheie in vechi.index:
                for col in ["corect", "concret", "fara_solutie", "observatii"]:
                    nou.at[i, col] = vechi.loc[cheie, col] if not isinstance(vechi.loc[cheie, col], pd.Series) \
                        else vechi.loc[cheie, col].iloc[0]
                pastrate += any(nou.loc[i, ["corect", "concret", "fara_solutie"]] != "")
    nou.to_csv(cale_ind, index=False, encoding="utf-8-sig")
    if pastrate:
        print(f"[info] am păstrat evaluarea manuală pentru {pastrate} indicii neschimbate")

    n = len(lucru)
    cost = total["intrare"] / 1e6 * config.PRET_INTRARE_1M + total["iesire"] / 1e6 * config.PRET_IESIRE_1M
    info = {
        "model": client.model, "simulat": client.simulat, "set": args.set, "rulari": args.rulari,
        "raspunsuri": n, "tokeni_intrare": total["intrare"], "tokeni_iesire": total["iesire"],
        "tokeni_pe_raspuns": round((total["intrare"] + total["iesire"]) / max(n, 1)),
        "cost_estimat_usd": round(cost, 4),
        "cost_pe_raspuns_usd": round(cost / max(n, 1), 6),
        "durata_sec": round(time.time() - start, 1),
        "nota": "costul e 0 dacă PRET_INTRARE_1M / PRET_IESIRE_1M nu sunt completate în .env",
    }
    with open(REZULTATE / f"cost_llm_{args.set}{sufix}.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print(f"\n[scris] rezultate/predictii_llm_{args.set}{sufix}.csv, indicii_llm_{args.set}{sufix}.csv, cost_llm_{args.set}{sufix}.json")
    print(f"Tokeni: {total['intrare']} intrare, {total['iesire']} ieșire | cost estimat {cost:.4f} USD")
    print(f"Evaluare: py scripts/evalueaza.py rezultate/predictii_llm_{args.set}{sufix}.csv --nume llm{sufix} --set {args.set}")


if __name__ == "__main__":
    main()
