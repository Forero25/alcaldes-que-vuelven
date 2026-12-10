"""Pruebas del cruce de nombres de SECOP con los códigos DIVIPOLA (secop/agregar.py), sin descargar nada."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "secop"))
import agregar as ag

# Mapa reducido con la forma de datos/divipola.csv ya normalizada: (departamento, municipio) -> código.
MAPA = {(ag.norm(d), ag.norm(m)): c for d, m, c in [
    ("Antioquia", "Medellín", 5001), ("Antioquia", "Bello", 5088), ("Antioquia", "San Pedro de los Milagros", 5664),
    ("Antioquia", "San Pedro de Urabá", 5665), ("Valle del Cauca", "Cali", 76001), ("Valle del Cauca", "Bolívar", 76100),
    ("Bolívar", "Cartagena de Indias", 13001), ("Bogotá, D.C.", "Bogotá, D.C.", 11001),
]}


def test_norm_quita_tildes_parentesis_y_sufijos_de_distrito():
    assert ag.norm("Medellín") == "MEDELLIN"
    assert ag.norm("Bogotá, D.C.") == "BOGOTA"
    assert ag.norm("Cartagena de Indias") == "CARTAGENA"
    assert ag.norm("San Andrés (Isla)") == "SAN ANDRES"
    assert ag.norm(None) == ""


def test_departamento_por_nombre_exacto_prefijo_o_nada():
    d = ag.Divipola(MAPA)
    assert d.dpto("Antioquia") == "ANTIOQUIA"
    assert d.dpto("Valle") == "VALLE DEL CAUCA"  # prefijo
    assert d.dpto("No Definido") is None
    assert d.dpto("") is None
    assert d.dpto("Amazonas") is None  # no está en el mapa


def test_municipio_exacto_y_por_prefijo_unico():
    d = ag.Divipola(MAPA)
    assert d("Antioquia", "Bello", "ALCALDIA MUNICIPIO DE BELLO") == 5088
    assert d("Distrito Capital de Bogotá", "Bogotá D.C.", "ALCALDIA MAYOR DE BOGOTA") == 11001
    assert d("Bolívar", "Cartagena", "DISTRITO DE CARTAGENA") == 13001
    # El nombre del departamento no se confunde con el municipio homónimo de otro departamento.
    assert d("Valle del Cauca", "Bolívar", "ALCALDIA DE BOLIVAR") == 76100


def test_prefijo_ambiguo_no_asigna_y_usa_el_nombre_de_la_entidad():
    d = ag.Divipola(MAPA)
    # "San Pedro" coincide con dos municipios de Antioquia: sin más pistas no se adivina.
    assert d("Antioquia", "San Pedro", "ALCALDIA") is None
    # Con el municipio completo en el nombre de la entidad sí se asigna.
    assert d("Antioquia", "No Definido", "ANTIOQUIA - ALCALDIA MUNICIPIO DE SAN PEDRO DE LOS MILAGROS") == 5664


def test_respaldo_por_entidad_prefiere_el_nombre_mas_largo():
    d = ag.Divipola(MAPA)
    # "MEDELLIN" y "BELLO" aparecen; se queda con el más largo solo si es estrictamente más largo.
    assert d("Antioquia", "", "ALCALDIA DE MEDELLIN SEDE BELLO") == 5001
    assert d("Antioquia", "", "ALCALDIA SIN MUNICIPIO") is None


def test_el_resultado_se_guarda_en_cache():
    d = ag.Divipola(MAPA)
    d("Antioquia", "Bello", "X")
    assert d.cache[("Antioquia", "Bello", "X")] == 5088
