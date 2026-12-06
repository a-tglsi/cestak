"""Cesťák – vyúčtování zahraniční pracovní cesty (Streamlit)."""
from __future__ import annotations

from datetime import date, datetime, time

import pandas as pd
import streamlit as st

from cestak.calc import Usek, Vydaj, Zaloha, bez_dokladu, nacti_sazby, spocitej
from cestak.cnb import kurzy_k_datu
from cestak.pdf import Hlavicka, vytvor_pdf

st.set_page_config(page_title="Cesťák – vyúčtování zahraniční cesty", page_icon="🧳", layout="wide")

SAZBY = nacti_sazby(2026)
ZEME = sorted(SAZBY, key=lambda z: (z == "Ostatní země", z))
MENY = ["CZK", "EUR", "USD", "GBP", "CHF", "PLN", "HUF", "RON", "TRY", "UAH", "MDL", "SEK", "NOK", "DKK", "JPY"]


# ------------------------------------------------------------------ demo / prázdný formulář
HLAVICKA_DEMO = {
    "jmeno": "Jan Novák", "firma": "Ukázková s.r.o.", "zakazka": "", "ucel": "Kontrola polí",
    "doprava": "služební auto", "ucet": "stejný jako pro výplatu",
    "zac_den": date(2026, 9, 29), "zac_cas": time(12, 0), "kon_den": date(2026, 10, 10), "kon_cas": time(17, 0),
    "misto_zac": "Praha", "misto_kon": "Praha",
}
EDITORY = ("useky", "zalohy", "vydaje", "dny")


def _vycisti_editory() -> None:
    for k in EDITORY:
        st.session_state.pop(k, None)
    for k in [k for k in st.session_state if str(k).startswith("kurzy_")]:
        del st.session_state[k]


def prazdny_formular() -> None:
    _vycisti_editory()
    dnes = date.today()
    st.session_state.update({
        "jmeno": "", "firma": "", "zakazka": "", "ucel": "", "doprava": "", "ucet": "",
        "zac_den": dnes, "zac_cas": time(8, 0), "kon_den": dnes, "kon_cas": time(18, 0),
        "misto_zac": "", "misto_kon": "",
        "useky_init": pd.DataFrame({"Země": pd.Series(dtype="object"),
                                    "Vstup do země": pd.Series(dtype="datetime64[ns]"),
                                    "Výstup ze země": pd.Series(dtype="datetime64[ns]")}),
        "zalohy_init": pd.DataFrame({"Datum": pd.Series(dtype="datetime64[ns]"), "Měna": pd.Series(dtype="object"),
                                     "Částka": pd.Series(dtype="float"), "Poznámka": pd.Series(dtype="object")}),
        "vydaje_init": pd.DataFrame({"Datum": pd.Series(dtype="datetime64[ns]"), "Popis": pd.Series(dtype="object"),
                                     "Doklad č.": pd.Series(dtype="object"), "Měna": pd.Series(dtype="object"),
                                     "Částka": pd.Series(dtype="float"), "Účtovat": pd.Series(dtype="bool"),
                                     "Mám doklad": pd.Series(dtype="bool")}),
        "jidla": {},
        "rezim": "prazdny",
    })


def demo_data() -> None:
    _vycisti_editory()
    st.session_state.update(HLAVICKA_DEMO)
    st.session_state.rezim = "demo"
    st.session_state.useky_init = pd.DataFrame({
        "Země": ["Polsko", "Ukrajina", "Polsko"],
        "Vstup do země": pd.to_datetime(["2026-09-29 16:30", "2026-09-30 04:00", "2026-10-10 09:00"]),
        "Výstup ze země": pd.to_datetime(["2026-09-30 04:00", "2026-10-10 09:00", "2026-10-10 15:00"]),
    })
    st.session_state.zalohy_init = pd.DataFrame({
        "Datum": pd.to_datetime(["2026-09-25"]), "Měna": ["CZK"], "Částka": [5000.0], "Poznámka": ["hotově"],
    })
    st.session_state.vydaje_init = pd.DataFrame({
        "Datum": pd.to_datetime(["2026-09-30", "2026-10-02", "2026-10-07", "2026-10-08"]),
        "Popis": ["ubytování", "nafta", "ubytování", "parkovné"],
        "Doklad č.": ["1, 2, 3", "4–8", "9", ""],
        "Měna": ["UAH", "UAH", "UAH", "UAH"],
        "Částka": [22250.0, 12976.58, 4560.0, 200.0],
        "Účtovat": [True, True, True, True],
        "Mám doklad": [True, True, True, False],
    })
    st.session_state.jidla = {}


