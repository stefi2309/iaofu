# Feedback formativ pentru răspunsuri scurte

> **Adnotarea din `adnotare/` este momentan provizorie (simulare).** Vezi `adnotare/PROVIZORIU.md`.

Proiect IAOFU, Tema 2. Aplicația evaluează răspunsurile scurte ale elevilor pe criteriile unei grile, cu un model de limbaj (Gemini, prin API), oferă un indiciu pentru cel mai important criteriu lipsă și propune o notă calculată în cod. Profesorul decide: acceptă sau modifică.

**Domeniu:** științe ale naturii, nivel gimnaziu (fizică, biologie, geografie fizică), 6 întrebări explicative.

## Structura

```
data/
  intrebari.json        întrebările și grilele (criterii, ponderi, importanță)
  raspunsuri.csv        răspunsurile (id, întrebare, categorie, sursă, text)
  split.csv             generat: calibrare / test și subsetul dublu adnotat
  adnotare_gold.csv     generat: etichetele finale (adnotatorul A)
  cuvinte_cheie.json    cuvintele cheie pentru varianta de referință
  exemple_prompt.json   exemplele din prompt (doar din setul de calibrare)
docs/
  ghid_adnotare.md      definițiile etichetelor și regulile pentru cazuri dificile
adnotare/
  adnotare_A.csv        foaia adnotatorului principal (toate răspunsurile)
  adnotare_B.csv        foaia celui de-al doilea adnotator (subsetul de 20)
scripts/
  pregateste_adnotare.py  împărțire calibrare/test + generarea foilor de adnotare
  acord_uman.py           acordul dintre adnotatori (procent, Cohen's kappa, kappa ponderat)
  exporta_gold.py         exportă etichetele din foaia A în data/adnotare_gold.csv
  baseline_cuvinte_cheie.py  varianta de referință (potrivire pe cuvinte cheie)
  evalueaza.py            metricile oricărui sistem față de adnotarea umană
  config.py               model, temperatură, pauze, regula „nesigur”, prețuri
  llm.py                  clientul Gemini (cu cache) și un model simulat pentru teste
  sistem.py               evaluarea pe criterii, indiciul, nota, regula „nesigur”
  ruleaza_llm.py          rulează sistemul pe un set și salvează predicțiile
  evalueaza_indicii.py    Metrica 2: proporția de indicii utile
prompts/
  evaluare.md, indiciu.md promptul pentru apelul 1 și pentru apelul 2
app.py                  interfața Streamlit pentru profesor
rezultate/              generat: metrici și dezacorduri
```

## Instalare

```bash
pip install -r requirements.txt
```

## Pașii pentru date

1. **Revizuiți răspunsurile** din `data/raspunsuri.csv`: citiți-le, corectați-le, ștergeți ce nu e realist. Adăugați câteva răspunsuri scrise de voi, cu `sursa = manual` și id-uri noi (ex. `F1_13`).
   Categoriile valide sunt `corect_apropiat`, `corect_parafraza`, `gresit_cuvinte_cheie`, `incomplet` și `atipic`. Categoria arată *cu ce intenție* a fost scris răspunsul și se folosește doar la analiza rezultatelor. Eticheta reală o dă adnotarea.
   Fișierul e UTF-8 cu virgulă ca separator. Editați-l în VS Code. Excel cu setări românești îl poate strica.
2. **Citiți ghidul** `docs/ghid_adnotare.md` și fixați-l înainte să începeți adnotarea.
3. **Generați împărțirea și foile de adnotare:**
   ```bash
   python scripts/pregateste_adnotare.py --force
   ```
   Folosiți `--force` doar dacă foile nu au fost încă completate, pentru că suprascrie adnotările.
   Rezultatul: 18 răspunsuri de calibrare (3 pe întrebare) și restul pentru test. Din setul de test se aleg 20 de răspunsuri pentru dubla adnotare, 4 din fiecare categorie.
4. **Adnotați independent:** adnotatorul A completează `adnotare_A.csv`, iar adnotatorul B completează `adnotare_B.csv`, în VS Code.
   - Fiecare rând înseamnă un răspuns și un criteriu. Primele coloane sunt cele de completat: `eticheta` (`i` / `p` / `n` sau `indeplinit` / `partial` / `neindeplinit`), `atipic` (`da` / `nu`, doar pe rândurile unde nu e deja `-`) și `observatii`, opțional. Ultimele coloane (întrebarea, răspunsul, criteriul) sunt doar de citit.
   - Dacă scrieți o virgulă în `observatii`, puneți tot textul între ghilimele.
   - Extensia **Rainbow CSV** colorează coloanele și face fișierul mult mai ușor de citit.
5. **Calculați acordul uman**, care este plafonul de referință pentru Metrica 1:
   ```bash
   python scripts/acord_uman.py
   ```
