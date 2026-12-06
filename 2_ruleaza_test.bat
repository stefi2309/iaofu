@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist rezultate mkdir rezultate
set LOG=rezultate\log_test.txt

where python >nul 2>nul
if %errorlevel%==0 (set PY=python) else (set PY=py)

echo === Rulez Gemini pe setul de TEST (54 raspunsuri x 3 rulari, ~15-20 minute) ===
echo Rezultatul se scrie in %LOG%
%PY% scripts\ruleaza_llm.py --set test > %LOG% 2>&1
%PY% scripts\evalueaza.py rezultate\predictii_llm_test.csv --nume llm --set test >> %LOG% 2>&1
%PY% scripts\baseline_cuvinte_cheie.py >> %LOG% 2>&1
%PY% scripts\evalueaza.py rezultate\predictii_cuvinte_cheie.csv --nume cuvinte_cheie --set test >> %LOG% 2>&1
echo GATA >> %LOG%
type %LOG%
echo.
echo === Gata. Spune-i lui Claude ca a terminat. ===
pause
