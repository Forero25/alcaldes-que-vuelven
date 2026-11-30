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
