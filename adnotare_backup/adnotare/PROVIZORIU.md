# Atenție: adnotarea din acest folder este provizorie

`adnotare_A.csv` și `adnotare_B.csv` au fost completate de Claude, ca **simulare**, ca să poată fi testat tot fluxul (varianta pe cuvinte cheie, sistemul cu LLM, metricile) înainte de adnotarea echipei. Fiecare rând are în `observatii` textul „PROVIZORIU”.

- **Foaia A** urmează `docs/ghid_adnotare.md`.
- **Foaia B** este un al doilea adnotator *simulat*: diferă de A doar în câteva cazuri ambigue, alese intenționat. Acordul uman calculat acum (≈ 87%, kappa ≈ 0,79) **nu este real** și nu se raportează.

## Ce trebuie făcut înainte de raport

1. Regenerați foile goale (după ce ați revizuit `data/raspunsuri.csv`):
   ```bash
   python scripts/pregateste_adnotare.py --force
   ```
2. Adnotatorul A completează `adnotare_A.csv`, iar adnotatorul B, **independent**, completează `adnotare_B.csv`.
3. Rulați din nou, în ordine:
   ```bash
   python scripts/acord_uman.py
   python scripts/exporta_gold.py
   python scripts/baseline_cuvinte_cheie.py
   python scripts/evalueaza.py rezultate/predictii_cuvinte_cheie.csv --nume cuvinte_cheie
   ```
4. Ștergeți acest fișier.
