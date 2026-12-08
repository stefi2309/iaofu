# Feedback formativ pentru răspunsuri scurte

Comenzile se rulează din folderul proiectului. Pe Windows, în fiecare terminal nou: `set PYTHONUTF8=1`.

## 0. Instalare

```
py -m pip install -r requirements.txt
```
Instalează pachetele necesare.

În fișierul `.env` din rădăcina proiectului puneți cheia API (și, opțional, modelul):
```
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-3.5-flash-lite
```

## 1. Împărțirea datelor și foile de adnotare

```
py scripts/pregateste_adnotare.py --force
```
Împarte răspunsurile din `data/raspunsuri.csv` în calibrare și test (`data/split.csv`) și creează foile goale `adnotare/adnotare_A.csv` (toate răspunsurile) și `adnotare/adnotare_B.csv` (20 de răspunsuri din test). `--force` suprascrie foile existente, deci se folosește doar înainte de adnotare.

## 2. Adnotarea (manual)

Adnotatorii completează independent cele două foi, după `docs/ghid_adnotare.md`: `eticheta` (`i` / `p` / `n`) pentru fiecare criteriu și `atipic` (`da` / `nu`) pentru fiecare răspuns.

## 3. Acordul uman

```
py scripts/acord_uman.py
```
Calculează cât de des cei doi adnotatori dau aceeași etichetă (procent, Cohen's kappa), în `rezultate/acord_uman.json`. Varianta calculată pe adnotările independente, înainte de revizuirea foii A, este salvată în `rezultate/acord_uman_independent.json`.

## 4. Referința

```
py scripts/exporta_gold.py
```
Transformă foaia A în `data/adnotare_gold.csv`, etichetele cu care se compară sistemele.

## 5. Varianta pe cuvinte cheie

```
py scripts/baseline_cuvinte_cheie.py
```
Etichetează fiecare criteriu căutând cuvintele din `data/cuvinte_cheie.json`; rezultatul este în `rezultate/predictii_cuvinte_cheie.csv`.

## 6. Sistemul cu Gemini pe calibrare

```
py scripts/ruleaza_llm.py --set calibrare --rulari 1
py scripts/evalueaza.py rezultate/predictii_llm_calibrare.csv --nume llm_calibrare --set calibrare
```
Evaluează răspunsurile de calibrare (etichete, indicii, note) și le compară cu referința. Aici se verifică promptul înainte de test.

## 7. Sistemul cu Gemini pe test

```
py scripts/ruleaza_llm.py --set test
py scripts/evalueaza.py rezultate/predictii_llm_test.csv --nume llm --set test
py scripts/evalueaza.py rezultate/predictii_cuvinte_cheie.csv --nume cuvinte_cheie --set test
```
Evaluează setul de test de 3 ori, apoi calculează metricile (acord, kappa, rezultate pe categorii, stabilitate, cazuri nesigure) pentru Gemini și pentru varianta pe cuvinte cheie.

## 8. Evaluarea indiciilor (manual)

În `rezultate/indicii_llm_test.csv` completați `corect`, `concret` și `fara_solutie` (`da` / `nu`) pentru fiecare indiciu, apoi:
```
py scripts/evalueaza_indicii.py rezultate/indicii_llm_test.csv
```
Calculează proporția de indicii utile (`da` la toate trei).

## 9. Tabelul complet

```
py scripts/exporta_tabel.py
py -m streamlit run explorare.py
```
Prima comandă pune întrebările, răspunsurile, adnotările și predicțiile într-un singur fișier, `rezultate/tabel_complet_test.csv`. A doua deschide aceleași date în browser, cu filtre (de exemplu doar dezacordurile).

## 10. Interfața pentru profesor

```
py -m streamlit run app.py
```
Profesorul alege un răspuns, vede evaluarea, indiciul și nota propusă, apoi acceptă sau modifică. Deciziile se salvează în `rezultate/decizii_profesor.csv`.

---

Apelurile către Gemini sunt salvate în `rezultate/cache_llm.jsonl`, așa că o rulare repetată nu le mai face din nou. Setările (temperatura, pauzele dintre apeluri, regula pentru cazuri nesigure) sunt în `scripts/config.py`.
