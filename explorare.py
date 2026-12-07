"""Explorarea datelor: întrebări, răspunsuri, adnotări și predicții, într-un singur tabel.

Rulare (din rădăcina proiectului):
    py -m streamlit run explorare.py

ATENȚIE: adnotatorul B NU folosește această pagină cât timp adnotează
(vede etichetele lui A și ale modelului, iar adnotarea nu mai e independentă).
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from agregare import construieste_tabel  # noqa: E402

st.set_page_config(page_title="Explorare date", page_icon="🔎", layout="wide")

SCURT = {"indeplinit": "✅", "partial": "🟡", "neindeplinit": "❌", "": "·"}


@st.cache_data
def incarca(set_llm):
    return construieste_tabel(set_llm)


# ---------------- filtre ----------------
st.title("🔎 Explorare: răspunsuri, adnotări și predicții")
st.caption("C1/C2 = criteriile întrebării · A, B = adnotatorii · LLM = Gemini (rularea 1) · KW = cuvinte cheie · "
           "✅ îndeplinit · 🟡 parțial · ❌ neîndeplinit · · lipsă")
st.warning("Adnotatorul B nu folosește această pagină cât timp adnotează.", icon="⚠️")

with st.sidebar:
    st.header("Filtre")
    set_llm = st.radio("Predicțiile Gemini din setul", ["test", "calibrare"], horizontal=True)
    intrebari, df = incarca(set_llm)
    f_q = st.multiselect("Întrebarea", list(intrebari), format_func=lambda i: f"{i} – {intrebari[i]['intrebare']}")
    f_set = st.multiselect("Setul", sorted(x for x in df["set"].unique() if x))
    f_cat = st.multiselect("Categoria", sorted(df["categorie"].unique()))
    f_sursa = st.multiselect("Sursa", sorted(df["sursa"].unique()))
    st.divider()
    doar = st.radio("Arată doar", ["toate", "dezacord A – Gemini", "dezacord A – B", "dezacord A – cuvinte cheie",
                                   "marcate nesigur", "etichete instabile între rulări", "fără adnotare A"])
    cauta = st.text_input("Caută în textul răspunsului")
    if st.button("Reîncarcă fișierele"):
        st.cache_data.clear()
        st.rerun()

v = df.copy()
if f_q:
    v = v[v["întrebare"].isin(f_q)]
if f_set:
    v = v[v["set"].isin(f_set)]
if f_cat:
    v = v[v["categorie"].isin(f_cat)]
if f_sursa:
    v = v[v["sursa"].isin(f_sursa)]
if cauta:
    v = v[v["răspuns"].str.contains(cauta, case=False, na=False)]
filtru = {"dezacord A – Gemini": "dezacord A-LLM", "dezacord A – B": "dezacord A-B", "dezacord A – cuvinte cheie": "dezacord A-KW"}
if doar in filtru:
    v = v[v[filtru[doar]]]
elif doar == "marcate nesigur":
    v = v[v["nesigur"] == "da"]
elif doar == "etichete instabile între rulări":
    v = v[v["_C1 instabil"] | v["_C2 instabil"]]
elif doar == "fără adnotare A":
    v = v[(v["C1 A"] == "") | (v["C2 A"] == "")]

# ---------------- rezumat ----------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Răspunsuri afișate", len(v))
c2.metric("Dezacord A – Gemini", int(v["dezacord A-LLM"].sum()))
c3.metric("Dezacord A – B", int(v["dezacord A-B"].sum()))
c4.metric("Dezacord A – cuvinte cheie", int(v["dezacord A-KW"].sum()))

# ---------------- tabelul ----------------
afis = v.copy()
for col in [c for c in afis.columns if c.startswith("C") and c[1].isdigit()]:
    afis[col] = afis[col].map(lambda e: SCURT.get(e, e))
coloane = ["id", "set", "categorie", "răspuns",
           "C1 A", "C1 B", "C1 LLM", "C1 KW", "C2 A", "C2 B", "C2 LLM", "C2 KW",
           "atipic A", "atipic LLM", "nesigur", "notă A", "notă LLM", "notă KW"]
_cfg = dict(hide_index=True, height=420, column_config={"răspuns": st.column_config.TextColumn(width="large")})
try:
    st.dataframe(afis[coloane], width="stretch", **_cfg)
except TypeError:  # versiuni mai vechi de Streamlit
    st.dataframe(afis[coloane], use_container_width=True, **_cfg)

st.download_button("Descarcă tabelul filtrat (CSV)",
                   v[[c for c in v.columns if not c.startswith("_")]].to_csv(index=False).encode("utf-8-sig"),
                   file_name="explorare.csv", mime="text/csv")

# ---------------- detalii ----------------
st.divider()
st.subheader("Detalii pentru un răspuns")
if len(v):
    rid = st.selectbox("Răspunsul", list(v["id"]), format_func=lambda i: f"{i}: {v.set_index('id').loc[i, 'răspuns'][:100]}")
    x = v.set_index("id").loc[rid]
    q = intrebari[x["întrebare"]]
    st.markdown(f"**{q['intrebare']}**  \n_{x['categorie']} · {x['set']} · {x['sursa']}_")
    st.markdown(f"> {x['răspuns']}")
    for k, c in enumerate(q["criterii"], 1):
        with st.container(border=True):
            st.markdown(f"**C{k} · {c['id']}** (pondere {c['pondere']}) — {c['descriere']}")
            st.markdown(" · ".join(f"{s}: {SCURT.get(x[f'C{k} {s}'], '')} {x[f'C{k} {s}'] or '–'}"
                                   for s in ["A", "B", "LLM", "KW"]))
            if x[f"C{k} LLM toate rulările"]:
                st.caption(f"Gemini în toate rulările: {x[f'C{k} LLM toate rulările']}")
            if x[f"C{k} justificare LLM"]:
                st.caption(f"Justificarea lui Gemini: {x[f'C{k} justificare LLM']}")
    if x["observații A"]:
        st.info(f"Observațiile adnotatorului A: {x['observații A']}")
    if x["indiciu"]:
        st.success(f"Indiciul generat ({x['indiciu criteriu']}): {x['indiciu']}")
else:
    st.write("Niciun răspuns nu corespunde filtrelor.")
