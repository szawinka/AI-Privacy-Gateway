from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(".matplotlib-cache").resolve()))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(".cache").resolve()))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from lotto_core import (
    betolt_adatok,
    forro_hideg_szamok,
    teljes_gyakorisag,
    top_szamparok,
    utolso_huzasok_osszehasonlitasa,
)


def diagramok_keszitese(
    eredmeny_mappa: Path,
    gyakorisag_df,
    forro_df,
    top_szampar_df,
) -> None:
    plt.figure(figsize=(14, 6))
    plt.bar(gyakorisag_df["Szám"], gyakorisag_df["Előfordulás_db"])
    plt.title("Ötöslottó számok teljes gyakorisága")
    plt.xlabel("Szám")
    plt.ylabel("Előfordulások száma")
    plt.xticks(range(1, 91, 2))
    plt.tight_layout()
    plt.savefig(eredmeny_mappa / "01_teljes_gyakorisag.png")
    plt.close()

    plt.figure(figsize=(10, 6))
    plt.bar(forro_df["Szám"].astype(str), forro_df["Eltérés"])
    plt.title("Legforróbb számok az utolsó időszak alapján")
    plt.xlabel("Szám")
    plt.ylabel("Eltérés a történeti átlagtól")
    plt.tight_layout()
    plt.savefig(eredmeny_mappa / "02_legforrobb_szamok.png")
    plt.close()

    plt.figure(figsize=(12, 6))
    plt.bar(top_szampar_df["Számpár"], top_szampar_df["Együtt_előfordulás_db"])
    plt.title("Leggyakrabban együtt előforduló számpárok")
    plt.xlabel("Számpár")
    plt.ylabel("Együtt-előfordulások száma")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(eredmeny_mappa / "03_leggyakoribb_szamparok.png")
    plt.close()


def elemzes_futtatasa(fajlnev: Path, eredmeny_mappa: Path, utolso_huzasok_szama: int) -> None:
    eredmeny_mappa.mkdir(parents=True, exist_ok=True)

    df = betolt_adatok(fajlnev)
    if df.empty:
        raise ValueError("Nincs elemezheto, ervenyes sor az adatfajlban.")

    gyakorisag_df = teljes_gyakorisag(df)
    gyakorisag_df.to_csv(
        eredmeny_mappa / "01_teljes_gyakorisag.csv",
        index=False,
        encoding="utf-8-sig",
    )

    osszehasonlitas_df = utolso_huzasok_osszehasonlitasa(df, utolso_huzasok_szama)
    osszehasonlitas_df.to_csv(
        eredmeny_mappa / "02_utolso_200_osszehasonlitas.csv",
        index=False,
        encoding="utf-8-sig",
    )

    forro_df, _, forro_hideg_df = forro_hideg_szamok(osszehasonlitas_df)
    forro_hideg_df.to_csv(
        eredmeny_mappa / "03_forro_hideg_szamok.csv",
        index=False,
        encoding="utf-8-sig",
    )

    top_szampar_df = top_szamparok(df)
    top_szampar_df.to_csv(
        eredmeny_mappa / "04_top_szamparok.csv",
        index=False,
        encoding="utf-8-sig",
    )

    diagramok_keszitese(eredmeny_mappa, gyakorisag_df, forro_df, top_szampar_df)
    osszefoglalo_kiirasa(df, forro_df, top_szampar_df, eredmeny_mappa, utolso_huzasok_szama)


def osszefoglalo_kiirasa(
    df,
    forro_df,
    top_szampar_df,
    eredmeny_mappa: Path,
    utolso_huzasok_szama: int,
) -> None:
    tenyleges_utolso_db = min(utolso_huzasok_szama, len(df))
    print("Az elemzes elkeszult.")
    print(f"Osszes ervenyes sorsolas szama: {len(df)}")
    print(f"Elemzett utolso huzasok szama: {tenyleges_utolso_db}")
    print()
    print("Top 5 forro szam:")
    print(forro_df[["Szám", "Eltérés"]].head())
    print()
    print("Top 5 leggyakoribb szampar:")
    print(top_szampar_df[["Számpár", "Együtt_előfordulás_db"]].head())
    print()
    print(f"Az eredmenyek ide kerultek: {eredmeny_mappa}")


def argumentumok() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Otoslotto nyeroszamok gyakorisagi es szampar-elemzese."
    )
    parser.add_argument(
        "--input",
        default="szamok.xlsx",
        type=Path,
        help="A bemeneti Excel fajl neve vagy eleresi utja.",
    )
    parser.add_argument(
        "--output",
        default="eredmenyek",
        type=Path,
        help="Az eredmenyfajlok celmappaja.",
    )
    parser.add_argument(
        "--utolso",
        default=200,
        type=int,
        help="Hany legutobbi huzast hasonlitson a teljes mintahoz.",
    )
    return parser.parse_args()


def main() -> None:
    args = argumentumok()
    elemzes_futtatasa(args.input, args.output, args.utolso)


if __name__ == "__main__":
    main()
