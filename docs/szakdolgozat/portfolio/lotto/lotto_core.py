from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path

import pandas as pd


SZAM_OSZLOPOK = ["N1", "N2", "N3", "N4", "N5"]
SZAMOK = range(1, 91)


def betolt_adatok(fajlnev: Path) -> pd.DataFrame:
    """Beolvassa, ellenorzi es idorendbe rendezi a lottoadatokat."""
    if not fajlnev.exists():
        raise FileNotFoundError(f"Nem talalhato a bemeneti fajl: {fajlnev}")

    return tisztit_adatok(pd.read_excel(fajlnev))


def tisztit_adatok(df: pd.DataFrame) -> pd.DataFrame:
    """Ellenorzi, tisztitja es idorendbe rendezi a lottoadatokat."""
    hianyzo_oszlopok = {"Dátum", *SZAM_OSZLOPOK}.difference(df.columns)

    if hianyzo_oszlopok:
        hianyzo_lista = ", ".join(sorted(hianyzo_oszlopok))
        raise ValueError(f"Hianyzo oszlop(ok) az Excel fajlban: {hianyzo_lista}")

    tisztitott_df = df.copy()
    tisztitott_df["Dátum"] = pd.to_datetime(
        tisztitott_df["Dátum"],
        format="%Y.%m.%d.",
        errors="coerce",
    )

    for oszlop in SZAM_OSZLOPOK:
        tisztitott_df[oszlop] = pd.to_numeric(tisztitott_df[oszlop], errors="coerce")

    tisztitott_df = tisztitott_df.dropna(subset=["Dátum", *SZAM_OSZLOPOK]).copy()
    tisztitott_df[SZAM_OSZLOPOK] = tisztitott_df[SZAM_OSZLOPOK].astype(int)

    ervenytelen = ~tisztitott_df[SZAM_OSZLOPOK].apply(
        lambda sor: sor.between(1, 90).all(),
        axis=1,
    )
    if ervenytelen.any():
        raise ValueError("A nyeroszamok kozott van 1 es 90 kozotti tartomanyon kivuli ertek.")

    return tisztitott_df.sort_values("Dátum").reset_index(drop=True)


def teljes_gyakorisag(df: pd.DataFrame) -> pd.DataFrame:
    gyakorisag = Counter(df[SZAM_OSZLOPOK].to_numpy().ravel())
    return pd.DataFrame(
        {
            "Szám": list(SZAMOK),
            "Előfordulás_db": [gyakorisag.get(szam, 0) for szam in SZAMOK],
        }
    )


def utolso_huzasok_osszehasonlitasa(
    df: pd.DataFrame,
    utolso_huzasok_szama: int,
) -> pd.DataFrame:
    if df.empty:
        raise ValueError("Nincs elemezheto, ervenyes sor az adatfajlban.")

    tenyleges_utolso_db = min(utolso_huzasok_szama, len(df))
    utolso_df = df.tail(tenyleges_utolso_db)
    utolso_gyakorisag = Counter(utolso_df[SZAM_OSZLOPOK].to_numpy().ravel())

    osszehasonlitas_df = teljes_gyakorisag(df).rename(columns={"Előfordulás_db": "Teljes_db"})
    osszehasonlitas_df["Utolsó_időszak_db"] = [
        utolso_gyakorisag.get(szam, 0) for szam in osszehasonlitas_df["Szám"]
    ]
    osszehasonlitas_df["Teljes_arány"] = osszehasonlitas_df["Teljes_db"] / len(df)
    osszehasonlitas_df["Utolsó_időszak_arány"] = (
        osszehasonlitas_df["Utolsó_időszak_db"] / tenyleges_utolso_db
    )
    osszehasonlitas_df["Eltérés"] = (
        osszehasonlitas_df["Utolsó_időszak_arány"] - osszehasonlitas_df["Teljes_arány"]
    )

    kerekites_oszlopok = ["Teljes_arány", "Utolsó_időszak_arány", "Eltérés"]
    osszehasonlitas_df[kerekites_oszlopok] = osszehasonlitas_df[kerekites_oszlopok].round(4)
    return osszehasonlitas_df


def forro_hideg_szamok(
    osszehasonlitas_df: pd.DataFrame,
    darab: int = 10,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    forro_df = osszehasonlitas_df.nlargest(darab, "Eltérés").copy()
    forro_df["Típus"] = "Forró"

    hideg_df = osszehasonlitas_df.nsmallest(darab, "Eltérés").copy()
    hideg_df["Típus"] = "Hideg"

    return forro_df, hideg_df, pd.concat([forro_df, hideg_df], ignore_index=True)


def szampar_gyakorisag(df: pd.DataFrame) -> Counter[tuple[int, int]]:
    gyakorisag: Counter[tuple[int, int]] = Counter()

    for szamok in df[SZAM_OSZLOPOK].itertuples(index=False, name=None):
        for par in combinations(sorted(szamok), 2):
            gyakorisag[par] += 1

    return gyakorisag


def top_szamparok(df: pd.DataFrame, darab: int = 15) -> pd.DataFrame:
    parok = szampar_gyakorisag(df)
    szampar_df = pd.DataFrame(
        [[a, b, f"{a}-{b}", db] for (a, b), db in parok.items()],
        columns=["Szám1", "Szám2", "Számpár", "Együtt_előfordulás_db"],
    )

    return szampar_df.sort_values("Együtt_előfordulás_db", ascending=False).head(darab).copy()


def szampar_matrix(df: pd.DataFrame, minimum: int) -> pd.DataFrame:
    matrix = pd.DataFrame(0, index=list(SZAMOK), columns=list(SZAMOK))

    for (a, b), db in szampar_gyakorisag(df).items():
        if db >= minimum:
            matrix.loc[a, b] = db
            matrix.loc[b, a] = db

    return matrix


def mintazat_adatok(df: pd.DataFrame) -> pd.DataFrame:
    seged_df = df.copy()
    seged_df["Számok összege"] = seged_df[SZAM_OSZLOPOK].sum(axis=1)
    seged_df["Páratlan számok"] = seged_df[SZAM_OSZLOPOK].mod(2).sum(axis=1)
    seged_df["Páros számok"] = len(SZAM_OSZLOPOK) - seged_df["Páratlan számok"]
    seged_df["Év"] = seged_df["Dátum"].dt.year
    return seged_df


def eves_trend(df: pd.DataFrame, valasztott_szamok: list[int]) -> pd.DataFrame:
    hosszu_df = df.melt(
        id_vars=["Dátum"],
        value_vars=SZAM_OSZLOPOK,
        value_name="Szám",
    )
    hosszu_df["Év"] = hosszu_df["Dátum"].dt.year

    return (
        hosszu_df[hosszu_df["Szám"].isin(valasztott_szamok)]
        .groupby(["Év", "Szám"])
        .size()
        .reset_index(name="Előfordulás")
    )
