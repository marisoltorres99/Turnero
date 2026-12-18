"""Carga datos de ejemplo para la demo.

Uso:
    python seed.py           # carga datos solo si la base esta vacia (no pisa datos existentes)
    python seed.py --reset   # BORRA todos los clientes, servicios y turnos y vuelve a cargar

Los turnos se generan alrededor de la fecha actual (dos semanas para atras y dos para adelante),
asi el dashboard y los filtros siempre tienen contenido. Los turnos de un mismo dia van uno
detras del otro, por lo que nunca se superponen.
"""

import random
import sys
from datetime import date, datetime, time, timedelta

from app import app
from models.cliente import Cliente
from models.db import db
from models.estados_turno import EstadoTurno
from models.servicio import Servicio
from models.turno import Turno

# Datos ficticios. Los emails usan example.com, un dominio reservado para ejemplos.
CLIENTES = [
    ("Valentina", "Gómez", "11 4523-1870", True),
    ("Camila", "Fernández", "11 3987-2214", True),
    ("Lucía", "Martínez", "11 5260-4471", True),
    ("Martina", "López", "", True),
    ("Julieta", "Rodríguez", "11 6612-0935", True),
    ("Sofía", "Díaz", "11 4078-5532", True),
    ("Agustina", "Pérez", "11 3315-7708", True),
    ("Florencia", "Romero", "", True),
    ("Micaela", "Álvarez", "11 5841-2269", True),
    ("Carolina", "Torres", "11 4790-3316", False),
]

# (nombre, duracion en minutos, precio, activo)
SERVICIOS = [
    ("Lifting de pestañas", 60, 18000, True),
    ("Diseño y perfilado de cejas", 30, 9000, True),
    ("Manicura semipermanente", 60, 14000, True),
    ("Pedicura spa", 75, 16000, True),
    ("Limpieza facial profunda", 90, 22000, True),
    ("Masaje descontracturante", 60, 20000, True),
    ("Extensión de pestañas", 120, 30000, False),
]

OBSERVACIONES = [
    "Piel sensible, usar productos hipoalergénicos.",
    "Prefiere tonos nude.",
    "Primera vez, explicar el procedimiento.",
    "Alergia al látex.",
    "Pidió recordatorio por WhatsApp el día anterior.",
    "Traer foto de referencia.",
]

DIAS_ATRAS = 14
DIAS_ADELANTE = 14
HORA_APERTURA = time(9, 0)
HORA_CIERRE = time(19, 0)


def _slug(texto):
    reemplazos = str.maketrans("áéíóúÁÉÍÓÚñÑ", "aeiouAEIOUnN")
    return texto.translate(reemplazos).lower().replace(" ", "")


def _estado_para(inicio, fin, ahora, rnd):
    if fin <= ahora:
        return EstadoTurno.CANCELADO if rnd.random() < 0.12 else EstadoTurno.REALIZADO
    if inicio <= ahora:
        return EstadoTurno.CONFIRMADO
    sorteo = rnd.random()
    if sorteo < 0.06:
        return EstadoTurno.CANCELADO
    if inicio.date() <= date.today() + timedelta(days=2):
        return EstadoTurno.CONFIRMADO if sorteo < 0.75 else EstadoTurno.PENDIENTE
    return EstadoTurno.CONFIRMADO if sorteo < 0.4 else EstadoTurno.PENDIENTE


def cargar():
    rnd = random.Random(42)  # misma semilla -> mismos datos en cada carga
    ahora = datetime.now().replace(second=0, microsecond=0)

    clientes = [
        Cliente(nombre=n, apellido=a, telefono=t or None,
                email=f"{_slug(n)}.{_slug(a)}@example.com", activo=activo)
        for n, a, t, activo in CLIENTES
    ]
    servicios = [
        Servicio(nombre=n, duracion_minutos=d, precio=p, activo=activo)
        for n, d, p, activo in SERVICIOS
    ]
    db.session.add_all(clientes + servicios)
    db.session.flush()

    clientes_activos = [c for c in clientes if c.activo]
    servicios_activos = [s for s in servicios if s.activo]

    turnos = []
    for desplazamiento in range(-DIAS_ATRAS, DIAS_ADELANTE + 1):
        dia = date.today() + timedelta(days=desplazamiento)
        if dia.weekday() == 6:  # domingo cerrado
            continue

        cantidad = rnd.randint(3, 6) if desplazamiento == 0 else rnd.randint(1, 4)
        clientes_del_dia = rnd.sample(clientes_activos, cantidad)
        inicio = datetime.combine(dia, HORA_APERTURA) + timedelta(minutes=rnd.choice([0, 30, 60]))

        for cliente in clientes_del_dia:
            servicio = rnd.choice(servicios_activos)
            fin = inicio + timedelta(minutes=servicio.duracion_minutos)
            if fin.time() > HORA_CIERRE or fin.date() != dia:
                break

            turnos.append(Turno(
                fecha_hora=inicio,
                estado=_estado_para(inicio, fin, ahora, rnd),
                observaciones=rnd.choice(OBSERVACIONES) if rnd.random() < 0.3 else None,
                cliente_id=cliente.id,
                servicio_id=servicio.id,
            ))
            # Hueco opcional entre turnos; arranca siempre despues de que termina el anterior.
            inicio = fin + timedelta(minutes=rnd.choice([0, 0, 15, 30, 60]))

    db.session.add_all(turnos)
    db.session.commit()
    return len(clientes), len(servicios), len(turnos)


def borrar_todo():
    Turno.query.delete()
    Cliente.query.delete()
    Servicio.query.delete()
    db.session.commit()


def main():
    reset = "--reset" in sys.argv[1:]

    with app.app_context():
        if reset:
            borrar_todo()
            print("Se borraron todos los datos.")
        elif Cliente.query.first() or Servicio.query.first() or Turno.query.first():
            print("La base ya tiene datos; no se carga nada. Usá --reset para reemplazarlos.")
            return

        clientes, servicios, turnos = cargar()
        print(f"Datos de ejemplo cargados: {clientes} clientes, {servicios} servicios, {turnos} turnos.")


if __name__ == "__main__":
    main()
