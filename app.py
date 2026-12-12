from datetime import date, timedelta
import streamlit as st

from magazyn import (
    dopisz_do_historii,
    generuj_partie_z_towarow,
    generuj_towary,
    laczny_stan,
    ocena_zapasow,
    przyjecie,
    przyjmij_partie,
    pusta_historia,
    symuluj_popyt,
    wczytaj_stan_json,
    wydaj_z_partii,
    wydanie,
    zapisz_stan_json,
)

PLIK_STANU = "stan_magazynu_lokalny.json"


def _inicjalizuj_sesje() -> None:
    """Inicjalizuje dane w st.session_state tylko raz na sesję użytkownika."""
    if "towary" not in st.session_state:
        st.session_state["towary"] = generuj_towary(seed=42)
    if "historia" not in st.session_state:
        st.session_state["historia"] = pusta_historia()
    if "partie" not in st.session_state:
        st.session_state["partie"] = generuj_partie_z_towarow(st.session_state["towary"], seed=42)
    if "licznik_dok" not in st.session_state:
        st.session_state["licznik_dok"] = 1


def _resetuj_sesje(seed: int = 42) -> None:
    """Przywraca dane początkowe w bieżącej sesji."""
    st.session_state["towary"] = generuj_towary(seed=seed)
    st.session_state["historia"] = pusta_historia()
    st.session_state["partie"] = generuj_partie_z_towarow(st.session_state["towary"], seed=seed)
    st.session_state["licznik_dok"] = 1


st.set_page_config(
    page_title="Magazyn spożywczy — Wersja rozszerzona",
    page_icon="📦",
    layout="wide",
)

_inicjalizuj_sesje()

st.title("Magazyn towarów spożywczych")
st.caption(
    "Obsługa dostaw (PZ) i wydań (WZ), kontrola partii (FIFO/FEFO), "
    "wskaźniki zapasów oraz symulacja popytu."
)

# Panel boczny: narzędzia sesji, filtry i opcjonalny zapis JSON
with st.sidebar:
    st.header("Sterowanie i filtry")
    seed_start = st.number_input("Ziarno (seed) danych startowych", min_value=1, value=42, step=1)
    if st.button("Resetuj stan sesji", use_container_width=True):
        _resetuj_sesje(seed=int(seed_start))
        st.rerun()

    st.divider()
    filtr_tekst = st.text_input("Szukaj towaru po nazwie", value="", placeholder="np. mąka, olej")
    filtr_status = st.multiselect(
        "Filtruj po statusie zapasu",
        options=["OK", "NISKI STAN", "BRAK (0)"],
        default=["OK", "NISKI STAN", "BRAK (0)"],
    )

    st.divider()
    st.subheader("Zapis / odczyt JSON (opcjonalnie)")
    st.caption(
        "Na Streamlit Community Cloud pliki zapisane w kontenerze mogą zostać usunięte "
        "podczas uśpienia lub restartu aplikacji."
    )
    if st.button("Zapisz do JSON", use_container_width=True):
        zapisz_stan_json(
            PLIK_STANU,
            st.session_state["towary"],
            st.session_state["historia"],
            st.session_state["partie"],
        )
        st.success(f"Zapisano do pliku {PLIK_STANU}.")

    if st.button("Wczytaj z JSON", use_container_width=True):
        wczytane = wczytaj_stan_json(PLIK_STANU)
        if wczytane is None:
            st.warning(f"Brak pliku {PLIK_STANU}.")
        else:
            st.session_state["towary"], st.session_state["historia"], st.session_state["partie"] = wczytane
            st.success(f"Wczytano dane z pliku {PLIK_STANU}.")
            st.rerun()

# Zakładki główne aplikacji
zakladka_operacje, zakladka_partie, zakladka_symulacja, zakladka_historia = st.tabs(
    [
        "Operacje i stan magazynu",
        "Partie i ważność (FIFO / FEFO)",
        "Symulacja popytu i ROP",
        "Dziennik operacji (PZ / WZ)",
    ]
)

