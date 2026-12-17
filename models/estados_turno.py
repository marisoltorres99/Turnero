class EstadoTurno:
    PENDIENTE = "Pendiente"
    CONFIRMADO = "Confirmado"
    CANCELADO = "Cancelado"
    REALIZADO = "Realizado"

# Estados en los que un turno ocupa su horario (cuenta para superposicion y dashboard).
ESTADOS_ACTIVOS = (EstadoTurno.PENDIENTE, EstadoTurno.CONFIRMADO)
