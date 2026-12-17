from datetime import timedelta

from .db import db
from .estados_turno import EstadoTurno

class Turno(db.Model):
    __tablename__ = "turno"
    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(db.DateTime, nullable=False)
    estado = db.Column(db.String(20), nullable=False, default=EstadoTurno.PENDIENTE)
    observaciones = db.Column(db.Text, nullable=True)

    cliente_id = db.Column(db.Integer, db.ForeignKey("cliente.id"), nullable=False)
    servicio_id = db.Column(db.Integer, db.ForeignKey("servicio.id"), nullable=False)

    @property
    def fecha_fin(self):
        return self.fecha_hora + timedelta(minutes=self.servicio.duracion_minutos or 0)