with zakladka_operacje:
    df_ocena = ocena_zapasow(st.session_state["towary"])
    liczba_niskich = int((df_ocena["status"] == "NISKI STAN").sum())
    liczba_zerowych = int((df_ocena["status"] == "BRAK (0)").sum())
    laczna_masa = float(df_ocena["szac_masa_lub_obj"].sum())

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Pozycje asortymentowe", len(df_ocena))
    m2.metric("Łączna liczba sztuk", laczny_stan(st.session_state["towary"]))
    m3.metric("Niski stan / Brak", f"{liczba_niskich} / {liczba_zerowych}")
    m4.metric("Szac. masa / obj. (kg/l)", f"{laczna_masa:.2f}")

    istniejace_nazwy = st.session_state["towary"]["nazwa"].tolist()

    with st.form(key="formularz_operacji", clear_on_submit=False):
        st.subheader("Rejestracja dostawy lub wydania")
        c1, c2 = st.columns(2)
        with c1:
            wybrany_towar = st.selectbox(
                "Towar (istniejący)",
                options=istniejace_nazwy,
                index=0 if istniejace_nazwy else None,
            )
            nowy_towar = st.text_input(
                "Lub wpisz nazwę towaru (nowy przy przyjęciu / dowolny przy wydaniu)",
                value="",
                placeholder="np. Miód lipowy (400 g)",
            )
        with c2:
            ilosc = st.number_input("Ilość", min_value=1, value=1, step=1)
            operacja = st.radio("Operacja", options=["Przyjęcie", "Wydanie"], horizontal=True)
            prog_bezp = st.number_input(
                "Próg bezpieczeństwa (dla nowego towaru)",
                min_value=0,
                value=10,
                step=1,
            )
            metoda_fefo = st.selectbox(
                "Metoda zdejmowania z partii (przy wydaniu)",
                options=["FEFO", "FIFO"],
            )

        zatwierdz = st.form_submit_button("Zatwierdź operację")

    if zatwierdz:
        nazwa_docelowa = nowy_towar.strip() if nowy_towar.strip() else (wybrany_towar or "")
        try:
            df_przed = st.session_state["towary"]
            klucz = " ".join(nazwa_docelowa.strip().split()).casefold()
            istniejace_klucze = df_przed["nazwa"].astype(str).map(
                lambda x: " ".join(x.strip().split()).casefold()
            )
            if klucz in istniejace_klucze.values:
                idx_p = int(istniejace_klucze[istniejace_klucze == klucz].index[0])
                stan_przed = int(df_przed.loc[idx_p, "liczba"])
            else:
                stan_przed = 0

            if operacja == "Przyjęcie":
                df_po = przyjecie(
                    df_przed,
                    nazwa_docelowa,
                    int(ilosc),
                    prog_bezpieczenstwa=int(prog_bezp),
                )
                nr_dok = f"PZ-{st.session_state['licznik_dok']:04d}"
                st.session_state["licznik_dok"] += 1
                st.session_state["towary"] = df_po
                st.session_state["partie"] = przyjmij_partie(
                    st.session_state["partie"],
                    nazwa_docelowa,
                    int(ilosc),
                    partia_id=f"PART-{nr_dok}",
                    waznosc_str=(date.today() + timedelta(days=90)).isoformat(),
                )
                st.session_state["historia"] = dopisz_do_historii(
                    st.session_state["historia"],
                    dokument=nr_dok,
                    operacja="PRZYJĘCIE",
                    nazwa=nazwa_docelowa,
                    zmiana=int(ilosc),
                    stan_przed=stan_przed,
                    stan_po=stan_przed + int(ilosc),
                )
                st.success(f"Zarejestrowano {nr_dok}: +{int(ilosc)} szt. ({nazwa_docelowa}).")
            else:
                df_po = wydanie(df_przed, nazwa_docelowa, int(ilosc))
                nr_dok = f"WZ-{st.session_state['licznik_dok']:04d}"
                st.session_state["licznik_dok"] += 1
                st.session_state["towary"] = df_po
                st.session_state["partie"] = wydaj_z_partii(
                    st.session_state["partie"],
                    nazwa_docelowa,
                    int(ilosc),
                    metoda=metoda_fefo,
                )
                st.session_state["historia"] = dopisz_do_historii(
                    st.session_state["historia"],
                    dokument=nr_dok,
                    operacja="WYDANIE",
                    nazwa=nazwa_docelowa,
                    zmiana=-int(ilosc),
                    stan_przed=stan_przed,
                    stan_po=stan_przed - int(ilosc),
                )
                st.success(
                    f"Zarejestrowano {nr_dok}: -{int(ilosc)} szt. ({nazwa_docelowa}, metoda {metoda_fefo})."
                )
        except ValueError as err:
            st.error(str(err))

    st.subheader("Aktualny stan magazynu")
    df_widok = ocena_zapasow(st.session_state["towary"])
    if filtr_tekst.strip():
        df_widok = df_widok[
            df_widok["nazwa"].str.contains(filtr_tekst.strip(), case=False, na=False)
        ]
    if filtr_status:
        df_widok = df_widok[df_widok["status"].isin(filtr_status)]

    st.dataframe(df_widok, use_container_width=True, hide_index=True)

