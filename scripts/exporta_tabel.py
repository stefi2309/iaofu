"""Exportă tabelul complet (întrebări + răspunsuri + adnotări + predicții) ca CSV.

Rulare (din rădăcina proiectului):
    py scripts/exporta_tabel.py                  # predicțiile Gemini de pe setul de test
    py scripts/exporta_tabel.py --set calibrare
    py scripts/exporta_tabel.py --excel          # separator „;”, pentru Excel cu setări românești

Ieșire: rezultate/tabel_complet_<set>.csv, un rând pe răspuns.
Coloane: id, întrebare, materie, set, categorie, sursă, răspuns; pentru fiecare criteriu
textul lui și etichetele A, B, LLM (Gemini, rularea 1), KW (cuvinte cheie), etichetele din toate
rulările și justificarea; apoi atipic, nesigur, notele, dezacordurile, observațiile lui A și indiciul.
Regenerați-l după orice modificare a adnotării sau a predicțiilor.
"""
import argparse

from agregare import construieste_tabel
from common import REZULTATE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="test", choices=["test", "calibrare"],
                    help="din ce rulare se iau predicțiile Gemini")
    ap.add_argument("--excel", action="store_true", help="separator „;” în loc de „,”")
    args = ap.parse_args()

    _, df = construieste_tabel(args.set)
    df = df[[c for c in df.columns if not c.startswith("_")]]
    REZULTATE.mkdir(exist_ok=True)
    cale = REZULTATE / f"tabel_complet_{args.set}.csv"
    df.to_csv(cale, index=False, encoding="utf-8-sig", sep=";" if args.excel else ",")
    print(f"[scris] rezultate/{cale.name}: {len(df)} răspunsuri, {len(df.columns)} coloane")
    print(f"dezacorduri: A-LLM {int(df['dezacord A-LLM'].sum())}, A-B {int(df['dezacord A-B'].sum())}, "
          f"A-KW {int(df['dezacord A-KW'].sum())}")


if __name__ == "__main__":
    main()
