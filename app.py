import streamlit as st

from magazyn import generuj_towary, laczny_stan, przyjecie, wydanie


st.set_page_config(
    page_title="Magazyn towarów spożywczych — Etap 1",
    page_icon="📦",
    layout="centered",
)

st.title("Magazyn towarów spożywczych")
st.caption("Etap 1/3: dane wyłącznie w pamięci aplikacji (bez zapisu na dysk i bazy danych).")

# Generujemy dane tylko raz na sesję użytkownika
if "towary" not in st.session_state:
    st.session_state["towary"] = generuj_towary(seed=42)

istniejace_nazwy = st.session_state["towary"]["nazwa"].tolist()

with st.form(key="formularz_magazyn", clear_on_submit=False):
    st.subheader("Przyjęcie / Wydanie towaru")

    wybrany_towar = st.selectbox(
        "Towar",
        options=istniejace_nazwy,
        index=0 if istniejace_nazwy else None,
    )
    nowy_towar = st.text_input(
        "Lub wpisz nazwę nowego towaru (przy przyjęciu)",
        value="",
        placeholder="np. Miód wielokwiatowy (400 g)",
    )
    ilosc = st.number_input(
        "Ilość",
        min_value=1,
        value=1,
        step=1,
    )
    operacja = st.radio(
        "Operacja",
        options=["Przyjęcie", "Wydanie"],
        horizontal=True,
    )
    zatwierdz = st.form_submit_button("Wykonaj")

if zatwierdz:
    nazwa_docelowa = nowy_towar.strip() if nowy_towar.strip() else (wybrany_towar or "")
    try:
        if operacja == "Przyjęcie":
            st.session_state["towary"] = przyjecie(
                st.session_state["towary"],
                nazwa_docelowa,
                int(ilosc),
            )
            st.success(f"Zarejestrowano przyjęcie: {nazwa_docelowa} (+{int(ilosc)} szt.).")
        else:
            st.session_state["towary"] = wydanie(
                st.session_state["towary"],
                nazwa_docelowa,
                int(ilosc),
            )
            st.success(f"Zarejestrowano wydanie: {nazwa_docelowa} (-{int(ilosc)} szt.).")
    except ValueError as err:
        st.error(str(err))

st.divider()

col1, col2 = st.columns(2)
col1.metric("Liczba pozycji", len(st.session_state["towary"]))
col2.metric("Łączna liczba sztuk", laczny_stan(st.session_state["towary"]))

st.subheader("Stan magazynu")
st.dataframe(
    st.session_state["towary"],
    use_container_width=True,
    hide_index=True,
)
