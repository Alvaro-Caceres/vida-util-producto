"""Genera datos de ejemplo 100% inventados para vida-util-producto.

Ejecutar una vez para poblar vida_util_producto.db:
    python seed_data.py
"""
import random
from datetime import datetime, timedelta

from database import db_session, dias_plan, init_db

RESPONSABLES = ["Analista A", "Analista B", "Analista C", "Jefe de Calidad"]

# (producto, vida_util_estimada_dias, escenario)
# escenario determina como se generan las evaluaciones de ejemplo:
#   finalizada        -> plan completo evaluado, todo "Conforme"
#   rechazada         -> se corta a medio plan con un "No conforme"
#   en_curso_al_dia   -> evaluada hasta hoy, sin atraso
#   en_curso_atrasada -> le quedo pendiente una evaluacion que ya vencio
PRUEBAS_DEF = [
    ("Queso fresco envasado", 45, "finalizada"),
    ("Jamon cocido en lonjas", 30, "finalizada"),
    ("Yogur natural botella", 30, "finalizada"),
    ("Pure de papas envasado", 60, "finalizada"),
    ("Mermelada artesanal frasco", 120, "finalizada"),
    ("Salsa bechamel refrigerada", 21, "rechazada"),
    ("Guacamole porcionado", 14, "rechazada"),
    ("Pate vegetal untable", 45, "rechazada"),
    ("Pollo marinado bandeja", 21, "en_curso_al_dia"),
    ("Pasta fresca rellena", 30, "en_curso_al_dia"),
    ("Hummus envasado", 45, "en_curso_al_dia"),
    ("Caldo de verduras envasado", 60, "en_curso_al_dia"),
    ("Sopa crema envasada", 90, "en_curso_atrasada"),
    ("Ensalada mixta bolsa", 14, "en_curso_atrasada"),
    ("Queso crema untable", 60, "en_curso_atrasada"),
]

MOTIVOS_RECHAZO = [
    "Olor a rancio detectado, se descarta la prueba",
    "Aspecto alterado (separacion de fases), no continua",
    "Cambio de color evidente, se da por no conforme",
]


def _fecha(d):
    return d.strftime("%Y-%m-%d")


def _insertar_prueba(conn, producto, lote, fecha_inicio, vida_util, responsable, estado):
    cur = conn.execute(
        """INSERT INTO pruebas_vida_util
           (producto, lote_prueba, fecha_inicio, vida_util_estimada_dias, responsable, estado)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (producto, lote, _fecha(fecha_inicio), vida_util, responsable, estado),
    )
    return cur.lastrowid


def _insertar_evaluacion(conn, prueba_id, dia, fecha_eval, aspecto, olor, resultado, observacion=None):
    conn.execute(
        """INSERT INTO evaluaciones
           (prueba_id, dia_evaluacion, fecha_evaluacion, aspecto, olor, resultado_general, observacion)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (prueba_id, dia, _fecha(fecha_eval), aspecto, olor, resultado, observacion),
    )


def _generar_finalizada(conn, producto, idx, vida_util, hoy):
    responsable = random.choice(RESPONSABLES)
    fecha_inicio = hoy - timedelta(days=vida_util + random.randint(5, 20))
    prueba_id = _insertar_prueba(
        conn, producto, f"LP-{idx:03d}", fecha_inicio, vida_util, responsable, "Finalizada"
    )
    for dia in dias_plan(vida_util):
        _insertar_evaluacion(
            conn, prueba_id, dia, fecha_inicio + timedelta(days=dia),
            "Normal", "Normal", "Conforme", None,
        )
    return len(dias_plan(vida_util))


def _generar_rechazada(conn, producto, idx, vida_util, hoy):
    responsable = random.choice(RESPONSABLES)
    fecha_inicio = hoy - timedelta(days=random.randint(35, 90))
    prueba_id = _insertar_prueba(
        conn, producto, f"LP-{idx:03d}", fecha_inicio, vida_util, responsable, "Rechazada"
    )
    plan = dias_plan(vida_util)
    corte = max(1, len(plan) // 2)  # se rechaza antes de llegar al ultimo dia del plan
    total = 0
    for i, dia in enumerate(plan[:corte]):
        es_ultimo = i == corte - 1
        if es_ultimo:
            _insertar_evaluacion(
                conn, prueba_id, dia, fecha_inicio + timedelta(days=dia),
                "Alterado", "Alterado", "No conforme", random.choice(MOTIVOS_RECHAZO),
            )
        else:
            _insertar_evaluacion(
                conn, prueba_id, dia, fecha_inicio + timedelta(days=dia),
                "Normal", "Normal", "Conforme", None,
            )
        total += 1
    return total


def _generar_en_curso(conn, producto, idx, vida_util, hoy, atrasada):
    responsable = random.choice(RESPONSABLES)
    plan = dias_plan(vida_util)
    k = min(len(plan) - 2, random.randint(1, max(1, len(plan) - 2)))  # deja al menos 1 dia pendiente
    dias_evaluados = plan[: k + 1]
    ultimo_dia_evaluado = dias_evaluados[-1]

    if atrasada:
        # El proximo dia del plan ya deberia haberse evaluado (quedo atrasada).
        proximo_dia = plan[k + 1]
        fecha_inicio = hoy - timedelta(days=proximo_dia + random.randint(3, 10))
    else:
        # Se evaluo justo al dia, el proximo control cae en el futuro.
        fecha_inicio = hoy - timedelta(days=ultimo_dia_evaluado)

    prueba_id = _insertar_prueba(
        conn, producto, f"LP-{idx:03d}", fecha_inicio, vida_util, responsable, "En curso"
    )
    for dia in dias_evaluados:
        _insertar_evaluacion(
            conn, prueba_id, dia, fecha_inicio + timedelta(days=dia),
            "Normal", "Normal", "Conforme", None,
        )
    return len(dias_evaluados)


def poblar():
    init_db()
    with db_session() as conn:
        existentes = conn.execute("SELECT COUNT(*) AS n FROM pruebas_vida_util").fetchone()["n"]
        if existentes:
            print("Ya hay datos cargados, no se vuelve a poblar.")
            return

        hoy = datetime.now().date()
        total_evaluaciones = 0

        for idx, (producto, vida_util, escenario) in enumerate(PRUEBAS_DEF, start=1):
            if escenario == "finalizada":
                total_evaluaciones += _generar_finalizada(conn, producto, idx, vida_util, hoy)
            elif escenario == "rechazada":
                total_evaluaciones += _generar_rechazada(conn, producto, idx, vida_util, hoy)
            elif escenario == "en_curso_al_dia":
                total_evaluaciones += _generar_en_curso(conn, producto, idx, vida_util, hoy, atrasada=False)
            elif escenario == "en_curso_atrasada":
                total_evaluaciones += _generar_en_curso(conn, producto, idx, vida_util, hoy, atrasada=True)

        print(f"Listo: {len(PRUEBAS_DEF)} pruebas de vida util, {total_evaluaciones} evaluaciones.")


if __name__ == "__main__":
    poblar()