6. **Exportați etichetele finale:**
   ```bash
   python scripts/exporta_gold.py
   ```

## Varianta de referință și evaluarea

```bash
python scripts/baseline_cuvinte_cheie.py
python scripts/evalueaza.py rezultate/predictii_cuvinte_cheie.csv --nume cuvinte_cheie
```

Varianta de referință caută, pentru fiecare criteriu, grupe de cuvinte cheie (`data/cuvinte_cheie.json`). Dacă găsește toate grupele, eticheta e `indeplinit`; dacă găsește doar o parte, e `partial`; dacă nu găsește niciuna, e `neindeplinit`. Pattern-urile acoperă formele flexionare ale cuvintelor (ex. „mișcă / miște”), dar nu sinonimele sau parafrazele, la fel ca o verificare scrisă de profesor într-o platformă de teste.

`evalueaza.py` primește orice fișier de predicții cu coloanele `id_raspuns`, `id_criteriu`, `eticheta` (opțional și `rulare`, `nesigur`) și raportează:
- acordul, Cohen's kappa și kappa ponderat;
- precizia, recall-ul și F1 pentru „indeplinit”;
- acordul pe categorii de răspunsuri;
- eroarea medie a notei;
- rata de erori pe răspunsurile atipice;
- stabilitatea între rulări și calitatea marcajului „nesigur”.

## Sistemul cu Gemini

Configurare: în `.env` puneți `GEMINI_API_KEY=...`. Opțional puteți seta și `GEMINI_MODEL` (implicit `gemini-3.8-flash`), `GEMINI_TEMPERATURA` (implicit 0.2) și `GEMINI_PAUZA_SEC` (implicit 4, pauza dintre apeluri pentru planul gratuit).

Fluxul pentru un răspuns (`scripts/sistem.py`):
1. **Apelul 1, evaluarea pe criterii.** Promptul e în `prompts/evaluare.md` și conține 3 exemple din calibrare. Ieșirea e JSON validat (justificare, etichetă și încredere pentru fiecare criteriu, plus marcajul „atipic”). Dacă JSON-ul e invalid, se reîncearcă o dată.
2. **Apelul 2, indiciul.** Promptul e în `prompts/indiciu.md` și primește doar cel mai important criteriu neîndeplinit.
3. **Nota orientativă**, calculată în cod: `10 × Σ pondere × valoare`, cu îndeplinit = 1, parțial = 0,5, neîndeplinit = 0.
4. **Regula „nesigur”**: (a) încredere scăzută SAU (b) etichete diferite între rulări SAU (c) răspuns atipic SAU (d) ieșire invalidă.

```bash
# reglare pe calibrare (o rulare, ieftin)
python scripts/ruleaza_llm.py --set calibrare --rulari 1
python scripts/evalueaza.py rezultate/predictii_llm_calibrare.csv --nume llm_calibrare --set calibrare

# evaluarea finală pe test (3 rulări), cu promptul înghețat
python scripts/ruleaza_llm.py --set test
python scripts/evalueaza.py rezultate/predictii_llm_test.csv --nume llm --set test

# Metrica 2: completați corect / concret / fara_solutie în rezultate/indicii_llm_test.csv, apoi
python scripts/evalueaza_indicii.py rezultate/indicii_llm_test.csv
```

Toate apelurile se salvează în `rezultate/cache_llm.jsonl`, așa că o rulare întreruptă se reia fără să coste din nou. `--simulat` rulează fluxul cu un model simulat, fără API, doar ca să testați că totul merge. Rezultatele simulate nu se raportează. `--limita 5` rulează doar pe primele 5 răspunsuri.

## Interfața

```bash
streamlit run app.py
```

Profesorul alege o întrebare și un răspuns (din set sau scris nou), apoi apasă **Evaluează**. Vede etichetele cu justificările, indiciul, nota propusă și avertismentul pentru cazuri nesigure, după care **acceptă sau modifică** etichetele și indiciul. Nota finală se recalculează automat. Deciziile se salvează în `rezultate/decizii_profesor.csv`. Opțiunea „Verifică stabilitatea” rulează evaluarea de 3 ori.

Setul de **calibrare** se folosește pentru exemplele din prompt și pentru reglarea promptului și a pragurilor. Setul de **test** se folosește o singură dată, la evaluarea finală, cu promptul înghețat.

## Proveniența datelor

- Întrebările și grilele au fost scrise de echipă.
- Răspunsurile marcate `simulat_llm` au fost generate cu un model de limbaj (Claude, Anthropic), ca răspunsuri plauzibile de elevi de niveluri diferite, apoi citite și corectate de echipă. Evaluarea folosește un alt model (Gemini), deci generatorul și evaluatorul nu coincid.
- Răspunsurile `manual` au fost scrise de membrii echipei.
- Nu se folosesc date reale despre elevi.
