"""Interfața pentru profesor (Streamlit).

Rulare (din rădăcina proiectului):
    streamlit run app.py
"""
import csv
import datetime as dt
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from common import DATA, ETICHETE, REZULTATE, calculeaza_nota, incarca_intrebari, incarca_raspunsuri  # noqa: E402
import config  # noqa: E402
from llm import ClientGemini, ClientSimulat  # noqa: E402
from sistem import construieste_exemple, evalueaza_raspuns  # noqa: E402

AFISARE = {"indeplinit": ("✅", "green", "îndeplinit"),
           "partial": ("🟡", "orange", "parțial"),
           "neindeplinit": ("❌", "red", "neîndeplinit")}
INCREDERE = {"ridicata": "ridicată", "medie": "medie", "scazuta": "scăzută"}

st.set_page_config(page_title="Feedback formativ", page_icon="📝", layout="wide")


@st.cache_data
def date():
    intrebari = incarca_intrebari()
    raspunsuri = incarca_raspunsuri(intrebari)
    split = pd.read_csv(DATA / "split.csv", dtype=str)
    return intrebari, raspunsuri, construieste_exemple(intrebari, raspunsuri, split)


@st.cache_resource
def client(simulat):
    if simulat:
        gold = DATA / "adnotare_gold.csv"
        return ClientSimulat(pd.read_csv(gold, dtype=str) if gold.exists() else None)
    return ClientGemini()


def salveaza_decizia(rand):
    REZULTATE.mkdir(exist_ok=True)
    cale = REZULTATE / "decizii_profesor.csv"
    nou = not cale.exists()
    with open(cale, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rand))
        if nou:
            w.writeheader()
        w.writerow(rand)


intrebari, raspunsuri, exemple = date()

# ---------------- bara laterală ----------------
with st.sidebar:
    st.header("Setări")
    are_cheie = bool(os.getenv("GEMINI_API_KEY"))
    simulat = st.toggle("Model simulat (fără API)", value=not are_cheie,
                        help="Pentru probe fără cheie. Rezultatele simulate nu sunt reale.")
    if not simulat and not are_cheie:
        st.error("Lipsește GEMINI_API_KEY în .env")
        st.stop()
    st.caption(f"Model: **{'simulat' if simulat else config.MODEL}** · temperatură {config.TEMPERATURA}")
    stabilitate = st.checkbox(f"Verifică stabilitatea ({config.N_RULARI} rulări)",
                              help="Evaluează de mai multe ori; dacă etichetele diferă, răspunsul e marcat nesigur.")
    st.divider()
    st.caption("Sistemul propune; profesorul decide. Nota este calculată în cod din etichete și ponderi.")

# ---------------- alegerea răspunsului ----------------
st.title("📝 Feedback formativ pentru răspunsuri scurte")

ids_q = list(intrebari)
qid = st.selectbox("Întrebarea", ids_q,
                   format_func=lambda i: f"{i} · {intrebari[i]['materie']} — {intrebari[i]['intrebare']}")
q = intrebari[qid]
with st.expander("Grila de criterii"):
    for c in q["criterii"]:
        st.markdown(f"- **{c['id']}** (pondere {c['pondere']}, importanță {c['importanta']}): {c['descriere']}")

sursa = st.radio("Răspunsul elevului", ["Din setul de date", "Răspuns nou"], horizontal=True)
if sursa == "Din setul de date":
    sub = raspunsuri[raspunsuri["id_raspuns"].str.startswith(qid)]
    rid = st.selectbox("Alege răspunsul", list(sub["id_raspuns"]),
                       format_func=lambda i: f"{i}: {sub.set_index('id_raspuns').loc[i, 'raspuns'][:90]}")
    text = sub.set_index("id_raspuns").loc[rid, "raspuns"]
    st.markdown(f"> {text}")
else:
    rid = None
    text = st.text_area("Scrie răspunsul elevului", height=90)

cheie_curenta = (qid, rid, text, simulat, stabilitate)
if st.session_state.get("cheie") != cheie_curenta:
    st.session_state.pop("rez", None)

