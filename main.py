"""App de demo: Control de Vida Util de Producto.

Digitaliza el seguimiento de pruebas de vida util (shelf-life) de
productos envasados: cada prueba se evalua en dias establecidos (0, 3,
7, 14...) hasta llegar a la vida util estimada, y el dashboard avisa
cuales evaluaciones tocan esta semana y cuales ya quedaron atrasadas.

Datos 100% sinteticos, generados por seed_data.py.
"""
from datetime import datetime, timedelta

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from database import db_session, dias_plan, init_db

app = FastAPI(title="Control de Vida Util de Producto - Demo de Portafolio")
templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def startup():
    init_db()


def _proxima_evaluacion_pendiente(conn, prueba, hoy):
    """Calcula el proximo dia de plan sin evaluar para una prueba en curso.

    Devuelve None si ya se evaluaron todos los dias del plan (la prueba
    deberia cerrarse manualmente a Finalizada o Rechazada).
    """
    dias_evaluados = {
        row["dia_evaluacion"]
        for row in conn.execute(
            "SELECT dia_evaluacion FROM evaluaciones WHERE prueba_id = ?", (prueba["id"],)
        ).fetchall()
    }
    plan = dias_plan(prueba["vida_util_estimada_dias"])
    proximo = next((d for d in plan if d not in dias_evaluados), None)
    if proximo is None:
        return None

    fecha_inicio = datetime.strptime(prueba["fecha_inicio"], "%Y-%m-%d").date()
    fecha_objetivo = fecha_inicio + timedelta(days=proximo)
    dias_para_evaluar = (fecha_objetivo - hoy).days
    return {
        "id": prueba["id"],
        "producto": prueba["producto"],
        "lote_prueba": prueba["lote_prueba"],
        "responsable": prueba["responsable"],
        "dia_evaluacion": proximo,
        "fecha_objetivo": fecha_objetivo.isoformat(),
        "dias_para_evaluar": dias_para_evaluar,
        "atrasada": dias_para_evaluar < 0,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    hoy = datetime.now().date()
    with db_session() as conn:
        pruebas_en_curso = conn.execute(
            "SELECT * FROM pruebas_vida_util WHERE estado = 'En curso' ORDER BY fecha_inicio"
        ).fetchall()
        conteo = conn.execute(
            "SELECT estado, COUNT(*) AS n FROM pruebas_vida_util GROUP BY estado"
        ).fetchall()

        pendientes = []
        for prueba in pruebas_en_curso:
            item = _proxima_evaluacion_pendiente(conn, prueba, hoy)
            if item is not None:
                pendientes.append(item)

    pendientes.sort(key=lambda p: p["dias_para_evaluar"])
    conteo_estados = {row["estado"]: row["n"] for row in conteo}
    atrasadas = sum(1 for p in pendientes if p["atrasada"])

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "pendientes": pendientes,
            "conteo_estados": conteo_estados,
            "atrasadas": atrasadas,
        },
    )


@app.get("/nueva-prueba", response_class=HTMLResponse)
def nueva_prueba_form(request: Request):
    hoy = datetime.now().strftime("%Y-%m-%d")
    return templates.TemplateResponse("nueva_prueba.html", {"request": request, "hoy": hoy})


@app.post("/nueva-prueba", response_class=HTMLResponse)
def nueva_prueba_guardar(
    request: Request,
    producto: str = Form(...),
    lote_prueba: str = Form(...),
    fecha_inicio: str = Form(...),
    vida_util_estimada_dias: int = Form(...),
    responsable: str = Form(...),
):
    with db_session() as conn:
        cur = conn.execute(
            """INSERT INTO pruebas_vida_util
               (producto, lote_prueba, fecha_inicio, vida_util_estimada_dias, responsable, estado)
               VALUES (?, ?, ?, ?, ?, 'En curso')""",
            (producto, lote_prueba, fecha_inicio, vida_util_estimada_dias, responsable),
        )
        prueba_id = cur.lastrowid

    return templates.TemplateResponse(
        "partials/prueba_creada.html",
        {"request": request, "producto": producto, "lote_prueba": lote_prueba, "prueba_id": prueba_id},
    )


@app.get("/evaluar/{prueba_id}", response_class=HTMLResponse)
def evaluar_form(request: Request, prueba_id: int):
    hoy = datetime.now().date()
    with db_session() as conn:
        prueba = conn.execute(
            "SELECT * FROM pruebas_vida_util WHERE id = ?", (prueba_id,)
        ).fetchone()
        historial = conn.execute(
            "SELECT * FROM evaluaciones WHERE prueba_id = ? ORDER BY dia_evaluacion",
            (prueba_id,),
        ).fetchall()
        proximo = None
        if prueba is not None and prueba["estado"] == "En curso":
            proximo = _proxima_evaluacion_pendiente(conn, prueba, hoy)

    dia_sugerido = proximo["dia_evaluacion"] if proximo else ""
    return templates.TemplateResponse(
        "evaluar.html",
        {
            "request": request,
            "prueba": prueba,
            "historial": historial,
            "hoy": hoy.isoformat(),
            "dia_sugerido": dia_sugerido,
        },
    )


@app.post("/evaluar/{prueba_id}", response_class=HTMLResponse)
def evaluar_guardar(
    request: Request,
    prueba_id: int,
    dia_evaluacion: int = Form(...),
    fecha_evaluacion: str = Form(...),
    aspecto: str = Form(...),
    olor: str = Form(...),
    resultado_general: str = Form(...),
    observacion: str = Form(""),
):
    with db_session() as conn:
        prueba = conn.execute(
            "SELECT * FROM pruebas_vida_util WHERE id = ?", (prueba_id,)
        ).fetchone()

        conn.execute(
            """INSERT INTO evaluaciones
               (prueba_id, dia_evaluacion, fecha_evaluacion, aspecto, olor, resultado_general, observacion)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (prueba_id, dia_evaluacion, fecha_evaluacion, aspecto, olor, resultado_general, observacion or None),
        )

        nuevo_estado = prueba["estado"]
        if resultado_general == "No conforme":
            nuevo_estado = "Rechazada"
        elif dia_evaluacion >= prueba["vida_util_estimada_dias"]:
            nuevo_estado = "Finalizada"

        if nuevo_estado != prueba["estado"]:
            conn.execute(
                "UPDATE pruebas_vida_util SET estado = ? WHERE id = ?", (nuevo_estado, prueba_id)
            )

    return templates.TemplateResponse(
        "partials/evaluacion_guardada.html",
        {
            "request": request,
            "producto": prueba["producto"],
            "dia_evaluacion": dia_evaluacion,
            "resultado_general": resultado_general,
            "nuevo_estado": nuevo_estado,
        },
    )


@app.get("/historial", response_class=HTMLResponse)
def historial(request: Request):
    with db_session() as conn:
        pruebas = conn.execute(
            """SELECT p.*,
                      (SELECT e.fecha_evaluacion FROM evaluaciones e
                       WHERE e.prueba_id = p.id ORDER BY e.dia_evaluacion DESC LIMIT 1) AS ultima_fecha,
                      (SELECT e.resultado_general FROM evaluaciones e
                       WHERE e.prueba_id = p.id ORDER BY e.dia_evaluacion DESC LIMIT 1) AS ultimo_resultado,
                      (SELECT COUNT(*) FROM evaluaciones e WHERE e.prueba_id = p.id) AS total_evaluaciones
               FROM pruebas_vida_util p
               ORDER BY p.fecha_inicio DESC"""
        ).fetchall()
    return templates.TemplateResponse("historial.html", {"request": request, "pruebas": pruebas})
