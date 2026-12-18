from datetime import datetime, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, abort, flash
from models.turno import Turno
from models.cliente import Cliente
from models.servicio import Servicio
from models.estados_turno import EstadoTurno, ESTADOS, ESTADOS_ACTIVOS
from models.db import db

turnos_bp = Blueprint("turno", __name__, url_prefix="/turnos")

def _duracion(minutos):
    # Un servicio sin duracion valida ocupa igual al menos un minuto.
    return timedelta(minutes=max(minutos or 0, 1))

def _verificar_superposicion(fecha_hora, cliente_id, servicio_id, turno_id=None):
    cliente_id = int(cliente_id)
    servicio_id = int(servicio_id)

    servicio = db.session.get(Servicio, servicio_id)
    if not servicio:
        return "El servicio seleccionado no existe."

    fin = fecha_hora + _duracion(servicio.duracion_minutos)

    # Un turno existente solo puede pisar el nuevo si empezo hace menos que la duracion mas larga.
    duracion_maxima = db.session.query(db.func.max(Servicio.duracion_minutos)).scalar()

    query = Turno.query.filter(
        Turno.estado.in_(ESTADOS_ACTIVOS),
        Turno.fecha_hora < fin,
        Turno.fecha_hora > fecha_hora - _duracion(duracion_maxima),
        db.or_(Turno.servicio_id == servicio_id, Turno.cliente_id == cliente_id),
    )
    if turno_id is not None:
        query = query.filter(Turno.id != turno_id)

    conflicto_servicio = None
    conflicto_cliente = None
    for otro in query.order_by(Turno.fecha_hora):
        fin_otro = otro.fecha_hora + _duracion(otro.servicio.duracion_minutos)
        if not (otro.fecha_hora < fin and fecha_hora < fin_otro):
            continue
        if otro.servicio_id == servicio_id and not conflicto_servicio:
            conflicto_servicio = (otro.fecha_hora, fin_otro)
        if otro.cliente_id == cliente_id and not conflicto_cliente:
            conflicto_cliente = (otro.fecha_hora, fin_otro)

    if conflicto_servicio:
        inicio_otro, fin_otro = conflicto_servicio
        return (
            "Ya hay un turno pendiente o confirmado para ese servicio que se superpone "
            f"con ese horario ({inicio_otro:%d/%m/%Y %H:%M} a {fin_otro:%H:%M})."
        )

    if conflicto_cliente:
        inicio_otro, fin_otro = conflicto_cliente
        return (
            "El cliente ya tiene un turno pendiente o confirmado que se superpone "
            f"con ese horario ({inicio_otro:%d/%m/%Y %H:%M} a {fin_otro:%H:%M})."
        )

    return None

def _verificar_fecha_pasada(fecha_hora):
    if fecha_hora < datetime.now():
        return "No se puede agendar un turno en una fecha y hora pasada."

    return None

PERIODOS = {
    "hoy": "Hoy",
    "proximos": "Próximos",
    "pasados": "Pasados",
    "todos": "Todos",
}
PERIODO_POR_DEFECTO = "proximos"

def _filtrar_periodo(query, periodo, ahora):
    """Aplica el filtro de periodo y el orden que le corresponde."""
    if periodo == "hoy":
        inicio_dia = datetime.combine(ahora.date(), datetime.min.time())
        return query.filter(
            Turno.fecha_hora >= inicio_dia,
            Turno.fecha_hora < inicio_dia + timedelta(days=1),
        ).order_by(Turno.fecha_hora)
    if periodo == "proximos":
        return query.filter(Turno.fecha_hora >= ahora).order_by(Turno.fecha_hora)
    if periodo == "pasados":
        return query.filter(Turno.fecha_hora < ahora).order_by(Turno.fecha_hora.desc())
    return query.order_by(Turno.fecha_hora.desc())

@turnos_bp.route("/")
def listar():
    periodo = request.args.get("periodo", PERIODO_POR_DEFECTO)
    if periodo not in PERIODOS:
        periodo = PERIODO_POR_DEFECTO

    estado = request.args.get("estado", "")
    if estado not in ESTADOS:
        estado = ""

    ahora = datetime.now()
    query = Turno.query
    if estado:
        query = query.filter(Turno.estado == estado)

    turnos = _filtrar_periodo(query, periodo, ahora).all()
    # Cantidad por periodo (respetando el estado elegido) para mostrar en cada pestaña.
    conteos = {clave: _filtrar_periodo(query, clave, ahora).count() for clave in PERIODOS}
    hay_turnos = db.session.query(Turno.id).first() is not None

    return render_template(
        "turnos/listado.html",
        turnos=turnos,
        periodo=periodo,
        estado=estado,
        periodos=PERIODOS,
        estados=ESTADOS,
        conteos=conteos,
        hay_turnos=hay_turnos,
    )