if st.button("Evaluează", type="primary", disabled=not text.strip()):
    with st.spinner("Evaluez răspunsul..."):
        try:
            st.session_state.rez = evalueaza_raspuns(
                client(simulat), q, text, exemple,
                n_rulari=config.N_RULARI if stabilitate else 1, cu_indiciu=True, id_raspuns=rid)
            st.session_state.cheie = cheie_curenta
        except Exception as e:  # erori de rețea / API
            st.error(f"Evaluarea a eșuat: {e}")

rez = st.session_state.get("rez")
if not rez:
    st.stop()

# ---------------- rezultatul sistemului ----------------
st.divider()
if rez["nesigur"]:
    st.warning("⚠️ **Caz nesigur — verificați cu atenție.** Motive: " + "; ".join(rez["motive_nesigur"]))
if rez["atipic"]:
    st.info(f"Răspuns marcat ca **atipic** de model. {rez['motiv_atipic']}")

stanga, dreapta = st.columns([3, 2])
with stanga:
    st.subheader("Evaluarea pe criterii")
    for c in q["criterii"]:
        ev = rez["criterii"][c["id"]]
        icon, culoare, nume = AFISARE[ev["eticheta"]]
        with st.container(border=True):
            st.markdown(f"{icon} **:{culoare}[{nume}]** · {c['id']} · încredere {INCREDERE[ev['incredere']]}")
            st.caption(c["descriere"])
            st.write(ev["justificare"])
            if len(rez["rulari"]) > 1:
                toate = [AFISARE[r["criterii"][c["id"]]["eticheta"]][2] for r in rez["rulari"]]
                st.caption("Rulări: " + " · ".join(toate))
with dreapta:
    st.subheader("Indiciu pentru elev")
    st.info(rez["indiciu"] or "(indiciul nu a putut fi generat)")
    if rez["criteriu_vizat"]:
        st.caption(f"Vizează criteriul {rez['criteriu_vizat']}")
    st.metric("Notă propusă", f"{rez['nota_propusa']:g} / 10")
    st.caption("Propunere calculată în cod, nu notă finală.")

# ---------------- decizia profesorului ----------------
st.divider()
st.subheader("Decizia profesorului")
decizie = st.radio("Decizia", ["Accept", "Modific"], horizontal=True, label_visibility="collapsed")

etichete_finale = {cid: c["eticheta"] for cid, c in rez["criterii"].items()}
indiciu_final = rez["indiciu"]
if decizie == "Modific":
    cols = st.columns(len(q["criterii"]))
    for col, c in zip(cols, q["criterii"]):
        with col:
            etichete_finale[c["id"]] = st.selectbox(
                f"{c['id']}", ETICHETE, index=ETICHETE.index(etichete_finale[c["id"]]),
                format_func=lambda e: f"{AFISARE[e][0]} {AFISARE[e][2]}", key=f"et_{c['id']}")
    indiciu_final = st.text_area("Indiciul trimis elevului", value=rez["indiciu"])
nota_finala = calculeaza_nota(etichete_finale, q)
comentariu = st.text_input("Comentariu (opțional)")
st.markdown(f"**Nota finală: {nota_finala:g} / 10**")

if st.button("Salvează decizia"):
    salveaza_decizia({
        "moment": dt.datetime.now().isoformat(timespec="seconds"),
        "model": "simulat" if simulat else config.MODEL,
        "id_intrebare": qid, "id_raspuns": rid or "nou", "raspuns": text,
        "etichete_sistem": "; ".join(f"{k}={v['eticheta']}" for k, v in rez["criterii"].items()),
        "etichete_finale": "; ".join(f"{k}={v}" for k, v in etichete_finale.items()),
        "nota_sistem": rez["nota_propusa"], "nota_finala": nota_finala,
        "indiciu_sistem": rez["indiciu"], "indiciu_final": indiciu_final,
        "nesigur": "da" if rez["nesigur"] else "nu", "decizie": decizie, "comentariu": comentariu,
    })
    st.success("Decizia a fost salvată în rezultate/decizii_profesor.csv")
