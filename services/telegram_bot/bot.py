"""Synthetic pilot only. Operational intake is deliberately unavailable."""

import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import requests
from fastapi import FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool

if __package__:
    from . import formatters as ui
    from . import pilot
    from .consultas import CITIES, SOURCES, TerritorialReader, valid_block
else:
    import formatters as ui
    import pilot
    from consultas import CITIES, SOURCES, TerritorialReader, valid_block


class OperationalAdapter:
    """Uses the existing synthetic case API. Never translates household data into a Claim."""

    def __init__(self, base_url, bearer):
        if not base_url.startswith("https://"):
            raise ValueError("Operational URL must be HTTPS")
        self.url, self.bearer = base_url.rstrip("/"), bearer

    def submit_synthetic_claim(self, claim, submission_id):
        if not claim.get("subject", "").startswith("SIM-") or not self.bearer:
            raise ValueError("Synthetic subject and existing operator credential required")
        r = requests.post(
            self.url + "/api/v1/cases",
            json=claim,
            timeout=(5, 20),
            headers={
                "Authorization": "Bearer " + self.bearer,
                "Idempotency-Key": str(uuid5(NAMESPACE_URL, submission_id)),
            },
        )
        r.raise_for_status()
        return r.json()


def assess(answers):
    applicable = pilot.fields(answers)[1:] if answers.get("kind") in pilot.KINDS else ()
    present = sum(answers.get(k) not in (None, "omitir") for k in applicable)
    return {
        "self_reported_need": answers.get("need"),
        "evidence_completeness": None,
        "form_completeness": present / len(applicable) if applicable else None,
        "territorial_context": None,
        "eligibility_score": None,
        "policy_version": None,
        "review_status": "pending",
        "missing_fields": [k for k in applicable if answers.get(k) in (None, "omitir")],
    }


COMMANDS = {
    "/impacto": "impacto",
    "/historico": "historico",
    "/negocios": "economia",
    "/economia": "economia",
    "/economía": "economia",
    "/pobreza": "pobreza",
    "/danos": "danos",
    "/daños": "danos",
    "/conectividad": "conectividad",
    "/fuentes": "fuentes",
}


def navigation(text, callback):
    """Translate only known commands and callback payloads into a fixed action."""
    if callback:
        parts = text.split(":")
        if text in ("panel", "reviews"):
            return (text,)
        if len(parts) == 2 and parts[0] == "review" and len(parts[1]) == 16:
            return tuple(parts)
        if len(parts) == 2 and parts[0] == "choose" and parts[1] in ui.TOPICS:
            return tuple(parts)
        if text == "cities":
            return ("cities",)
        if len(parts) == 2 and parts[0] == "city" and parts[1] in CITIES:
            return tuple(parts)
        if len(parts) == 3 and parts[0] == "q" and parts[1] in CITIES and parts[2] in ui.TOPICS:
            return tuple(parts)
        return None
    words = text.casefold().split()
    if not words:
        return None
    if words[0] == "/admin":
        return ("panel",)
    if words[0] == "/evaluaciones":
        return ("reviews",)
    if words[0] == "/estadisticas":
        return ("cities",)
    topic = COMMANDS.get(words[0])
    if not topic:
        return None
    if len(words) == 1:
        return ("choose", topic)
    code = next((k for k, n in CITIES.items() if words[1] in (k, n.casefold())), None)
    if not code or (len(words) > 2 and (topic != "conectividad" or len(words) != 3)):
        return ("invalid",)
    return ("q", code, topic, *words[2:])