if "useky_init" not in st.session_state:
    demo_data()


def prazdne_na_none(x):
    return None if pd.isna(x) else x


def jen_datum(x):
    """Z hodnoty z tabulky udělá čisté datum (bez 00:00)."""
    if x is None or pd.isna(x):
        return None
    return pd.Timestamp(x).date()


# ------------------------------------------------------------------ hlavička
st.title("🧳 Vyúčtování zahraniční pracovní cesty")
st.caption("Stravné podle § 170 ZP a sazeb vyhlášky č. 489/2025 Sb., kurzy ČNB ke dni nástupu cesty "
           "se stahují automaticky.")

if st.session_state.rezim == "demo":
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.info("👀 Prohlížíš si **ukázkovou cestu** (smyšlený zaměstnanec, skutečné sazby a kurzy ČNB). "
            "Můžeš v ní cokoli změnit, nebo začít od nuly.")
    c2.button("✏️ Začít s prázdným formulářem", on_click=prazdny_formular, type="primary", width="stretch")
else:
    st.button("↺ Načíst ukázkovou cestu", on_click=demo_data)

st.subheader("1. Zaměstnanec a cesta")
c1, c2, c3 = st.columns(3)
jmeno = c1.text_input("Jméno a příjmení", key="jmeno")
firma = c2.text_input("Středisko / firma", key="firma")
zakazka = c3.text_input("Číslo zakázky / VS", key="zakazka")
ucel = c1.text_input("Účel cesty", key="ucel")
doprava = c2.text_input("Dopravní prostředek", key="doprava")
ucet = c3.text_input("Číslo účtu pro doplatek", key="ucet")

c1, c2, c3, c4 = st.columns(4)
zac_den = c1.date_input("Začátek cesty", key="zac_den", format="DD.MM.YYYY")
zac_cas = c2.time_input("Čas začátku", key="zac_cas")
kon_den = c3.date_input("Konec cesty", key="kon_den", format="DD.MM.YYYY")
kon_cas = c4.time_input("Čas konce", key="kon_cas")
misto_zac = c1.text_input("Místo zahájení", key="misto_zac")
misto_kon = c2.text_input("Místo ukončení", key="misto_kon")
zacatek = datetime.combine(zac_den, zac_cas)
konec = datetime.combine(kon_den, kon_cas)

# ------------------------------------------------------------------ úseky
st.subheader("2. Úseky v zahraničí")
st.caption("Každou zemi zvlášť, po sobě bez překryvu (výstup z jedné země = vstup do další). "
           "Měna a sazba se doplní samy.")
useky_df = st.data_editor(
    st.session_state.useky_init, key="useky", num_rows="dynamic", width="stretch",
    column_config={
        "Země": st.column_config.SelectboxColumn(options=ZEME, required=True, width="medium"),
        "Vstup do země": st.column_config.DatetimeColumn(format="D. M. YYYY HH:mm", step=60, required=True),
        "Výstup ze země": st.column_config.DatetimeColumn(format="D. M. YYYY HH:mm", step=60, required=True),
    },
)

useky: list[Usek] = []
for _, r in useky_df.iterrows():
    if pd.isna(r["Země"]) or pd.isna(r["Vstup do země"]) or pd.isna(r["Výstup ze země"]):
        continue
    mena, sazba = SAZBY.get(r["Země"], ("", 0.0))
    useky.append(Usek(r["Země"], r["Vstup do země"].to_pydatetime(), r["Výstup ze země"].to_pydatetime(),
                      mena, sazba))

