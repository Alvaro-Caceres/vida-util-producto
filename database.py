"""Base de datos para vida-util-producto.

Tablas:
- pruebas_vida_util: cada prueba de estabilidad/vida util de un producto
- evaluaciones: resultado de cada evaluacion periodica de una prueba

Tambien define el plan estandar de dias de evaluacion (0, 3, 7, 14...)
usado tanto por la app como por el generador de datos sinteticos, para
no duplicar esa regla de negocio en dos lugares.
"""
import sqlite3
from contextlib import contextmanager

DB_PATH = "vida_util_producto.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS pruebas_vida_util (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto TEXT NOT NULL,
    lote_prueba TEXT NOT NULL,
    fecha_inicio TEXT NOT NULL,
    vida_util_estimada_dias INTEGER NOT NULL,
    responsable TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'En curso'
        CHECK(estado IN ('En curso', 'Finalizada', 'Rechazada'))
);

CREATE TABLE IF NOT EXISTS evaluaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prueba_id INTEGER NOT NULL REFERENCES pruebas_vida_util(id),
    dia_evaluacion INTEGER NOT NULL,
    fecha_evaluacion TEXT NOT NULL,
    aspecto TEXT NOT NULL CHECK(aspecto IN ('Normal', 'Alterado')),
    olor TEXT NOT NULL CHECK(olor IN ('Normal', 'Alterado')),
    resultado_general TEXT NOT NULL CHECK(resultado_general IN ('Conforme', 'No conforme')),
    observacion TEXT
);
"""

# Plan estandar de dias de evaluacion. Cada prueba usa el subconjunto de
# estos dias que sea <= su vida util estimada, y siempre agrega la vida
# util estimada como ultimo punto de control.
PLAN_EVALUACION = [0, 3, 7, 14, 21, 28, 45, 60, 90, 120]


def dias_plan(vida_util_dias: int) -> list[int]:
    dias = [d for d in PLAN_EVALUACION if d <= vida_util_dias]
    if not dias or dias[-1] != vida_util_dias:
        dias.append(vida_util_dias)
    return dias


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
