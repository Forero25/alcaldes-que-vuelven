import sys, pathlib
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "electoral"))
import derivar as dv


def test_reglas_de_nombre():
    assert dv.mismo_nombre("JOSE FERNANDO", "ARISTIZABAL", "", "JOSE FERNANDO", "ARISTIZABAL", "CADAVID")
    assert dv.mismo_nombre("EDUARDO E", "PASTRANA", "VASQUEZ", "EDUARDO ENRIQUE", "PASTRANA", "VASQUEZ")
    assert not dv.mismo_nombre("MARIO ANDRES", "SAAVEDRA", "", "MARIO ROBERTO", "SAAVEDRA", "SALAMANCA")
    assert not dv.mismo_nombre("JULIAN ALBERTO", "CABRERA", "", "JULIAN ANDRES", "CABRERA", "LOPEZ")
    assert not dv.mismo_nombre("ANA", "GOMEZ", "", "ANA", "GOMEZ", "RUIZ")  # una sola pieza de evidencia
    assert not dv.mismo_nombre("ANA MARIA", "GOMEZ", "RUIZ", "ANA MARIA", "GOMEZ", "DIAZ")


def _eleccion(filas):
    return pd.DataFrame(filas, columns=["ano", "coddpto", "codmpio", "codigo_partido", "primer_apellido", "segundo_apellido", "nombres", "votos", "elegido", "censoe_total"])


def test_duelo_y_margen():
    d = _eleccion([
        (2011, 5, 1, "P", "PEREZ", "GOMEZ", "JUAN CARLOS", 600, 1, 1000),
        (2011, 5, 1, "Q", "RUIZ", "DIAZ", "LUIS", 400, 0, 1000),
        (2015, 5, 1, "Q", "RUIZ", "DIAZ", "LUIS", 520, 1, 1000),
        (2015, 5, 1, "P", "PEREZ", "GOMEZ", "JUAN CARLOS", 480, 0, 1000),
        (2015, 5, 1, None, None, None, "VOTOS EN BLANCO", 50, 0, 1000),
    ])
    c = dv.marcar_exalcaldes(dv.candidatos(d))
    t, control = dv.duelos(c, anios=(2015,))
    assert len(t) == 1
    r = t.iloc[0]
    assert r.gano_exalcalde == 0 and abs(r.margen_exalcalde - (480 - 520) / 1000) < 1e-9  # el blanco no cuenta
    assert r.anios_desde_ultimo_mandato == 4


def test_excluye_eleccion_sin_elegido_claro():
    d = _eleccion([(2015, 5, 2, "P", "A", "B", "C D", 10, 0, 50), (2015, 5, 2, "Q", "E", "F", "G H", 5, 0, 50)])
    t, control = dv.duelos(dv.marcar_exalcaldes(dv.candidatos(d)), anios=(2015,))
    assert len(t) == 0 and control[2015]["excluidas_sin_elegido_claro"] == 1
