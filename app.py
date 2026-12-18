import os
from datetime import date, datetime, timedelta

from flask import Flask, render_template
from flask_migrate import Migrate
from models.cliente import Cliente
from models.servicio import Servicio
from models.turno import Turno
from models.estados_turno import EstadoTurno, ESTADOS_ACTIVOS
from routes.clientes_routes import cliente_bp
from routes.servicios_routes import servicio_bp
from routes.turnos_routes import turnos_bp

from models.db import db

app = Flask(__name__)

# Por defecto SQLite en instance/turnero.db; DATABASE_URL permite usar otra base (por ejemplo Postgres).
database_url = os.environ.get("DATABASE_URL", "sqlite:///turnero.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
# Necesaria para la sesion (mensajes flash). En produccion definir la variable de entorno SECRET_KEY.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "turnero-solo-desarrollo")

db.init_app(app)

migrate = Migrate(app, db)

@app.template_filter("moneda")
def formato_moneda(valor):
    """1500.5 -> '$ 1.500,50'"""
    if valor is None:
        return ""
    texto = f"{valor:,.2f}"
    return "$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")

@app.template_filter("duracion")
def formato_duracion(minutos):
    """90 -> '1 h 30 min'"""
    horas, resto = divmod(int(minutos or 0), 60)
    if horas and resto:
        return f"{horas} h {resto} min"
    if horas:
        return f"{horas} h"
    return f"{resto} min"

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

@app.template_filter("fecha_larga")
def formato_fecha_larga(fecha):
    """-> 'jueves 17 de diciembre'"""
    return f"{DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}"

@app.template_filter("dia_corto")
def formato_dia_corto(fecha):
    """-> 'vie 18/12'"""
    return f"{DIAS[fecha.weekday()][:3]} {fecha:%d/%m}"

@app.route("/")
def inicio():
    ahora = datetime.now()
    inicio_dia = datetime.combine(date.today(), datetime.min.time())
    fin_dia = inicio_dia + timedelta(days=1)

    cantidad_clientes = Cliente.query.filter_by(activo=True).count()

    # Agenda del dia: todo lo que no se cancelo (incluye los ya realizados).
    turnos_hoy = Turno.query.filter(
        Turno.fecha_hora >= inicio_dia,
        Turno.fecha_hora < fin_dia,
        Turno.estado != EstadoTurno.CANCELADO,
    ).order_by(Turno.fecha_hora).all()

    ingreso_estimado_hoy = sum((t.servicio.precio for t in turnos_hoy), 0)

    por_confirmar = Turno.query.filter(
        Turno.fecha_hora >= ahora,
        Turno.estado == EstadoTurno.PENDIENTE,
    ).count()

    # Proximos dias: desde manana, para no repetir la agenda de hoy.
    proximos_turnos = Turno.query.filter(
        Turno.fecha_hora >= fin_dia,
        Turno.estado.in_(ESTADOS_ACTIVOS),
    ).order_by(Turno.fecha_hora).limit(6).all()

    return render_template(
        "dashboard/index.html",
        ahora=ahora,
        cantidad_clientes=cantidad_clientes,
        turnos_hoy=turnos_hoy,
        ingreso_estimado_hoy=ingreso_estimado_hoy,
        por_confirmar=por_confirmar,
        proximos_turnos=proximos_turnos,
    )

app.register_blueprint(cliente_bp)
app.register_blueprint(servicio_bp)
app.register_blueprint(turnos_bp)