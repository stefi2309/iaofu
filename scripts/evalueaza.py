"""Evaluează predicțiile unui sistem față de adnotarea umană (data/adnotare_gold.csv).

Același script se folosește pentru varianta pe cuvinte cheie și pentru sistemul cu LLM.

Rulare (din rădăcina proiectului):
    python scripts/evalueaza.py rezultate/predictii_cuvinte_cheie.csv --nume cuvinte_cheie
    python scripts/evalueaza.py rezultate/predictii_llm.csv --nume llm --set test

Fișierul de predicții trebuie să aibă coloanele id_raspuns, id_criteriu, eticheta.
Opțional: rulare (pentru mai multe rulări ale aceluiași sistem) și nesigur (da/nu, per răspuns).

Raportează (Metrica 1 și o parte din Metrica 3):
    - acord, Cohen's kappa, kappa ponderat, P/R/F1 pentru „indeplinit”
    - acordul pe categorii de răspunsuri
    - eroarea medie a notei propuse față de nota calculată din etichetele umane
    - rata de erori pe răspunsuri atipice vs obișnuite
    - dacă există mai multe rulări: stabilitatea între rulări
    - dacă există coloana nesigur: precizia și recall-ul marcajului față de erorile reale
Ieșire: rezultate/evaluare_<nume>.json
"""
import argparse
import json

import pandas as pd

from acord_uman import cohen_kappa
from common import DATA, ETICHETE, REZULTATE, calculeaza_nota, incarca_intrebari


def prf(gold, pred, clasa="indeplinit"):
    tp = ((pred == clasa) & (gold == clasa)).sum()
    fp = ((pred == clasa) & (gold != clasa)).sum()
    fn = ((pred != clasa) & (gold == clasa)).sum()
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * p * r / (p + r) if p + r else float("nan")
    return round(float(p), 4), round(float(r), 4), round(float(f1), 4)


