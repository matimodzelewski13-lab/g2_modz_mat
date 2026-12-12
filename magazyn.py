from __future__ import annotations

from datetime import datetime, timedelta
import random
import re
import pandas as pd


PRZYKLADOWE_TOWARY: list[tuple[str, int]] = [
    ("Mąka pszenna typ 500 (1 kg)", 15),
    ("Cukier biały (1 kg)", 15),
    ("Makaron świderki (500 g)", 12),
    ("Ryż jaśminowy (1 kg)", 10),
    ("Olej rzepakowy (1 l)", 10),
    ("Konserwa pomidorowa (400 g)", 12),
    ("Kasza gryczana (400 g)", 10),
    ("Herbata czarna ekspresowa (100 szt.)", 8),
]


def _normalizuj_klucz(nazwa: str) -> str:
    """Ujednolica nazwę do porównań (usuwa zbędne spacje i ignoruje wielkość liter)."""
    return " ".join(nazwa.strip().split()).casefold()


def _waliduj_ilosc(n: int) -> int:
    """Sprawdza, czy ilość jest liczbą całkowitą dodatnią (nie będącą wartością bool)."""
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError("Liczba sztuk musi być liczbą całkowitą większą od 0.")
    return int(n)


def szacuj_jednostke_i_wage_kg(nazwa: str) -> tuple[str, float]:
    """Próbuje odczytać z nazwy wagę (g, kg) lub objętość (ml, l) i przeliczyć na kg/l."""
    tekst = nazwa.lower().replace(",", ".")
    dopasowanie = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b", tekst)
    if not dopasowanie:
        return ("szt.", 0.0)

    wartosc = float(dopasowanie.group(1))
    jednostka = dopasowanie.group(2)

    if jednostka == "kg":
        return ("kg", wartosc)
    if jednostka == "g":
        return ("kg", wartosc / 1000.0)
    if jednostka == "l":
        return ("l", wartosc)
    if jednostka == "ml":
        return ("l", wartosc / 1000.0)
    return ("szt.", 0.0)


def generuj_towary(seed: int = 42) -> pd.DataFrame:
    """Generuje powtarzalny stan początkowy magazynu spożywczego."""
    rng = random.Random(seed)
    wiersze: list[dict[str, object]] = []

    for nazwa, prog in PRZYKLADOWE_TOWARY:
        liczba = rng.randint(5, 60)
        wiersze.append(
            {
                "nazwa": nazwa,
                "liczba": int(liczba),
                "prog_bezpieczenstwa": int(prog),
            }
        )

    df = pd.DataFrame(wiersze, columns=["nazwa", "liczba", "prog_bezpieczenstwa"])
    df["nazwa"] = df["nazwa"].astype(str)
    df["liczba"] = df["liczba"].astype(int)
    df["prog_bezpieczenstwa"] = df["prog_bezpieczenstwa"].astype(int)
    return df


def pusta_historia() -> pd.DataFrame:
    """Tworzy pusty DataFrame dziennika ruchów magazynowych (PZ / WZ)."""
    return pd.DataFrame(
        columns=[
            "czas",
            "dokument",
            "operacja",
            "nazwa",
            "zmiana",
            "stan_przed",
            "stan_po",
        ]
    )


def dopisz_do_historii(
    historia_df: pd.DataFrame,
    dokument: str,
    operacja: str,
    nazwa: str,
    zmiana: int,
    stan_przed: int,
    stan_po: int,
) -> pd.DataFrame:
    """Dopisuje wpis ruchu magazynowego do tabeli historii."""
    nowy_wpis = pd.DataFrame(
        [
            {
                "czas": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "dokument": dokument,
                "operacja": operacja,
                "nazwa": nazwa,
                "zmiana": int(zmiana),
                "stan_przed": int(stan_przed),
                "stan_po": int(stan_po),
            }
        ]
    )
    if historia_df.empty:
        return nowy_wpis.reset_index(drop=True)
    return pd.concat([historia_df, nowy_wpis], ignore_index=True)


