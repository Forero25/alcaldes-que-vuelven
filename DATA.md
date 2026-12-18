# Datos

## Resultados electorales: Centro de Datos CEDE (Universidad de los Andes)

| | |
| --- | --- |
| Fuente | Resultados electorales de Colombia, v1.1.1. Torres, Barinas-Forero, Forero-Mesa, Sánchez y Tibavisco, Documentos CEDE 2026-16 |
| Acceso | Por solicitud a datoscede@uniandes.edu.co |
| Uso | El CEDE autorizó por correo (19-nov-2026) publicar el código y los resultados agregados, incluidas tablas derivadas como los márgenes de victoria por municipio y elección, citando las fuentes |

**Las bases crudas no están en este repositorio y no se redistribuyen.** `electoral/derivar.py` las lee desde una carpeta local (`CEDE_DIR`) y escribe `datos/duelos.csv`: una fila por municipio y elección, con el margen, si ganó el exalcalde y características de la elección. No incluye nombres de candidatos ni partidos. Para replicar desde cero, pida las bases al CEDE y corra `CEDE_DIR=/ruta python electoral/derivar.py`.

## Contratación: SECOP I y SECOP II (datos.gov.co)

SECOP Integrado (conjunto `rpmr-utcd`), de Colombia Compra Eficiente en datos.gov.co, con licencia CC BY-SA 4.0. Reúne SECOP I y SECOP II, lo que permite cubrir las alcaldías desde 2012. Se agregan en el servidor (consultas SoQL con `group by`) por municipio, año, modalidad y tipo de contrato, solo para las alcaldías (administración central del municipio). No se guardan filas de contratos ni datos de contratistas. El inventario de conjuntos (`secop/descubrimiento.json`, de `secop/descubrir.py`) guarda solo esquemas, conteos y valores de columnas categóricas; las columnas con datos de personas (nombres, documentos, ordenadores del gasto o de pago, contratistas, representantes, contacto) no se consultan, y una prueba revisa que el archivo publicado no las traiga.

## Códigos de municipio (DIVIPOLA)

`datos/divipola.csv` asocia el nombre de cada departamento y municipio con su código DIVIPOLA del DANE, que es información pública. Se usa para asignar cada contrato de SECOP a su municipio por nombre; `datos/secop_control.json` reporta cuántos contratos no se pudieron asignar.