if useky:
    st.caption("Sazby podle vyhlášky: " + " · ".join(
        dict.fromkeys(f"{u.zeme} {u.sazba:g} {u.mena}/den" for u in useky)))

# ------------------------------------------------------------------ zálohy, výdaje
st.subheader("3. Vyplacené zálohy")
zalohy_df = st.data_editor(
    st.session_state.zalohy_init, key="zalohy", num_rows="dynamic", width="stretch",
    column_config={
        "Datum": st.column_config.DateColumn(format="D. M. YYYY"),
        "Měna": st.column_config.SelectboxColumn(options=MENY, required=True),
        "Částka": st.column_config.NumberColumn(min_value=0, format="%.2f"),
    },
)
zalohy = [Zaloha(r["Měna"], float(r["Částka"]), jen_datum(r["Datum"]), r["Poznámka"] or "")
          for _, r in zalohy_df.iterrows() if not pd.isna(r["Měna"]) and not pd.isna(r["Částka"])]

st.subheader("4. Výdaje")
st.caption("**Účtovat** vypni, když platila firma přímo (firemní karta, faktura). "
           "**Mám doklad** vypni u výdajů bez účtenky – automaticky se přidají do čestného prohlášení.")
vydaje_df = st.data_editor(
    st.session_state.vydaje_init, key="vydaje", num_rows="dynamic", width="stretch",
    column_config={
        "Datum": st.column_config.DateColumn(format="D. M. YYYY"),
        "Měna": st.column_config.SelectboxColumn(options=MENY, required=True),
        "Částka": st.column_config.NumberColumn(min_value=0, format="%.2f"),
        "Účtovat": st.column_config.CheckboxColumn(default=True),
        "Mám doklad": st.column_config.CheckboxColumn(default=True),
    },
)
vydaje = [Vydaj(r["Popis"] or "", r["Měna"], float(r["Částka"]), bool(r["Účtovat"]), bool(r["Mám doklad"]),
                jen_datum(r["Datum"]), r["Doklad č."] or "")
          for _, r in vydaje_df.iterrows() if not pd.isna(r["Měna"]) and not pd.isna(r["Částka"])]


# ------------------------------------------------------------------ kurzy ČNB
@st.cache_data(ttl=6 * 3600, show_spinner="Stahuji kurzy ČNB…")
def nacti_kurzy(den: date, meny: tuple[str, ...]):
    return kurzy_k_datu(den, set(meny))


pouzite_meny = sorted({u.mena for u in useky} | {z.mena for z in zalohy} | {v.mena for v in vydaje})
kurzy_cnb, chyby_cnb = nacti_kurzy(zacatek.date(), tuple(pouzite_meny))

# ------------------------------------------------------------------ stravné po dnech
predbezne = spocitej(useky, zalohy, vydaje, kurzy_cnb, st.session_state.jidla)

st.subheader("5. Stravné po dnech")
st.caption("Za každý den se použije sazba státu, kde jsi byl/a nejdéle. "
           "Do sloupce **Jídel** zadej počet bezplatných jídel (snídaně v hotelu apod.).")
dny_df = pd.DataFrame([{
    "Datum": d.datum, "Hodin": d.hodin_celkem, "Rozhodující stát": d.zeme,
    "Sazba": f"{d.sazba:g} {d.mena}" if d.mena else "",
    "Nárok": {0: "0", 1 / 3: "1/3", 2 / 3: "2/3", 1: "plná"}.get(d.podil, ""),
    "Jídel": d.jidel, "Stravné": d.stravne, "Měna": d.mena,
} for d in predbezne.dny])