def query_message(reader, code, topic, block=""):
    heading = f"<b>{ui.TOPICS[topic]} · {CITIES[code]}</b>\n"
    if topic in ("danos", "conectividad") and code != "66001":
        return heading + "Esta capa solo está disponible para Pereira."
    if topic == "conectividad" and not valid_block(code, block):
        return heading + (
            "No hay un porcentaje municipal disponible. Para consultar una manzana censal, "
            "usa su código público de 22 dígitos como en este ejemplo.\n\n"
            "<code>/conectividad Pereira 6600110000000011510341</code>\n\nNo envíes una dirección ni tu ubicación."
        )
    if reader is None:
        return heading + "Consulta no disponible. Falta configurar el lector autorizado."
    try:
        if topic == "fuentes":
            sources = reader.sources(code)
            try:
                layers = reader.layers(code) if code == "66001" else []
            except (requests.RequestException, ValueError, KeyError, TypeError):
                return ui.format_sources(code, sources, []) + "\nCatálogo de Copernicus no disponible."
            return ui.format_sources(code, sources, layers)
        if topic == "conectividad":
            rows = reader.connectivity(code, block)
        elif topic == "danos":
            rows = reader.damage(code)
        else:
            rows = reader.query(SOURCES[topic], code)
        return ui.poverty(code, rows) if topic == "pobreza" else ui.format_metrics(code, topic, rows)
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status == 409:
            return (
                heading
                + "Hay varias versiones de la fuente. Consulta Fuentes para revisar los periodos disponibles."
            )
        if status in (404, 422):
            return heading + "La fuente, el indicador o la zona solicitada no está disponible."
        return heading + "Consulta temporalmente no disponible. Inténtalo más tarde."
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return heading + "Consulta temporalmente no disponible. Inténtalo más tarde."


def acknowledge(callback_id):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if token:
        try:
            requests.post(
                "https://api.telegram.org/bot" + token + "/answerCallbackQuery",
                json={"callback_query_id": callback_id},
                timeout=(2, 2),
                allow_redirects=False,
            )
        except requests.RequestException:
            # A failed spinner dismissal must not roll back or replay the user's action.
            pass


def authorized(conn, actor):
    allowed = {
        x.strip() for x in os.getenv("TELEGRAM_DEMO_ADMIN_IDS", "").split(",") if x.strip().isdigit()
    }
    return (
        actor in allowed and not conn.execute("SELECT 1 FROM revoked WHERE actor=?", (actor,)).fetchone()
    )


def citizen(conn, actor, answers, step, status, text, callback):
    action = (
        text
        if callback
        else {
            "/start": "home",
            "/menu": "home",
            "/estado": "status",
            "/ayuda": "help",
            "/help": "help",
            "/evaluacion": "mine",
        }.get(text)
    )
    if action == "home":
        return "<b>Transparentes</b>\n¿Qué quieres hacer hoy?", ui.home()
    if action == "help":
        return (
            "<b>¿Cómo funciona?</b>\nElige una opción y sigue los pasos. Puedes volver atrás, omitir datos opcionales y revisar antes de confirmar. "
            "En Mi estado puedes retomar el borrador. Usa /cancel para descartarlo.\n\n"
            "Solo ensayamos con datos ficticios. No tramitamos ayudas ni atendemos emergencias. Nunca envíes contraseñas, documentos ni datos de pago."
        ), ui.home()
    if action == "mine":
        return pilot.evaluation(conn, actor), [[ui.button("Volver al menú", "home")]]
    if callback and action.startswith("own:"):
        return pilot.evaluation(conn, actor, action[4:]), [[ui.button("Mi estado", "status")]]
    if action == "status":
        buttons = []
        if status == "draft" and answers.get("version") == pilot.VERSION:
            message = "Tienes un formulario sin terminar."
            buttons.append(
                [
                    ui.button("Retomar", "resume"),
                    ui.button("Cancelar borrador", f"f:{answers['_turn']}:cancelar"),
                ]
            )
        elif status == "draft":
            message = "Tu borrador anterior usa otro formulario. Inicia una nueva prueba desde el menú."
        else:
            message = "No tienes borradores pendientes."
        history = conn.execute(
            "SELECT ref FROM pilot_evaluations WHERE actor=? ORDER BY rowid DESC LIMIT 5", (actor,)
        ).fetchall()
        if history:
            message += "\nTu última prueba está confirmada. No hay una solicitud real en trámite."
            for i, (ref,) in enumerate(history):
                label = "Ver mi última evaluación" if i == 0 else "Prueba anterior · " + ref[:8]
                buttons.append([ui.button(label, "own:" + ref)])
        buttons.append([ui.button("Volver al menú", "home")])
        return "<b>Mi estado</b>\n" + message, buttons
    if (
        not callback
        and text.startswith("/")
        and text not in ("/hogar", "/negocio", "/urgente", "/cancel", "/atras", "/editar")
    ):
        return "No reconozco ese comando. Elige una opción o escribe /ayuda.", ui.home()
    return pilot.transition(conn, actor, answers, step, status, text, callback)


