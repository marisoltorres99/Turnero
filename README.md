# Turnero

Sistema de gestión de turnos desarrollado con Flask.

## Tecnologías

- Python
- Flask
- Flask-SQLAlchemy
- Flask-Migrate
- SQLite

## Estado

Proyecto en desarrollo.

## Correr en local

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app app db upgrade
python seed.py            # opcional: carga datos de ejemplo si la base está vacía
flask --app app run --debug
```

`python seed.py --reset` borra todos los datos y vuelve a cargar los de ejemplo.

## Deploy en Render

El repo incluye `render.yaml`, así que se puede crear el servicio como *Blueprint*:

1. En Render: **New → Blueprint** y elegir este repositorio.
2. Render crea el web service `turnero` con:
   - Build: `pip install -r requirements.txt`
   - Start: `flask --app app db upgrade && python seed.py && gunicorn app:app`
   - Variable `SECRET_KEY` generada automáticamente.
   - Python según `.python-version`.

Para crearlo a mano (**New → Web Service**), usar esos mismos comandos y definir `SECRET_KEY`.

**Importante:** el disco de Render es temporal. La base SQLite se pierde en cada deploy o reinicio
(el plan gratuito además se duerme tras 15 minutos sin uso), y al arrancar `seed.py` vuelve a cargar
los datos de ejemplo. Para datos persistentes, crear una base Postgres, definir `DATABASE_URL` y
agregar un driver (`psycopg[binary]`) a `requirements.txt`.
