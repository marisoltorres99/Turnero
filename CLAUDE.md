# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Turnero is a Flask-based appointment/scheduling management system (UI, code identifiers and user-facing messages are in Spanish). It manages `Cliente` (customers), `Servicio` (services), and `Turno` (appointments) that link a customer to a service at a given date/time with a status, plus a dashboard at `/`.

## Commands

Activate the venv first (Windows): `venv\Scripts\activate` (PowerShell: `venv\Scripts\Activate.ps1`).

- Run the dev server: `flask --app app run` (`python app.py` is NOT wired up — there's no `if __name__ == "__main__"` block)
- Create a migration after changing a model: `flask db migrate -m "description"`
- Apply migrations: `flask db upgrade`
- Install dependencies: `pip install -r requirements.txt`

There are no tests, linter, or build step configured in this repository.

Notes:
- `requirements.txt` is encoded as **UTF-16 LE** (output of `pip freeze >` in PowerShell 5.1). `grep`/`cat` show it garbled; if you edit it, keep the encoding or deliberately convert it to UTF-8.
- The DB URI is `sqlite:///turnero.db`, which Flask-SQLAlchemy 3 resolves to `instance/turnero.db` (gitignored).

## Architecture

App-factory-less setup with a single `app.py` entrypoint:

- `app.py` creates the `Flask` app, configures the SQLite DB, initializes `Flask-SQLAlchemy` and `Flask-Migrate`, defines the dashboard route `inicio` (`/`), and registers each blueprint. **Any new blueprint must be imported and registered here explicitly** — forgetting it silently makes all its routes 404.
- `models/db.py` holds the single shared `db = SQLAlchemy()` instance — always import `db` from here, never instantiate a new one. Models must also be imported (directly or transitively) from `app.py` so Flask-Migrate's autogenerate sees them.
- `models/` — one file per entity (`cliente.py`, `servicio.py`, `turno.py`), plus `estados_turno.py` with the `EstadoTurno` string constants (`PENDIENTE`, `CONFIRMADO`, `CANCELADO`, `REALIZADO`) used as `Turno.estado` values (stored as plain strings, not a DB enum). `Turno` has required foreign keys to `Cliente` and `Servicio`; the reverse relationships (`cliente.turnos` / `turno.cliente`, `servicio.turnos` / `turno.servicio`) are defined via `backref` on `Cliente` and `Servicio`.
- `routes/` — one blueprint per entity. Note the blueprint **names are singular** and differ from the URL prefixes, so endpoints are `cliente.listar`, `servicio.listar`, `turno.listar`, etc. (URL prefixes `/clientes`, `/servicios`, `/turnos`). Each blueprint follows the same route shape: `/` (listar), `/nuevo`, `/editar/<id>`, plus `/desactivar/<id>` + `/activar/<id>` (clientes, servicios) or `/cancelar/<id>` (turnos). State-changing actions are POST-only.
- Routes read form fields directly via `request.form[...]` (no form library) and call `db.session.commit()` inline — there's no service layer. Validation helpers live as private `_verificar_*` functions inside the route module.
- `templates/` — Jinja2 templates per entity in matching subfolders (`clientes/`, `servicios/`, `turnos/`, `dashboard/`). Each entity uses one `form.html` for both create and edit (it checks whether the entity variable, e.g. `turno`, is defined; `turnos/form.html` also accepts `es_nuevo=True` when "Nuevo turno" re-renders with the submitted data after a validation error) and a `listado.html`. All extend `templates/base.html` and fill the `{% block contenido %}` block. Link with `url_for(...)`, not hardcoded paths.
- UI: Bootstrap 5.3 + Bootstrap Icons from CDN (with SRI hashes) and the Poppins font; the theme (light pinks, white, mint accent, minimalist) lives in `static/css/estilos.css` as CSS variables overriding Bootstrap's. Reusable pieces (page header, empty state, estado badges, POST buttons with confirmation, the form card via `{% call ui.tarjeta_formulario(...) %}`) are macros in `templates/macros.html`, imported as `ui`. Listados use `table.tabla-turnero.tabla-apilable`, which turns rows into cards on mobile using each `td`'s `data-label`. Jinja filters `moneda` (`$ 1.500,50`), `duracion` (`1 h 30 min`), `fecha_larga` (`jueves 17 de diciembre`) and `dia_corto` (`vie 18/12`) are defined in `app.py` (Spanish names are hardcoded lists, no locale dependency).
- Dashboard (`inicio` in `app.py`): today's agenda shows every non-cancelled turno of the day (marking finished / in-progress via `Turno.fecha_fin`, a property = `fecha_hora` + service duration); "Próximos días" starts tomorrow so it doesn't repeat today; "Ingreso estimado hoy" sums the service prices of today's non-cancelled turnos.
- Turnos listado filters (`listar` in `routes/turnos_routes.py`): query params `periodo` (`hoy` / `proximos` (default) / `pasados` / `todos`, see `PERIODOS` and `_filtrar_periodo`, which also sets the sort order) and `estado` (one of `ESTADOS` from `models/estados_turno.py`); invalid values fall back to the defaults. Each period tab shows its count for the selected estado. The cancel button posts a `volver` field (the current listado URL) so `cancelar` redirects back to the same filter; only paths starting with `/turnos/` are accepted, to avoid open redirects.
- Confirmation messages: every successful save/state change calls `flash(mensaje, categoria)` before redirecting, with category `"exito"` (create/edit/reactivate, mint) or `"aviso"` (deactivate/cancel, pink). `base.html` renders them as Bootstrap toasts that auto-hide after 5 s. Keep the wording gender-neutral (e.g. "Se desactivó a …"). Flash needs `SECRET_KEY`, read from the `SECRET_KEY` env var with a dev-only fallback in `app.py` — set the env var in production.
- `migrations/` — standard Alembic/Flask-Migrate setup; `migrations/versions/` holds the migration history and must stay in sync with the models.

## Domain rules

- Soft delete: `Cliente` and `Servicio` use an `activo` boolean instead of hard deletes. Inactive ones are excluded from the turno form dropdowns (except, when editing, the turno's current cliente/servicio, so the select doesn't silently switch it) and from dashboard counts, but still shown in their own listados. `Turno` has no `activo` — its lifecycle is tracked through `estado` (cancelling sets `Cancelado`).
- "Active" turnos (the ones that occupy their time slot) are those in `ESTADOS_ACTIVOS = (PENDIENTE, CONFIRMADO)`, defined once in `models/estados_turno.py` and imported by both the dashboard and the turno routes.
- Turno validations (`routes/turnos_routes.py`):
  - `_verificar_fecha_pasada`: no turnos in the past. On edit it only runs if `fecha_hora` changed, so existing past turnos can still be edited (e.g. marked `Realizado`).
  - `_verificar_superposicion`: each turno occupies `[fecha_hora, fecha_hora + servicio.duracion_minutos)` (minimum 1 minute). It rejects any active turno of the same servicio, or of the same cliente, whose range intersects the new one; back-to-back turnos (one ends exactly when the next starts) are allowed. Candidates are narrowed in SQL using the longest service duration, then checked exactly in Python. On edit it only runs when the new estado is active, and excludes the turno itself.
  - On validation failure the form is re-rendered with an `error` variable. In `editar` the submitted values go into a **transient** `Turno` (never added to the session) passed as `turno` to the template; the persisted turno is only modified after validation passes. Keep it that way — mutating the persisted object before validating risks autoflushing invalid data.
- `fecha_hora` comes from an `<input type="datetime-local">` and is parsed with the format `%Y-%m-%dT%H:%M`. All datetimes are naive local time (`datetime.now()`).