@turnos_bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    clientes = Cliente.query.filter_by(activo=True).order_by(Cliente.apellido, Cliente.nombre).all()
    servicios = Servicio.query.filter_by(activo=True).order_by(Servicio.nombre).all()

    if request.method == "POST":
        fecha_hora = datetime.strptime(request.form["fecha_hora"], "%Y-%m-%dT%H:%M")
        observaciones = request.form["observaciones"]
        cliente_id = request.form["cliente_id"]
        servicio_id = request.form["servicio_id"]

        error = _verificar_fecha_pasada(fecha_hora) or _verificar_superposicion(fecha_hora, cliente_id, servicio_id)
        if error:
            # Turno transitorio solo para volver a mostrar lo que se cargo.
            datos_enviados = Turno(
                fecha_hora=fecha_hora,
                observaciones=observaciones,
                cliente_id=int(cliente_id),
                servicio_id=int(servicio_id),
            )
            return render_template(
                "turnos/form.html", turno=datos_enviados, es_nuevo=True,
                clientes=clientes, servicios=servicios, error=error,
            )

        nuevo = Turno(
            fecha_hora=fecha_hora,
            observaciones=observaciones,
            cliente_id=cliente_id,
            servicio_id=servicio_id,
        )

        db.session.add(nuevo)
        db.session.commit()

        flash(
            f"Turno agendado: {nuevo.cliente.nombre} {nuevo.cliente.apellido}, "
            f"{nuevo.servicio.nombre}, el {nuevo.fecha_hora:%d/%m} a las {nuevo.fecha_hora:%H:%M}.",
            "exito",
        )

        return redirect(url_for("turno.listar"))

    return render_template("turnos/form.html", clientes=clientes, servicios=servicios)

@turnos_bp.route("/editar/<int:id>", methods=["GET", "POST"])
def editar(id):
    turno = db.session.get(Turno, id)

    if not turno:
        return "Turno no encontrado"

    # Ademas de los activos, se incluyen el cliente y el servicio actuales del turno aunque esten
    # inactivos; si no, el select elegiria otro sin avisar al guardar.
    clientes = Cliente.query.filter(
        db.or_(Cliente.activo.is_(True), Cliente.id == turno.cliente_id)
    ).order_by(Cliente.apellido, Cliente.nombre).all()
    servicios = Servicio.query.filter(
        db.or_(Servicio.activo.is_(True), Servicio.id == turno.servicio_id)
    ).order_by(Servicio.nombre).all()

    if request.method == "POST":
        fecha_hora = datetime.strptime(request.form["fecha_hora"], "%Y-%m-%dT%H:%M")
        estado = request.form["estado"]
        cliente_id = request.form["cliente_id"]
        servicio_id = request.form["servicio_id"]

        error = None
        if fecha_hora != turno.fecha_hora:
            error = _verificar_fecha_pasada(fecha_hora)

        if not error and estado in ESTADOS_ACTIVOS:
            error = _verificar_superposicion(fecha_hora, cliente_id, servicio_id, turno_id=turno.id)

        if error:
            # Turno transitorio (fuera de la sesion) solo para volver a mostrar lo enviado;
            # el turno persistido no se toca, asi nada invalido puede llegar a la base.
            datos_enviados = Turno(
                fecha_hora=fecha_hora,
                estado=estado,
                observaciones=request.form["observaciones"],
                cliente_id=int(cliente_id),
                servicio_id=int(servicio_id),
            )
            return render_template(
                "turnos/form.html", turno=datos_enviados, clientes=clientes, servicios=servicios, error=error,
            )

        turno.fecha_hora = fecha_hora
        turno.estado = estado
        turno.observaciones = request.form["observaciones"]
        turno.cliente_id = cliente_id
        turno.servicio_id = servicio_id

        db.session.commit()

        flash(f"Turno de {turno.cliente.nombre} {turno.cliente.apellido} actualizado.", "exito")

        return redirect(url_for("turno.listar"))

    return render_template("turnos/form.html", turno=turno, clientes=clientes, servicios=servicios)

@turnos_bp.route("/cancelar/<int:id>", methods=["POST"])
def cancelar(id):
    turno = db.session.get(Turno, id)

    if not turno:
        abort(404)

    turno.estado = EstadoTurno.CANCELADO

    db.session.commit()

    flash(f"Turno de {turno.cliente.nombre} {turno.cliente.apellido} del {turno.fecha_hora:%d/%m} cancelado.", "aviso")

    # Volver al listado con los mismos filtros; solo se aceptan rutas del listado de turnos.
    volver = request.form.get("volver", "")
    if volver.startswith("/turnos/"):
        return redirect(volver)

    return redirect(url_for("turno.listar"))