if not dny_df.empty:
    upraveno = st.data_editor(
        dny_df, key="dny", hide_index=True, width="stretch",
        disabled=[c for c in dny_df.columns if c != "Jídel"],
        column_config={
            "Datum": st.column_config.DateColumn(format="D. M. YYYY"),
            "Jídel": st.column_config.NumberColumn(min_value=0, max_value=3, step=1),
            "Stravné": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    nove = {pd.Timestamp(r["Datum"]).date(): int(r["Jídel"] or 0) for _, r in upraveno.iterrows() if r["Jídel"]}
    if nove != st.session_state.jidla:
        st.session_state.jidla = nove
        st.rerun()
else:
    st.info("Zadej aspoň jeden úsek v zahraničí.")

# ------------------------------------------------------------------ souhrn
st.subheader("6. Souhrn a finální saldo")
for chyba in chyby_cnb:
    st.warning(chyba)

with st.expander(f"Kurzy ČNB k {zacatek:%-d. %-m. %Y} (můžeš přepsat ručně)", expanded=False):
    kurzy_df = pd.DataFrame({"Měna": [m for m in pouzite_meny if m != "CZK"],
                             "Kurz (CZK za 1 jednotku)": [kurzy_cnb.get(m) for m in pouzite_meny if m != "CZK"]})
    kurzy_upr = st.data_editor(kurzy_df, key=f"kurzy_{zacatek.date()}_{'-'.join(pouzite_meny)}", hide_index=True,
                               disabled=["Měna"], column_config={
                                   "Kurz (CZK za 1 jednotku)": st.column_config.NumberColumn(format="%.5f")})
    kurzy = {r["Měna"]: prazdne_na_none(r["Kurz (CZK za 1 jednotku)"]) for _, r in kurzy_upr.iterrows()}

vysledek = spocitej(useky, zalohy, vydaje, kurzy, st.session_state.jidla)
for w in vysledek.varovani:
    st.warning("⚠️ " + w)

souhrn_df = pd.DataFrame([{
    "Měna": r.mena, "Kurz": r.kurz, "Stravné": r.stravne, "Výdaje": r.vydaje, "Zálohy": r.zalohy,
    "Saldo v měně": r.saldo, "Saldo v CZK": r.saldo_czk,
} for r in vysledek.souhrn])
if not souhrn_df.empty:
    st.dataframe(souhrn_df, hide_index=True, width="stretch", column_config={
        c: st.column_config.NumberColumn(format="%.2f") for c in souhrn_df.columns if c not in ("Měna", "Kurz")
    } | {"Kurz": st.column_config.NumberColumn(format="%.5f")})

celkem = vysledek.celkem_czk
text = "Firma doplatí zaměstnanci" if celkem > 0 else "Zaměstnanec vrací firmě" if celkem < 0 else "Vyrovnáno"
barva = "green" if celkem > 0 else "red" if celkem < 0 else "gray"
cislo = f"{abs(celkem):,.2f}".replace(",", " ").replace(".", ",")
st.markdown(f"### {text}: :{barva}[{cislo} Kč]")

# ------------------------------------------------------------------ PDF
st.subheader("7. Export")
c1, c2 = st.columns(2)
datum_vyuct = c1.date_input("Datum vyúčtování", date.today(), format="DD.MM.YYYY")
misto_podpisu = c2.text_input("Místo podpisu čestného prohlášení (6. pád)", "Praze",
                              help="Do věty „V … dne“, tedy např. „Praze“, „Brně“.")

if bez_dokladu(vydaje):
    st.caption(f"📝 PDF obsahuje i čestné prohlášení pro {len(bez_dokladu(vydaje))} výdaj(e) bez dokladu.")

hlavicka = Hlavicka(jmeno, firma, ucel, doprava, zakazka, zacatek, konec, misto_zac, misto_kon, ucet,
                    datum_vyuct, misto_podpisu)
st.download_button(
    "⬇️ Stáhnout vyúčtování (PDF)", data=vytvor_pdf(hlavicka, useky, zalohy, vydaje, vysledek),
    file_name=f"vyuctovani_{zacatek:%Y-%m-%d}_{jmeno.replace(' ', '_')}.pdf", mime="application/pdf",
    type="primary", disabled=not useky,
)

