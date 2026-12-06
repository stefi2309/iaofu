@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist rezultate mkdir rezultate
set LOG=rezultate\log_calibrare.txt

where python >nul 2>nul
if %errorlevel%==0 (set PY=python) else (set PY=py)

echo === Instalez pachetele (o singura data) ===
%PY% -m pip install -q -r requirements.txt
if errorlevel 1 (echo EROARE la instalarea pachetelor & pause & exit /b 1)

echo === Rulez Gemini pe setul de CALIBRARE (18 raspunsuri, ~3 minute) ===
echo Rezultatul se scrie in %LOG%
%PY% scripts\ruleaza_llm.py --set calibrare --rulari 1 > %LOG% 2>&1
%PY% scripts\evalueaza.py rezultate\predictii_llm_calibrare.csv --nume llm_calibrare --set calibrare >> %LOG% 2>&1
%PY% scripts\baseline_cuvinte_cheie.py >> %LOG% 2>&1
%PY% scripts\evalueaza.py rezultate\predictii_cuvinte_cheie.csv --nume cuvinte_cheie_calibrare --set calibrare >> %LOG% 2>&1
echo GATA >> %LOG%
type %LOG%
echo.
echo === Gata. Spune-i lui Claude ca a terminat. ===
pause
