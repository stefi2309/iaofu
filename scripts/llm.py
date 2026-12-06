"""Clientul pentru modelul de limbaj: Gemini (real) sau simulat (pentru teste fără cheie).

Toate apelurile reale se salvează în rezultate/cache_llm.jsonl, așa că o rulare repetată
cu același prompt, model, temperatură și număr de rulare nu mai costă nimic.
"""
import hashlib
import json
import os
import random
import time

from common import REZULTATE
import config


class ClientGemini:
    simulat = False

    def __init__(self, model=None, temperatura=None, cale_cache=None):
        if not os.getenv("GEMINI_API_KEY"):
            raise RuntimeError("Lipsește GEMINI_API_KEY. Puneți-o în fișierul .env din rădăcina proiectului.")
        from google import genai
        self._genai = genai
        self.client = genai.Client()
        self.model = model or config.MODEL
        self.temperatura = config.TEMPERATURA if temperatura is None else temperatura
        self.cale_cache = cale_cache or (REZULTATE / "cache_llm.jsonl")
        self.cache = {}
        if self.cale_cache.exists():
            with open(self.cale_cache, encoding="utf-8") as f:
                for linie in f:
                    x = json.loads(linie)
                    self.cache[x["cheie"]] = x

    def _cheie(self, prompt, cheie_extra):
        brut = f"{self.model}|{self.temperatura}|{cheie_extra}|{prompt}"
        return hashlib.sha256(brut.encode("utf-8")).hexdigest()

    def genereaza(self, prompt, schema, cheie_extra="", meta=None):
        """Întoarce (text_json, utilizare_tokeni, din_cache)."""
        from google.genai import errors, types

        cheie = self._cheie(prompt, cheie_extra)
        if cheie in self.cache:
            x = self.cache[cheie]
            return x["text"], x["utilizare"], True

        cfg = types.GenerateContentConfig(
            temperature=self.temperatura,
            response_mime_type="application/json",
            response_schema=schema,
        )
        asteptare = 10
        for incercare in range(config.MAX_REINCERCARI):
            try:
                resp = self.client.models.generate_content(model=self.model, contents=prompt, config=cfg)
                break
            except errors.APIError as e:
                cod = getattr(e, "code", None)
                if cod in (429, 500, 502, 503, 504) and incercare < config.MAX_REINCERCARI - 1:
                    print(f"   [API {cod}] reîncerc peste {asteptare}s...")
                    time.sleep(asteptare)
                    asteptare *= 2
                    continue
                raise
        um = resp.usage_metadata
        utilizare = {
            "intrare": getattr(um, "prompt_token_count", 0) or 0,
            "iesire": (getattr(um, "candidates_token_count", 0) or 0) + (getattr(um, "thoughts_token_count", 0) or 0),
        }
        text = resp.text or ""
        self.cache[cheie] = {"cheie": cheie, "model": self.model, "text": text, "utilizare": utilizare}
        REZULTATE.mkdir(exist_ok=True)
        with open(self.cale_cache, "a", encoding="utf-8") as f:
            f.write(json.dumps(self.cache[cheie], ensure_ascii=False) + "\n")
        time.sleep(config.PAUZA_SEC)
        return text, utilizare, False


class ClientSimulat:
    """Model SIMULAT, doar pentru testarea fluxului fără cheie API.

    Pentru răspunsurile din set pornește de la adnotarea de referință și introduce erori
    aleatoare (deterministe pentru aceeași rulare). Rezultatele lui NU se raportează.
    """
    simulat = True
    model = "simulat"

    def __init__(self, gold=None, rata_eroare=0.15):
        self.gold = gold  # DataFrame data/adnotare_gold.csv sau None
        self.rata = rata_eroare

    def genereaza(self, prompt, schema, cheie_extra="", meta=None):
        meta = meta or {}
        rng = random.Random(f"{meta.get('id_raspuns')}|{meta.get('rulare')}|{meta.get('tip')}|{cheie_extra}")
        utilizare = {"intrare": len(prompt) // 4, "iesire": 150}
        if meta.get("tip") == "indiciu":
            text = {"indiciu": "Ai pornit bine. Gândește-te: ce se întâmplă de fapt în situația descrisă de întrebare, pas cu pas?"}
            return json.dumps(text, ensure_ascii=False), utilizare, False

        etichete = ["neindeplinit", "partial", "indeplinit"]
        criterii, atipic = [], False
        g = None
        if self.gold is not None and meta.get("id_raspuns") is not None:
            g = self.gold[self.gold["id_raspuns"] == meta["id_raspuns"]]
            g = g if len(g) else None
        for cid in meta["criterii"]:
            if g is not None:
                et = g[g["id_criteriu"] == cid]["eticheta"].iloc[0]
                atipic = g["atipic"].iloc[0] == "da"
            else:
                et = rng.choice(etichete)
            if rng.random() < self.rata:
                i = etichete.index(et)
                et = etichete[max(0, min(2, i + rng.choice([-1, 1])))]
            criterii.append({"id_criteriu": cid, "justificare": "(simulat)", "eticheta": et,
                             "incredere": rng.choices(["ridicata", "medie", "scazuta"], [0.7, 0.2, 0.1])[0]})
        if rng.random() < 0.1:
            atipic = not atipic
        return json.dumps({"criterii": criterii, "atipic": atipic, "motiv_atipic": ""}, ensure_ascii=False), utilizare, False
