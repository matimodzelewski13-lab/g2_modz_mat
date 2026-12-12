import pandas as pd
import pytest

from magazyn import (
    generuj_towary,
    laczny_stan,
    ocena_zapasow,
    przyjecie,
    symuluj_popyt,
    wydanie,
)


def test_powtarzalnosc_generuj_towary():
    df1 = generuj_towary(seed=42)
    df2 = generuj_towary(seed=42)
    pd.testing.assert_frame_equal(df1, df2)
    assert {"nazwa", "liczba"}.issubset(df1.columns)
    assert (df1["liczba"] >= 0).all()


def test_przyjecie_nie_modyfikuje_oryginalu_i_laczy_duplikaty_po_wielkosci_liter():
    df_start = generuj_towary(seed=42)
    kopia_start = df_start.copy()

    df_po = przyjecie(df_start, "  cukier biały (1 kg)  ", 10)
    pd.testing.assert_frame_equal(df_start, kopia_start)

    stan_przed = int(df_start.loc[df_start["nazwa"] == "Cukier biały (1 kg)", "liczba"].iloc[0])
    stan_po = int(df_po.loc[df_po["nazwa"] == "Cukier biały (1 kg)", "liczba"].iloc[0])
    assert stan_po == stan_przed + 10
    assert len(df_po) == len(df_start)


def test_przyjecie_nowego_towaru_dopisuje_na_koniec():
    df_start = generuj_towary(seed=42)
    df_po = przyjecie(df_start, "Miód lipowy (400 g)", 7)
    assert len(df_po) == len(df_start) + 1
    assert df_po.iloc[-1]["nazwa"] == "Miód lipowy (400 g)"
    assert int(df_po.iloc[-1]["liczba"]) == 7


def test_wydanie_do_zera_zostawia_wiersz_i_pilnuje_bledow():
    df = pd.DataFrame(
        [{"nazwa": "Sól kamienna (1 kg)", "liczba": 2, "prog_bezpieczenstwa": 5}]
    )
    df_po = wydanie(df, "Sól kamienna (1 kg)", 2)
    assert len(df_po) == 1
    assert int(df_po.loc[0, "liczba"]) == 0
    assert laczny_stan(df_po) == 0

    with pytest.raises(ValueError):
        wydanie(df_po, "Sól kamienna (1 kg)", 1)

    with pytest.raises(ValueError):
        wydanie(df_po, "Nieistniejący produkt", 1)


def test_wskazniki_i_symulacja():
    df = generuj_towary(seed=42)
    ocena = ocena_zapasow(df)
    assert {"punkt_zamowienia_rop", "status", "szac_masa_lub_obj"}.issubset(ocena.columns)

    sym = symuluj_popyt(df, seed=7, dni=5, min_popyt=1, max_popyt=4)
    assert len(sym) == len(df)
    assert (sym["stan_po_symulacji"] >= 0).all()
