"""Pruebas de la unión de duelos con la contratación (analisis/panel.py), con datos sintéticos."""
import sys, pathlib
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "analisis"))
import panel


def _secop():
    # Municipio 1: 40 contratos en 2016-2019 (30 directos de prestación, 10 por licitación) y 40 en 2012-2015.
    # Municipio 2: solo 10 contratos en 2016-2019, por debajo del mínimo.
    filas = [
        (1, 2016, "Contratación directa", "Prestación de servicios", 30, 300.0),
        (1, 2018, "Licitación pública", "Obra", 10, 700.0),
        (1, 2013, "Contratación directa", "Prestación de servicios", 20, 100.0),
        (1, 2014, "Mínima cuantía", "Suministro", 20, 100.0),
        (2, 2017, "Contratación directa", "Prestación de servicios", 10, 50.0),
        (1, 2020, "Contratación directa", "Prestación de servicios", 99, 9.0),  # fuera de 2016-2019
    ]
    return pd.DataFrame(filas, columns=["codmpio", "anio", "modalidad", "tipo", "contratos", "valor"])


def test_clasificar_modalidades_y_tipos():
    s = panel.clasificar(pd.DataFrame({
        "modalidad": ["Contratación Directa", "Selección abreviada de menor cuantía", "Mínima cuantía", None, "Régimen especial"],
        "tipo": ["Prestación de servicios", "Suministro", None, "Obra", "Prestacion de servicios"]}))
    assert s.directa.tolist() == [True, False, False, False, False]
    assert s.competitiva.tolist() == [False, True, True, False, False]
    assert s.prestacion.tolist() == [True, False, False, False, True]


def test_por_periodo_suma_solo_los_anios_del_gobierno():
    p = panel.por_periodo(_secop(), None, {2015: (2016, 2019)}, ultimo_anio=2025).set_index("codmpio")
    assert p.loc[1, "contratos"] == 40
    assert p.loc[1, "directa"] == 30
    assert p.loc[1, "competitiva"] == 10
    assert p.loc[1, "valor_directa"] == 300
    assert p.loc[1, "anios"] == 4
    assert p.loc[2, "competitiva"] == 0  # sin contratos competitivos queda en cero, no en vacío
    assert (p.ano == 2015).all()


def test_por_periodo_recorta_al_ultimo_anio_y_omite_periodos_futuros():
    p = panel.por_periodo(_secop(), None, {2019: (2020, 2023), 2023: (2024, 2027)}, ultimo_anio=2021)
    assert set(p.ano) == {2019}
    assert p.anios.iloc[0] == 2  # 2020 y 2021


def test_indicadores_exigen_el_minimo_de_contratos():
    p = panel.por_periodo(_secop(), None, {2015: (2016, 2019)}, ultimo_anio=2025)
    i = panel.indicadores(p).set_index("codmpio")
    assert i.loc[1, "pct_directa"] == pytest.approx(0.75)
    assert i.loc[1, "pct_competitiva"] == pytest.approx(0.25)
    assert i.loc[1, "pct_directa_valor"] == pytest.approx(0.3)
    assert i.loc[1, "contratos_al_anio"] == pytest.approx(10)
    assert np.isnan(i.loc[2, "pct_directa"])  # 10 contratos < MIN_CONTRATOS


def test_construir_une_periodo_siguiente_y_anterior():
    duelos = pd.DataFrame({"codmpio": [1], "ano": [2015], "censo_electoral": [5000], "votos_candidatos": [3000]})
    d = panel.construir(duelos, _secop(), None, ultimo_anio=2025).iloc[0]
    assert d.pct_directa == pytest.approx(0.75)
    assert d.pct_directa_previo == pytest.approx(0.5)  # 2012-2015: 20 directos de 40
    assert d.cambio_pct_directa == pytest.approx(0.25)
    assert d.contratos_por_mil_electores == pytest.approx(2.0)  # 10 al año por 5.000 electores
    assert d.participacion == pytest.approx(0.6)
    assert d.log_censo == pytest.approx(np.log(5000))


def test_ultimo_anio_completo_en_el_cambio_de_anio():
    anios = pd.Series([2024, 2025, 2026])
    assert panel.ultimo_anio_completo(anios) == 2025                    # sin fecha: la regla de antes
    assert panel.ultimo_anio_completo(anios, "2026-12-01") == 2025      # 2026 en curso
    assert panel.ultimo_anio_completo(anios, "2027-01-01") == 2025      # diciembre todavía sin registrar del todo
    assert panel.ultimo_anio_completo(pd.Series([2025, 2026, 2027]), "2027-02-01") == 2026
    # Si la descarga no trajo el año que debería estar completo, no se inventa: se queda en el último con datos.
    assert panel.ultimo_anio_completo(pd.Series([2024, 2025]), "2027-02-01") == 2025