def generuj_partie_z_towarow(df: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    """Tworzy początkowe partie z datą ważności na podstawie tabeli towarów."""
    rng = random.Random(seed)
    bazowa_data = datetime.now().date()
    partie: list[dict[str, object]] = []

    for idx, wiersz in df.iterrows():
        nazwa = str(wiersz["nazwa"])
        ilosc = int(wiersz["liczba"])
        if ilosc <= 0:
            continue

        # Dzielimy stan na 1 lub 2 partie, aby zademonstrować FIFO / FEFO
        if ilosc >= 10 and idx % 2 == 0:
            polowa = ilosc // 2
            reszta = ilosc - polowa
            partie.append(
                {
                    "partia_id": f"P-{idx + 1:02d}-A",
                    "nazwa": nazwa,
                    "ilosc": polowa,
                    "waznosc": (bazowa_data + timedelta(days=rng.randint(15, 60))).isoformat(),
                }
            )
            partie.append(
                {
                    "partia_id": f"P-{idx + 1:02d}-B",
                    "nazwa": nazwa,
                    "ilosc": reszta,
                    "waznosc": (bazowa_data + timedelta(days=rng.randint(61, 180))).isoformat(),
                }
            )
        else:
            partie.append(
                {
                    "partia_id": f"P-{idx + 1:02d}-A",
                    "nazwa": nazwa,
                    "ilosc": ilosc,
                    "waznosc": (bazowa_data + timedelta(days=rng.randint(20, 150))).isoformat(),
                }
            )

    if not partie:
        return pd.DataFrame(columns=["partia_id", "nazwa", "ilosc", "waznosc"])

    return pd.DataFrame(partie, columns=["partia_id", "nazwa", "ilosc", "waznosc"])


def przyjecie(
    df: pd.DataFrame,
    nazwa: str,
    n: int,
    prog_bezpieczenstwa: int = 10,
) -> pd.DataFrame:
    """Rejestruje przyjęcie (dostawę) n sztuk towaru i zwraca nowy DataFrame."""
    nazwa_czyszczona = " ".join(nazwa.strip().split())
    if not nazwa_czyszczona:
        raise ValueError("Nazwa towaru nie może być pusta.")
    ilosc = _waliduj_ilosc(n)

    nowy_df = df.copy()
    if "prog_bezpieczenstwa" not in nowy_df.columns:
        nowy_df["prog_bezpieczenstwa"] = 10

    klucz_szukany = _normalizuj_klucz(nazwa_czyszczona)
    maska = nowy_df["nazwa"].astype(str).map(_normalizuj_klucz) == klucz_szukany

    if maska.any():
        indeksy = nowy_df.index[maska].tolist()
        pierwszy_idx = indeksy[0]
        aktualna_liczba = int(nowy_df.loc[pierwszy_idx, "liczba"])
        nowy_df.loc[pierwszy_idx, "liczba"] = aktualna_liczba + ilosc
    else:
        nowy_wiersz = pd.DataFrame(
            [
                {
                    "nazwa": nazwa_czyszczona,
                    "liczba": ilosc,
                    "prog_bezpieczenstwa": int(prog_bezpieczenstwa),
                }
            ]
        )
        nowy_wiersz["nazwa"] = nowy_wiersz["nazwa"].astype(str)
        nowy_wiersz["liczba"] = nowy_wiersz["liczba"].astype(int)
        nowy_wiersz["prog_bezpieczenstwa"] = nowy_wiersz["prog_bezpieczenstwa"].astype(int)
        nowy_df = pd.concat([nowy_df, nowy_wiersz], ignore_index=True)

    return nowy_df


def wydanie(df: pd.DataFrame, nazwa: str, n: int) -> pd.DataFrame:
    """Rejestruje wydanie n sztuk towaru i zwraca nowy DataFrame."""
    nazwa_czyszczona = " ".join(nazwa.strip().split())
    if not nazwa_czyszczona:
        raise ValueError("Nazwa towaru nie może być pusta.")
    ilosc = _waliduj_ilosc(n)

    nowy_df = df.copy()
    klucz_szukany = _normalizuj_klucz(nazwa_czyszczona)
    maska = nowy_df["nazwa"].astype(str).map(_normalizuj_klucz) == klucz_szukany

    if not maska.any():
        raise ValueError(f"Towar '{nazwa_czyszczona}' nie istnieje w magazynie.")

    indeksy = nowy_df.index[maska].tolist()
    pierwszy_idx = indeksy[0]
    aktualna_liczba = int(nowy_df.loc[pierwszy_idx, "liczba"])

    if ilosc > aktualna_liczba:
        raise ValueError(
            f"Za mało towaru '{nazwa_czyszczona}' na stanie "
            f"(dostępne: {aktualna_liczba}, próba wydania: {ilosc})."
        )

    nowy_stan = aktualna_liczba - ilosc
    nowy_df.loc[pierwszy_idx, "liczba"] = nowy_stan
    return nowy_df


def przyjmij_partie(
    partie_df: pd.DataFrame,
    nazwa: str,
    n: int,
    partia_id: str,
    waznosc_str: str,
) -> pd.DataFrame:
    """Dopisuje nową partię do tabeli partii."""
    nazwa_czyszczona = " ".join(nazwa.strip().split())
    ilosc = _waliduj_ilosc(n)
    id_czyste = partia_id.strip() or f"PZ-{datetime.now().strftime('%H%M%S')}"

    nowy_wiersz = pd.DataFrame(
        [
            {
                "partia_id": id_czyste,
                "nazwa": nazwa_czyszczona,
                "ilosc": ilosc,
                "waznosc": waznosc_str,
            }
        ]
    )
    if partie_df.empty:
        return nowy_wiersz.reset_index(drop=True)
    return pd.concat([partie_df.copy(), nowy_wiersz], ignore_index=True)


def wydaj_z_partii(
    partie_df: pd.DataFrame,
    nazwa: str,
    n: int,
    metoda: str = "FEFO",
) -> pd.DataFrame:
    """Zmniejsza stany partii dla towaru zgodnie z metodą FEFO (termin) lub FIFO (kolejność)."""
    ilosc_do_wydania = _waliduj_ilosc(n)
    if partie_df.empty:
        return partie_df.copy()

    klucz_szukany = _normalizuj_klucz(nazwa)
    kopia = partie_df.copy()
    pasujace_idx = [
        idx
        for idx, val in enumerate(kopia["nazwa"].astype(str))
        if _normalizuj_klucz(val) == klucz_szukany and int(kopia.loc[idx, "ilosc"]) > 0
    ]

    if not pasujace_idx:
        return kopia

    if metoda.upper() == "FEFO":
        pasujace_idx.sort(key=lambda idx: str(kopia.loc[idx, "waznosc"]))

    pozostalo = ilosc_do_wydania
    for idx in pasujace_idx:
        if pozostalo == 0:
            break
        stan_partii = int(kopia.loc[idx, "ilosc"])
        pobrane = min(stan_partii, pozostalo)
        kopia.loc[idx, "ilosc"] = stan_partii - pobrane
        pozostalo -= pobrane

    kopia = kopia[kopia["ilosc"] > 0].reset_index(drop=True)
    return kopia


def ocena_zapasow(df: pd.DataFrame) -> pd.DataFrame:
    """Zwraca tabelę wzbogaconą o status zapasu, ROP i szacowaną masę/objętość."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                "nazwa",
                "liczba",
                "prog_bezpieczenstwa",
                "punkt_zamowienia_rop",
                "status",
                "jednostka_masy",
                "szac_masa_lub_obj",
            ]
        )

    wynik = df.copy()
    if "prog_bezpieczenstwa" not in wynik.columns:
        wynik["prog_bezpieczenstwa"] = 10

    statusy: list[str] = []
    rop_wartosci: list[int] = []
    jednostki: list[str] = []
    szac_wartosci: list[float] = []

    for _, wiersz in wynik.iterrows():
        liczba = int(wiersz["liczba"])
        prog = int(wiersz["prog_bezpieczenstwa"])
        rop = int(round(prog * 1.5))
        rop_wartosci.append(rop)

        if liczba == 0:
            statusy.append("BRAK (0)")
        elif liczba <= prog:
            statusy.append("NISKI STAN")
        else:
            statusy.append("OK")

        jedn, jednostkowa = szacuj_jednostke_i_wage_kg(str(wiersz["nazwa"]))
        jednostki.append(jedn)
        szac_wartosci.append(round(liczba * jednostkowa, 3))

    wynik["punkt_zamowienia_rop"] = rop_wartosci
    wynik["status"] = statusy
    wynik["jednostka_masy"] = jednostki
    wynik["szac_masa_lub_obj"] = szac_wartosci
    return wynik


def symuluj_popyt(
    df: pd.DataFrame,
    seed: int = 42,
    dni: int = 7,
    min_popyt: int = 1,
    max_popyt: int = 6,
) -> pd.DataFrame:
    """Symuluje dzienny popyt na każdy towar i wskazuje prognozowany stan oraz dni pokrycia."""
    if dni <= 0:
        raise ValueError("Liczba dni symulacji musi być większa od 0.")
    if min_popyt <= 0 or max_popyt < min_popyt:
        raise ValueError("Niepoprawny zakres dziennego popytu (sprawdź min i max).")

    rng = random.Random(seed)
    wiersze: list[dict[str, object]] = []

    for _, wiersz in df.iterrows():
        nazwa = str(wiersz["nazwa"])
        stan_start = int(wiersz["liczba"])
        prog = int(wiersz["prog_bezpieczenstwa"]) if "prog_bezpieczenstwa" in df.columns else 10

        stan_biezacy = stan_start
        laczny_popyt = 0
        dzien_wyczerpania: int | None = None

        for dzien in range(1, dni + 1):
            popyt_dzien = rng.randint(min_popyt, max_popyt)
            laczny_popyt += popyt_dzien
            if stan_biezacy >= popyt_dzien:
                stan_biezacy -= popyt_dzien
            else:
                stan_biezacy = 0
                if dzien_wyczerpania is None:
                    dzien_wyczerpania = dzien

        sredni_dzienny = laczny_popyt / dni
        dni_pokrycia = round(stan_start / sredni_dzienny, 1) if sredni_dzienny > 0 else 999.0

        wiersze.append(
            {
                "nazwa": nazwa,
                "stan_obecny": stan_start,
                "prog_bezpieczenstwa": prog,
                "prog_popyt_suma": laczny_popyt,
                "stan_po_symulacji": stan_biezacy,
                "szac_dni_pokrycia": dni_pokrycia,
                "dzien_wyczerpania": dzien_wyczerpania if dzien_wyczerpania is not None else "Brak",
            }
        )

    return pd.DataFrame(wiersze)


def laczny_stan(df: pd.DataFrame) -> int:
    """Zwraca łączną liczbę sztuk wszystkich towarów na stanie."""
    if df.empty:
        return 0
    return int(df["liczba"].sum())


def zapisz_stan_json(
    sciezka: str,
    df: pd.DataFrame,
    historia_df: pd.DataFrame,
    partie_df: pd.DataFrame,
) -> None:
    """Zapisuje stan magazynu, historię oraz partie do pliku JSON."""
    payload = {
        "towary": df.to_dict(orient="records"),
        "historia": historia_df.to_dict(orient="records"),
        "partie": partie_df.to_dict(orient="records"),
    }
    with open(sciezka, "w", encoding="utf-8") as plik:
        import json

        json.dump(payload, plik, ensure_ascii=False, indent=2)


def wczytaj_stan_json(sciezka: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame] | None:
    """Wczytuje stan magazynu z pliku JSON, jeśli plik istnieje."""
    import json
    from pathlib import Path

    plik_path = Path(sciezka)
    if not plik_path.exists():
        return None

    with open(plik_path, "r", encoding="utf-8") as plik:
        dane = json.load(plik)

    df = pd.DataFrame(dane.get("towary", []))
    if not df.empty:
        df["nazwa"] = df["nazwa"].astype(str)
        df["liczba"] = df["liczba"].astype(int)
        if "prog_bezpieczenstwa" not in df.columns:
            df["prog_bezpieczenstwa"] = 10
        df["prog_bezpieczenstwa"] = df["prog_bezpieczenstwa"].astype(int)
    else:
        df = generuj_towary()

    historia_raw = dane.get("historia", [])
    historia_df = pd.DataFrame(historia_raw) if historia_raw else pusta_historia()

    partie_raw = dane.get("partie", [])
    partie_df = (
        pd.DataFrame(partie_raw)
        if partie_raw
        else pd.DataFrame(columns=["partia_id", "nazwa", "ilosc", "waznosc"])
    )

    return df, historia_df, partie_df
