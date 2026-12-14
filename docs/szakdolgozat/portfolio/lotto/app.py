from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

import pandas as pd
import plotly.express as px
import streamlit as st

from lotto_core import (
    SZAMOK,
    SZAM_OSZLOPOK,
    eves_trend,
    forro_hideg_szamok,
    mintazat_adatok,
    szampar_matrix,
    teljes_gyakorisag,
    tisztit_adatok,
    top_szamparok,
    utolso_huzasok_osszehasonlitasa,
)


ALAP_ADATFAJL = Path("szamok.xlsx")
TELJES_SZELESSEG = "stretch"


st.set_page_config(
    page_title="Ötöslottó interaktív elemzés",
    page_icon="🎲",
    layout="wide",
)


@st.cache_data
def betolt_excel_alapertelmezett(fajlnev: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    return betolt_excel(Path(fajlnev))


def betolt_excel(fajlnev: Path | BinaryIO) -> tuple[pd.DataFrame, pd.DataFrame]:
    nyers_df = pd.read_excel(fajlnev)
    return nyers_df, tisztit_adatok(nyers_df)


def szam_formazasa(ertek: int) -> str:
    return f"{ertek:,}".replace(",", " ")


def metrikak(nyers_df: pd.DataFrame, df: pd.DataFrame) -> None:
    hianyzo_datum_db = int(nyers_df["Dátum"].isna().sum()) if "Dátum" in nyers_df else 0
    min_datum = df["Dátum"].min().date()
    max_datum = df["Dátum"].max().date()

    oszlopok = st.columns(4)
    oszlopok[0].metric("Nyers sorok", szam_formazasa(len(nyers_df)))
    oszlopok[1].metric("Érvényes sorok", szam_formazasa(len(df)))
    oszlopok[2].metric("Hiányzó dátum", szam_formazasa(hianyzo_datum_db))
    oszlopok[3].metric("Időtartomány", f"{min_datum} - {max_datum}")


def szurt_adatok(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    st.sidebar.header("Szűrők")

    min_datum = df["Dátum"].min().date()
    max_datum = df["Dátum"].max().date()
    datum_tartomany = st.sidebar.date_input(
        "Dátumtartomány",
        value=(min_datum, max_datum),
        min_value=min_datum,
        max_value=max_datum,
    )
    if isinstance(datum_tartomany, tuple) and len(datum_tartomany) == 2:
        kezdo_datum, veg_datum = datum_tartomany
    else:
        kezdo_datum, veg_datum = min_datum, max_datum

    also, felso = st.sidebar.slider("Nyerőszám tartomány", 1, 90, (1, 90))
    kijelolt_szamok = st.sidebar.multiselect(
        "Csak ezeket tartalmazó húzások",
        options=list(SZAMOK),
        default=[],
    )
    utolso_n = st.sidebar.slider("Forró-hideg összehasonlítás alapja", 20, 500, 200, step=10)

    szurt_df = df[df["Dátum"].dt.date.between(kezdo_datum, veg_datum)].copy()
    szamok_df = szurt_df[SZAM_OSZLOPOK]
    tartomany_maszk = (szamok_df.ge(also) & szamok_df.le(felso)).any(axis=1)
    szurt_df = szurt_df[tartomany_maszk].copy()

    if kijelolt_szamok:
        kijelolt_halmaz = set(kijelolt_szamok)
        tartalmaz_maszk = szurt_df[SZAM_OSZLOPOK].isin(kijelolt_halmaz).any(axis=1)
        szurt_df = szurt_df[tartalmaz_maszk].copy()

    return szurt_df, utolso_n


def gyakorisag_abra(df: pd.DataFrame) -> None:
    abra = px.bar(
        teljes_gyakorisag(df),
        x="Szám",
        y="Előfordulás_db",
        title="Számok előfordulása a kiválasztott adathalmazon",
    )
    abra.update_layout(xaxis_dtick=5, yaxis_title="Előfordulások száma")
    st.plotly_chart(abra, width=TELJES_SZELESSEG)


def forro_hideg_abra(df: pd.DataFrame, utolso_n: int) -> None:
    osszehasonlitas_df = utolso_huzasok_osszehasonlitasa(df, utolso_n)
    _, _, abra_df = forro_hideg_szamok(osszehasonlitas_df)
    tenyleges_n = min(utolso_n, len(df))

    abra = px.bar(
        abra_df,
        x="Szám",
        y="Eltérés",
        color="Típus",
        title=f"Forró és hideg számok az utolsó {tenyleges_n} húzás alapján",
        color_discrete_map={"Forró": "#c2410c", "Hideg": "#2563eb"},
    )
    abra.update_layout(xaxis_dtick=1)
    st.plotly_chart(abra, width=TELJES_SZELESSEG)


def szampar_abra(df: pd.DataFrame, top_db: int) -> None:
    parok_df = top_szamparok(df, darab=top_db)
    abra = px.bar(
        parok_df,
        x="Számpár",
        y="Együtt_előfordulás_db",
        title=f"Top {top_db} együtt előforduló számpár",
    )
    st.plotly_chart(abra, width=TELJES_SZELESSEG)
    st.dataframe(parok_df, width=TELJES_SZELESSEG, hide_index=True)


def szampar_hoterkep(df: pd.DataFrame, minimum: int) -> None:
    abra = px.imshow(
        szampar_matrix(df, minimum),
        labels=dict(x="Szám", y="Szám", color="Együtt"),
        title=f"Számpárok hőtérképe legalább {minimum} közös előfordulással",
        aspect="auto",
        color_continuous_scale="Viridis",
    )
    st.plotly_chart(abra, width=TELJES_SZELESSEG)


def osszeg_es_paritas_abra(df: pd.DataFrame) -> None:
    seged_df = mintazat_adatok(df)

    bal, jobb = st.columns(2)
    with bal:
        abra = px.histogram(
            seged_df,
            x="Számok összege",
            nbins=40,
            title="Húzásonkénti számösszegek eloszlása",
        )
        st.plotly_chart(abra, width=TELJES_SZELESSEG)

    with jobb:
        paritas_df = (
            seged_df.groupby(["Páratlan számok", "Páros számok"])
            .size()
            .reset_index(name="Húzások száma")
        )
        paritas_df["Megoszlás"] = (
            paritas_df["Páratlan számok"].astype(str)
            + " páratlan / "
            + paritas_df["Páros számok"].astype(str)
            + " páros"
        )
        abra = px.bar(
            paritas_df,
            x="Megoszlás",
            y="Húzások száma",
            title="Páros-páratlan mintázatok",
        )
        st.plotly_chart(abra, width=TELJES_SZELESSEG)


def eves_trend_abra(df: pd.DataFrame, valasztott_szamok: list[int]) -> None:
    if not valasztott_szamok:
        st.info("Válassz ki legalább egy számot az éves trendhez.")
        return

    abra = px.line(
        eves_trend(df, valasztott_szamok),
        x="Év",
        y="Előfordulás",
        color="Szám",
        markers=True,
        title="Kiválasztott számok éves előfordulása",
    )
    st.plotly_chart(abra, width=TELJES_SZELESSEG)


def betolt_adatforras() -> tuple[pd.DataFrame, pd.DataFrame]:
    feltoltott_fajl = st.sidebar.file_uploader("Másik Excel adatfájl betöltése", type=["xlsx"])

    if feltoltott_fajl is None:
        return betolt_excel_alapertelmezett(str(ALAP_ADATFAJL))

    return betolt_excel(feltoltott_fajl)


def main() -> None:
    st.title("Ötöslottó interaktív elemzés")

    try:
        nyers_df, df = betolt_adatforras()
    except Exception as hiba:
        st.error(f"Az adatbeolvasás nem sikerült: {hiba}")
        st.stop()

    metrikak(nyers_df, df)
    szurt_df, utolso_n = szurt_adatok(df)

    if szurt_df.empty:
        st.warning("A jelenlegi szűrőkkel nincs megjeleníthető húzás.")
        st.stop()

    st.caption(f"A jelenlegi szűrés {len(szurt_df)} érvényes húzást tartalmaz.")

    nezet = st.radio(
        "Nézet",
        ["Gyakoriság", "Forró-hideg", "Számpárok", "Mintázatok", "Éves trend"],
        horizontal=True,
    )

    if nezet == "Gyakoriság":
        gyakorisag_abra(szurt_df)

    elif nezet == "Forró-hideg":
        forro_hideg_abra(szurt_df, utolso_n)

    elif nezet == "Számpárok":
        top_db = st.slider("Megjelenített számpárok száma", 5, 40, 15)
        szampar_abra(szurt_df, top_db)
        minimum = st.slider("Hőtérkép minimum együtt-előfordulás", 2, 12, 5)
        szampar_hoterkep(szurt_df, minimum)

    elif nezet == "Mintázatok":
        osszeg_es_paritas_abra(szurt_df)

    else:
        trend_szamok = st.multiselect(
            "Éves trendhez kiválasztott számok",
            options=list(SZAMOK),
            default=[1, 51, 77],
        )
        eves_trend_abra(szurt_df, trend_szamok)

    with st.expander("Szűrt adatok megtekintése"):
        st.dataframe(szurt_df, width=TELJES_SZELESSEG, hide_index=True)


if __name__ == "__main__":
    main()
