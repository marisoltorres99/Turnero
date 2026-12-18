class EstadoTurno:
    PENDIENTE = "Pendiente"
    CONFIRMADO = "Confirmado"
    CANCELADO = "Cancelado"
    REALIZADO = "Realizado"

# Todos los estados, en el orden en que se muestran en filtros y formularios.
ESTADOS = (EstadoTurno.PENDIENTE, EstadoTurno.CONFIRMADO, EstadoTurno.REALIZADO, EstadoTurno.CANCELADO)

# Estados en los que un turno ocupa su horario (cuenta para superposicion y dashboard).
ESTADOS_ACTIVOS = (EstadoTurno.PENDIENTE, EstadoTurno.CONFIRMADO)