with zakladka_partie:
    st.subheader("Ewidencja partii i terminów ważności")
    st.caption(
        "FEFO (First Expired, First Out) wydaje najpierw partie z najkrótszym terminem ważności; "
        "FIFO (First In, First Out) wydaje najpierw najstarsze partie."
    )

    istniejace = st.session_state["towary"]["nazwa"].tolist()
    with st.form("formularz_partii"):
        p1, p2, p3, p4 = st.columns(4)
        with p1:
            towar_partii = st.selectbox("Towar", options=istniejace if istniejace else [""])
        with p2:
            kod_partii = st.text_input("Numer partii", value="PART-NOWA")
        with p3:
            ilosc_partii = st.number_input("Ilość (szt.)", min_value=1, value=5, step=1)
        with p4:
            data_waznosci = st.date_input("Data ważności", value=date.today() + timedelta(days=45))
        dodaj_partie = st.form_submit_button("Dodaj partię i przyjmij na stan")

    if dodaj_partie and towar_partii:
        try:
            st.session_state["towary"] = przyjecie(
                st.session_state["towary"], towar_partii, int(ilosc_partii)
            )
            st.session_state["partie"] = przyjmij_partie(
                st.session_state["partie"],
                towar_partii,
                int(ilosc_partii),
                partia_id=kod_partii,
                waznosc_str=data_waznosci.isoformat(),
            )
            nr_dok = f"PZ-{st.session_state['licznik_dok']:04d}"
            st.session_state["licznik_dok"] += 1
            st.success(f"Dodano partię {kod_partii} ({int(ilosc_partii)} szt.) dla {towar_partii}.")
        except ValueError as err:
            st.error(str(err))

    partie_sorted = st.session_state["partie"].sort_values(by="waznosc", ascending=True)
    st.dataframe(partie_sorted, use_container_width=True, hide_index=True)

with zakladka_symulacja:
    st.subheader("Symulacja popytu i punkt zamówienia (ROP)")
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        seed_sym = st.number_input("Ziarno (seed) symulacji", min_value=1, value=101, step=1)
    with s2:
        dni_sym = st.number_input("Horyzont symulacji (dni)", min_value=1, max_value=60, value=7, step=1)
    with s3:
        min_p = st.number_input("Min. popyt dzienny (szt.)", min_value=1, max_value=50, value=1, step=1)
    with s4:
        max_p = st.number_input("Max. popyt dzienny (szt.)", min_value=1, max_value=100, value=6, step=1)

    try:
        df_sym = symuluj_popyt(
            st.session_state["towary"],
            seed=int(seed_sym),
            dni=int(dni_sym),
            min_popyt=int(min_p),
            max_popyt=int(max_p),
        )
        st.dataframe(df_sym, use_container_width=True, hide_index=True)
    except ValueError as err:
        st.error(str(err))

with zakladka_historia:
    st.subheader("Dziennik ruchów magazynowych (PZ / WZ)")
    if st.session_state["historia"].empty:
        st.info("Brak zarejestrowanych operacji w bieżącej sesji.")
    else:
        st.dataframe(st.session_state["historia"], use_container_width=True, hide_index=True)
