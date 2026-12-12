from __future__ import annotations

import random
import pandas as pd


PRZYKLADOWE_TOWARY: list[str] = [
    "Mąka pszenna typ 500 (1 kg)",
    "Cukier biały (1 kg)",
    "Makaron świderki (500 g)",
    "Ryż jaśminowy (1 kg)",
    "Olej rzepakowy (1 l)",
    "Konserwa pomidorowa (400 g)",
    "Kasza gryczana (400 g)",
    "Herbata czarna ekspresowa (100 szt.)",
]


def generuj_towary(seed: int = 42) -> pd.DataFrame:
    """Generuje powtarzalny stan początkowy magazynu spożywczego."""
    rng = random.Random(seed)
    wiersze: list[dict[str, object]] = []

    for nazwa in PRZYKLADOWE_TOWARY:
        # Losujemy początkową liczbę sztuk z zakresu 5..60
        liczba = rng.randint(5, 60)
        wiersze.append({"nazwa": nazwa, "liczba": int(liczba)})

    df = pd.DataFrame(wiersze, columns=["nazwa", "liczba"])
    df["nazwa"] = df["nazwa"].astype(str)
    df["liczba"] = df["liczba"].astype(int)
    return df


def przyjecie(df: pd.DataFrame, nazwa: str, n: int) -> pd.DataFrame:
    """Rejestruje przyjęcie (dostawę) n sztuk towaru i zwraca nowy DataFrame."""
    nazwa_czyszczona = nazwa.strip()
    if not nazwa_czyszczona:
        raise ValueError("Nazwa towaru nie może być pusta.")
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError("Liczba przyjmowanych sztuk musi być liczbą całkowitą większą od 0.")

    nowy_df = df.copy()
    maska = nowy_df["nazwa"] == nazwa_czyszczona

    if maska.any():
        # Aktualizacja stanu istniejącego towaru przez .loc (bez przypisań łańcuchowych)
        aktualna_liczba = int(nowy_df.loc[maska, "liczba"].iloc[0])
        nowy_df.loc[maska, "liczba"] = aktualna_liczba + int(n)
    else:
        # Dopisanie nowego towaru na końcu tabeli przez pd.concat
        nowy_wiersz = pd.DataFrame([{"nazwa": nazwa_czyszczona, "liczba": int(n)}])
        nowy_wiersz["nazwa"] = nowy_wiersz["nazwa"].astype(str)
        nowy_wiersz["liczba"] = nowy_wiersz["liczba"].astype(int)
        nowy_df = pd.concat([nowy_df, nowy_wiersz], ignore_index=True)

    return nowy_df


def wydanie(df: pd.DataFrame, nazwa: str, n: int) -> pd.DataFrame:
    """Rejestruje wydanie n sztuk towaru i zwraca nowy DataFrame."""
    nazwa_czyszczona = nazwa.strip()
    if not nazwa_czyszczona:
        raise ValueError("Nazwa towaru nie może być pusta.")
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError("Liczba wydawanych sztuk musi być liczbą całkowitą większą od 0.")

    nowy_df = df.copy()
    maska = nowy_df["nazwa"] == nazwa_czyszczona

    if not maska.any():
        raise ValueError(f"Towar '{nazwa_czyszczona}' nie istnieje w magazynie.")

    aktualna_liczba = int(nowy_df.loc[maska, "liczba"].iloc[0])
    if int(n) > aktualna_liczba:
        raise ValueError(
            f"Za mało towaru '{nazwa_czyszczona}' na stanie "
            f"(dostępne: {aktualna_liczba}, próba wydania: {int(n)})."
        )

    nowy_stan = aktualna_liczba - int(n)
    nowy_df.loc[maska, "liczba"] = nowy_stan
    # Przy stanie 0 towar zostaje w tabeli
    return nowy_df


def laczny_stan(df: pd.DataFrame) -> int:
    """Zwraca łączną liczbę sztuk wszystkich towarów na stanie."""
    if df.empty:
        return 0
    return int(df["liczba"].sum())