def admin_page(conn, actor, nav, result):
    if nav[0] == "q":
        return result, ui.topics(nav[1])
    if nav[0] == "panel":
        return (
            "<b>Inteligencia territorial</b>\nElige un tema o consulta los datos por municipio.",
            ui.panel(),
        )
    if nav[0] == "city":
        return f"<b>{CITIES[nav[1]]}</b>\n¿Qué quieres consultar?", ui.topics(nav[1])
    if nav[0] == "choose":
        return f"<b>{ui.TOPICS[nav[1]]}</b>\nSelecciona un municipio.", ui.choose_city(nav[1])
    if nav[0] == "reviews":
        records = conn.execute(
            "SELECT ref FROM pilot_evaluations ORDER BY rowid DESC LIMIT 5"
        ).fetchall()
        buttons = [[ui.button("Prueba " + ref, "review:" + ref)] for (ref,) in records]
        message = (
            "Selecciona una de las últimas cinco simulaciones."
            if records
            else "Aún no hay evaluaciones de prueba."
        )
        return message, buttons + [[ui.button("Panel", "panel")]]
    if nav[0] == "review":
        return pilot.evaluation(conn, actor, nav[1], admin=True), [
            [ui.button("Volver a evaluaciones", "reviews")]
        ]
    if nav[0] == "invalid":
        return "Consulta no disponible. Elige uno de los municipios del piloto.", ui.cities()
    return "<b>Estadísticas territoriales</b>\nSelecciona un municipio.", ui.cities()


def process(db, reader, uid, actor, digest, text, callback, attachment):
    nav = None if attachment else navigation(text, callback)
    denied = "Consulta no autorizada. Este panel está reservado al equipo del piloto."
    result = denied
    with closing(sqlite3.connect(db, timeout=10)) as conn:

        def check_request():
            prior = conn.execute("SELECT actor,digest,reply FROM inbox WHERE id=?", (uid,)).fetchone()
            if prior:
                if prior[:2] != (actor, digest):
                    raise HTTPException(409, "Update conflict")
                if nav and not authorized(conn, actor):
                    return {"method": "sendMessage", "chat_id": int(actor), "text": denied}
                return json.loads(prior[2])
            count = conn.execute(
                "SELECT count(*) FROM inbox WHERE actor=? AND at>?", (actor, int(time.time()) - 60)
            ).fetchone()[0]
            # Reserve a few extra actions for long questionnaires and their confirmation.
            limit = (
                40
                if (callback and text.startswith("f:"))
                or (callback and text.startswith("own:"))
                or text
                in (
                    "/start",
                    "/menu",
                    "home",
                    "/estado",
                    "/cancel",
                    "/logout",
                    "status",
                    "mine",
                    "logout",
                )
                else 20
            )
            if count >= limit:
                raise HTTPException(429, "Try later", headers={"Retry-After": "60"})

        if nav and nav[0] == "q":
            # Keep slow network reads outside the SQLite write transaction.
            if cached := check_request():
                return cached
            result = query_message(reader, *nav[1:]) if authorized(conn, actor) else denied
        conn.execute("BEGIN IMMEDIATE")
        if cached := check_request():
            return cached
        record = conn.execute(
            "SELECT answers,step,status FROM drafts WHERE actor=?", (actor,)
        ).fetchone()
        answers, step, status = (
            (json.loads(record[0]), record[1], record[2]) if record else ({}, 0, "new")
        )
        keys = []
        if attachment:
            reply = "No descargamos documentos ni ubicación. Usa atención asistida o el portal seguro. Piloto sólo sintético."
        elif nav:
            if authorized(conn, actor):
                reply, keys = admin_page(conn, actor, nav, result)
            else:
                reply = denied
        elif (not callback and text == "/logout") or (callback and text == "logout"):
            if authorized(conn, actor):
                conn.execute("INSERT OR IGNORE INTO revoked VALUES(?)", (actor,))
                reply = "Sesión cerrada. Se revocó el acceso al panel en este piloto."
                keys = ui.home()
            else:
                reply = denied
        elif not callback and text in ("/pendientes", "/reporte", "/beneficiarios"):
            reply = "Consulta no disponible. Este piloto no permite consultar beneficiarios reales."
        else:
            reply, keys = citizen(conn, actor, answers, step, status, text, callback)
        response = {
            "method": "sendMessage",
            "chat_id": int(actor),
            "text": reply,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        }
        if keys:
            response["reply_markup"] = {"inline_keyboard": keys}
        conn.execute(
            "INSERT INTO inbox VALUES(?,?,?,?,?)",
            (uid, actor, int(time.time()), digest, json.dumps(response)),
        )
        conn.commit()
        return response


