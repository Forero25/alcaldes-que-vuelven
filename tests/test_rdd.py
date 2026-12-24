import sys, pathlib
import numpy as np
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "analisis"))
import rdd


def _panel(salto, n=1500, semilla=1):
    r = np.random.default_rng(semilla)
    m = r.uniform(-0.5, 0.5, n)
    d = pd.DataFrame({"margen_exalcalde": m, "codmpio": r.integers(1, 700, n), "ano": r.choice([2015, 2019, 2023], n)})
    d["gano_exalcalde"] = (m > 0).astype(int)
    d["y"] = 0.6 + 0.2 * m + salto * (m > 0) + r.normal(0, 0.05, n)
    return d


def test_recupera_un_salto_conocido():
    r = rdd.estimar(_panel(0.05), "y")
    assert r["ic95_robusto"][0] < 0.05 < r["ic95_robusto"][1]
    assert r["p_robusto"] < 0.01


def test_sin_salto_no_inventa_efecto():
    r = rdd.estimar(_panel(0.0, semilla=3), "y")
    assert r["ic95_robusto"][0] < 0 < r["ic95_robusto"][1]


def test_muestra_chica_no_estima():
    assert rdd.estimar(_panel(0.05, n=30), "y") is None


def test_tramos_de_la_grafica():
    d = _panel(0.05)
    t = rdd.binned(d, "y", ancho=0.1, rango=0.3)
    xs = [b["x"] for b in t]
    # Tramos de 0,1 centrados en ±0,05, ±0,15, ±0,25: ninguno cruza el corte.
    assert xs == [-0.25, -0.15, -0.05, 0.05, 0.15, 0.25]
    assert sum(b["n"] for b in t) == int((d.margen_exalcalde.abs() <= 0.3).sum())
    izq, der = next(b for b in t if b["x"] == -0.05), next(b for b in t if b["x"] == 0.05)
    assert abs((der["y"] - izq["y"]) - (0.05 + 0.2 * 0.1)) < 0.02  # salto + pendiente entre los dos centros


def test_media_en_el_corte_usa_solo_el_lado_perdedor():
    d = pd.DataFrame({"margen_exalcalde": [-0.20, -0.04, -0.01, 0.01, 0.03], "y": [9.0, 1.0, 3.0, 50.0, 70.0]})
    assert rdd.media_en_el_corte(d, "y", h=0.05) == 2.0
    assert np.isnan(rdd.media_en_el_corte(d, "y", h=0.005))


def test_dona_quita_las_elecciones_mas_apretadas():
    d = _panel(0.05, n=3000)
    r = rdd.estimar(d, "y")
    rd = rdd.estimar(d, "y", dona=0.02)
    assert rd["n_izquierda"] + rd["n_derecha"] < r["n_izquierda"] + r["n_derecha"]
    assert rd["ic95_robusto"][0] < 0.05 < rd["ic95_robusto"][1]


def test_efectos_fijos_de_eleccion():
    d = _panel(0.0, n=60)
    fe = rdd.efectos_fijos(d)
    assert fe.shape == (60, 2) and set(np.unique(fe)) <= {0.0, 1.0}
    assert rdd.efectos_fijos(d.assign(ano=2019)) is None


def test_densidad_detecta_manipulacion_del_margen():
    # Sin manipulación, el margen es continuo en el corte; si se amontonan victorias apretadas del exalcalde
    # justo a la derecha, la prueba de Cattaneo, Jansson y Ma debe rechazar.
    r = np.random.default_rng(1)
    m = r.uniform(-0.5, 0.5, 1500)
    limpio = rdd.densidad(pd.DataFrame({"margen_exalcalde": m}))
    assert limpio["p_valor"] > 0.10
    assert limpio["n_izquierda"] + limpio["n_derecha"] == 1500
    amontonado = rdd.densidad(pd.DataFrame({"margen_exalcalde": np.r_[m, r.uniform(0, 0.03, 250)]}))
    assert amontonado["p_valor"] < 0.01


def test_errores_agrupados_sin_cambio_silencioso_de_vce():
    # Con cluster, rdrobust solo acepta cr1, cr2 o cr3; si recibe hc1 avisa y lo cambia a cr1 por su cuenta.
    # El estimador tiene que pedir directamente el que usa, para que el código diga lo que de verdad se calcula.
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = rdd.estimar(_panel(0.05), "y")
    assert r is not None
