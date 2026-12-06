"""Setările sistemului. Valorile din .env (dacă există) au prioritate."""
import os

from common import ROOT

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

# Modelul Gemini (vezi https://ai.google.dev/gemini-api/docs/models)
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
TEMPERATURA = float(os.getenv("GEMINI_TEMPERATURA", "0.2"))

# Pauză între apeluri (secunde), ca să nu depășim limita planului gratuit
PAUZA_SEC = float(os.getenv("GEMINI_PAUZA_SEC", "4"))
MAX_REINCERCARI = 5  # la eroare 429 / 5xx, cu așteptare exponențială

# Câte rulări pentru evaluare (stabilitate + regula (b) pentru „nesigur”)
N_RULARI = 3

# Regula pentru „nesigur”: un răspuns e nesigur dacă
#   (a) cel puțin un criteriu are încredere în NESIGUR_INCREDERE, SAU
#   (b) un criteriu primește etichete diferite în rulări diferite, SAU
#   (c) modelul marchează răspunsul ca atipic, SAU
#   (d) ieșirea a fost invalidă (după reîncercare).
NESIGUR_INCREDERE = {"scazuta"}

# Prețuri pe 1 milion de tokeni (USD), pentru estimarea costului.
# Completați din https://ai.google.dev/gemini-api/docs/pricing pentru modelul ales.
# Pe planul gratuit costul efectiv este 0.
PRET_INTRARE_1M = float(os.getenv("PRET_INTRARE_1M", "0"))
PRET_IESIRE_1M = float(os.getenv("PRET_IESIRE_1M", "0"))