def create_app(database=None, secret=None, demo=None, aggregate_reader=None):
    app = FastAPI(title="Transparentes Telegram synthetic pilot")
    db = database or os.getenv("TELEGRAM_STATE_PATH", "")
    key = secret if secret is not None else os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    enabled = demo if demo is not None else os.getenv("TELEGRAM_SYNTHETIC_DEMO") == "true"
    if enabled and not db:
        raise ValueError("Explicit persistent state path required for synthetic pilot")
    if enabled:
        Path(db).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(db)) as conn:
            conn.executescript("""CREATE TABLE IF NOT EXISTS inbox(id INTEGER PRIMARY KEY, actor TEXT, at INTEGER, digest TEXT, reply TEXT);
            CREATE TABLE IF NOT EXISTS revoked(actor TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS pilot_evaluations(
                ref TEXT PRIMARY KEY, actor TEXT NOT NULL, answers TEXT NOT NULL, assessment TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS drafts(actor TEXT PRIMARY KEY, answers TEXT, step INTEGER, status TEXT);
            """)

    @app.get("/health/live")
    def live():
        return {"status": "ok", "mode": "synthetic_only" if enabled else "intake_disabled"}

    @app.post("/telegram/webhook")
    async def webhook(request: Request):
        supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not key or not secrets.compare_digest(supplied.encode(), key.encode()):
            raise HTTPException(403, "Invalid webhook secret")
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "Expected JSON")
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 16384:
                raise HTTPException(413, "Update too large")
        if not enabled:
            raise HTTPException(503, "Intake disabled pending operational persistence and authorization")
        try:
            update = json.loads(body)
            uid = update["update_id"]
            callback = "callback_query" in update
            if callback == ("message" in update) or type(uid) is not int or not 0 <= uid < 2**63:
                raise ValueError()
            if callback:
                query = update["callback_query"]
                message, sender, text = query["message"], query["from"], query["data"]
                if not isinstance(query["id"], str) or not query["id"]:
                    raise ValueError()
            else:
                message = update["message"]
                sender, text = message["from"], message.get("text", "")
            chat = message["chat"]
            if (
                type(sender["id"]) is not int
                or type(chat["id"]) is not int
                or sender["id"] <= 0
                or sender["id"] != chat["id"]
                or chat["type"] != "private"
                or not isinstance(text, str)
                or (callback and not 1 <= len(text.encode()) <= 64)
            ):
                raise ValueError()
            actor = str(sender["id"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Expected a private message or callback") from None
        if callback:
            await run_in_threadpool(acknowledge, query["id"])
        attachment = any(
            k in message for k in ("photo", "document", "location", "contact", "video", "voice")
        )
        return await run_in_threadpool(
            process,
            db,
            aggregate_reader,
            uid,
            actor,
            hashlib.sha256(body).hexdigest(),
            text,
            callback,
            attachment,
        )

    return app


app = create_app(
    aggregate_reader=TerritorialReader(os.environ["MAP_API_URL"]) if os.getenv("MAP_API_URL") else None
)