def metrici_o_rulare(m, intrebari):
    g, p = m["eticheta_gold"], m["eticheta_pred"]
    precizie, recall, f1 = prf(g, p)
    rez = {
        "n_raspunsuri": int(m["id_raspuns"].nunique()),
        "n_criterii": int(len(m)),
        "acord": round(float((g == p).mean()), 4),
        "cohen_kappa": round(cohen_kappa(g, p, ETICHETE), 4),
        "cohen_kappa_ponderat": round(cohen_kappa(g, p, ETICHETE, ponderat=True), 4),
        "indeplinit_precizie": precizie, "indeplinit_recall": recall, "indeplinit_f1": f1,
    }
    rez["acord_pe_categorii"] = {cat: round(float((s["eticheta_gold"] == s["eticheta_pred"]).mean()), 4)
                                 for cat, s in m.groupby("categorie")}

    # nota: din etichetele umane vs din etichetele sistemului
    erori_nota = []
    for rid, s in m.groupby("id_raspuns"):
        q = intrebari[s["id_intrebare"].iloc[0]]
        ng = calculeaza_nota(dict(zip(s["id_criteriu"], s["eticheta_gold"])), q)
        npred = calculeaza_nota(dict(zip(s["id_criteriu"], s["eticheta_pred"])), q)
        erori_nota.append(abs(ng - npred))
    rez["nota_eroare_medie_absoluta"] = round(sum(erori_nota) / len(erori_nota), 3)

    gresit = m["eticheta_gold"] != m["eticheta_pred"]
    rez["rata_erori_atipice"] = round(float(gresit[m["atipic"] == "da"].mean()), 4) if (m["atipic"] == "da").any() else None
    rez["rata_erori_obisnuite"] = round(float(gresit[m["atipic"] == "nu"].mean()), 4)

    if "atipic_pred" in m.columns:
        pe_r = m.groupby("id_raspuns").agg(g=("atipic", "first"), p=("atipic_pred", "first"))
        tp = ((pe_r["g"] == "da") & (pe_r["p"] == "da")).sum()
        rez["atipic_detectie"] = {
            "atipice_reale": int((pe_r["g"] == "da").sum()),
            "marcate_de_sistem": int((pe_r["p"] == "da").sum()),
            "detectate_corect": int(tp),
        }

    if "nesigur" in m.columns:
        pe_raspuns = m.assign(eroare=gresit).groupby("id_raspuns").agg(eroare=("eroare", "any"),
                                                                        nesigur=("nesigur", "first"))
        marcat = pe_raspuns["nesigur"] == "da"
        er = pe_raspuns["eroare"]
        rez["nesigur"] = {
            "raspunsuri_marcate": int(marcat.sum()),
            "precizie_marcaj": round(float((marcat & er).sum() / marcat.sum()), 4) if marcat.any() else None,
            "recall_erori_prinse": round(float((marcat & er).sum() / er.sum()), 4) if er.any() else None,
            "marcate_fara_motiv": int((marcat & ~er).sum()),
        }
    return rez


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("predictii")
    ap.add_argument("--nume", required=True)
    ap.add_argument("--set", default="test", choices=["test", "calibrare", "toate"])
    args = ap.parse_args()

    intrebari = incarca_intrebari()
    gold = pd.read_csv(DATA / "adnotare_gold.csv", dtype=str)
    pred = pd.read_csv(args.predictii, dtype=str, keep_default_na=False)
    if "rulare" not in pred.columns:
        pred["rulare"] = "1"
    if "atipic" in pred.columns:  # atipic prezis de sistem, separat de cel din adnotare
        pred = pred.rename(columns={"atipic": "atipic_pred"})
    if args.set != "toate":
        gold = gold[gold["set"] == args.set]
    # exemplele din prompt nu se evaluează (modelul le-a văzut deja cu etichetele corecte)
    with open(DATA / "exemple_prompt.json", encoding="utf-8") as f:
        exemple = {e["id_raspuns"] for e in json.load(f)["exemple"]}
    if gold["id_raspuns"].isin(exemple).any():
        print(f"[info] exclud exemplele din prompt: {', '.join(sorted(exemple & set(gold['id_raspuns'])))}")
        gold = gold[~gold["id_raspuns"].isin(exemple)]

    m_all = gold.merge(pred, on=["id_raspuns", "id_criteriu"], suffixes=("_gold", "_pred"))
    lipsa = len(gold) * pred["rulare"].nunique() - len(m_all)
    if lipsa:
        print(f"[atenție] {lipsa} perechi răspuns-criteriu fără predicție")

    rulari = {r: metrici_o_rulare(s, intrebari) for r, s in m_all.groupby("rulare")}
    rez = {"sistem": args.nume, "set": args.set, "rulari": rulari}

    if len(rulari) > 1:
        pivot = m_all.pivot_table(index=["id_raspuns", "id_criteriu"], columns="rulare",
                                  values="eticheta_pred", aggfunc="first")
        rez["stabilitate_criterii_identice"] = round(float((pivot.nunique(axis=1) == 1).mean()), 4)
        chei = ["acord", "cohen_kappa", "cohen_kappa_ponderat", "indeplinit_f1", "nota_eroare_medie_absoluta"]
        rez["medie_rulari"] = {k: round(sum(r[k] for r in rulari.values()) / len(rulari), 4) for k in chei}

    REZULTATE.mkdir(exist_ok=True)
    cale = REZULTATE / f"evaluare_{args.nume}.json"
    with open(cale, "w", encoding="utf-8") as f:
        json.dump(rez, f, ensure_ascii=False, indent=2)

    for r, x in rulari.items():
        print(f"\n== {args.nume} | set {args.set} | rulare {r} ==")
        print(f"acord {x['acord']:.1%} | kappa {x['cohen_kappa']:.3f} | kappa ponderat {x['cohen_kappa_ponderat']:.3f}")
        print(f"'indeplinit': P {x['indeplinit_precizie']:.2f}  R {x['indeplinit_recall']:.2f}  F1 {x['indeplinit_f1']:.2f}")
        print(f"eroare medie notă: {x['nota_eroare_medie_absoluta']:.2f} puncte (din 10)")
        print(f"rata erori: atipice {x['rata_erori_atipice']} | obișnuite {x['rata_erori_obisnuite']}")
        print("acord pe categorii:")
        for cat, v in x["acord_pe_categorii"].items():
            print(f"   {cat:22s} {v:.1%}")
        if "atipic_detectie" in x:
            print(f"detecție atipice: {x['atipic_detectie']}")
        if "nesigur" in x:
            print(f"nesigur: {x['nesigur']}")
    if "stabilitate_criterii_identice" in rez:
        print(f"\nstabilitate între rulări: {rez['stabilitate_criterii_identice']:.1%} criterii identice")
    print(f"\n[scris] {cale.relative_to(cale.parent.parent)}")


if __name__ == "__main__":
    main()
