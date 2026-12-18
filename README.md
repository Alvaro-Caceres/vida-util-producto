# Control de Vida Util de Producto (demo de portafolio)

## La historia

Las pruebas de vida util (shelf-life) de productos envasados se llevaban
en una planilla Excel compartida: cada producto nuevo se evaluaba cada
cierto numero de dias (dia 0, 3, 7, 14...) hasta llegar a su fecha de
vencimiento estimada. El problema era que, con varias pruebas corriendo
en paralelo, era facil perder de vista cual tocaba evaluar esta semana
— y mas de una vez una evaluacion quedo atrasada varios dias sin que
nadie se diera cuenta hasta revisar la planilla completa a mano.

Esta app reemplaza esa planilla por un panel que calcula automaticamente
cual es la proxima evaluacion pendiente de cada prueba en curso, la
ordena por urgencia y avisa con una alerta cuando una evaluacion ya
deberia haberse hecho y no se hizo.

> Datos 100% sinteticos generados por `seed_data.py`. Ningun dato, logo
> ni codigo de esta carpeta proviene de una empresa real.

## Que resuelve

- **Plan de evaluacion automatico**: a partir de la vida util estimada
  de cada prueba, se calculan los dias de control estandar (0, 3, 7,
  14, 21...) sin tener que anotarlos a mano.
- **Dashboard de urgencia**: lista las pruebas en curso ordenadas por
  cuanto falta (o cuanto se atraso) para su proxima evaluacion, con
  contador de pruebas en curso, finalizadas y rechazadas.
- **Alerta de atrasos**: si la fecha objetivo de una evaluacion ya paso
  y nadie la registro, aparece marcada en rojo en vez de perderse en
  una planilla.
- **Cierre automatico de estado**: si una evaluacion resulta "No
  conforme", la prueba se marca Rechazada; si se completa el ultimo dia
  del plan sin novedades, se marca Finalizada.
- **Historial**: todas las pruebas con su ultima evaluacion y resultado,
  para auditoria.

## Stack

FastAPI + Jinja2 + HTMX + SQLite. Sin frameworks de frontend pesados:
HTMX se encarga de las actualizaciones parciales (guardar una evaluacion,
crear una prueba) sin escribir una sola linea de JavaScript.

## Como correrlo

```bash
cd vida-util-producto
uv venv
uv pip install -r requirements.txt
.venv\Scripts\python.exe seed_data.py
.venv\Scripts\uvicorn.exe main:app --reload
```

Abrir http://localhost:8000
