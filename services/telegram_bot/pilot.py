"""Versioned synthetic drafts with closed answers and bounded numeric inputs."""

import json
import re
import secrets
from datetime import UTC, datetime
from uuid import uuid4

if __package__:
    from . import formatters as ui
    from .assessment import amount, summarize_case_assessment
else:
    import formatters as ui
    from assessment import amount, summarize_case_assessment

VERSION = "piloto/2"
KINDS = {"hogar": "Persona u hogar", "negocio": "Negocio", "urgente": "Reporte urgente"}
# Values are identifiers, never free text. Numeric fields are validated separately.
SKIP = {"omitir": "Prefiero omitir"}
MONEY = {"0": "$0", "100": "$100.000", "500": "$500.000", "1000": "$1.000.000", **SKIP}
FIELDS = {
    "consent": (
        "Consentimiento",
        "¿Aceptas guardar respuestas ficticias para probar este recorrido?",
        {"acepto": "Acepto", "declino": "No acepto"},
    ),
    "city": ("Municipio", "¿Dónde ocurre la situación del ejemplo?", {**ui.CITIES, **SKIP}),
    "area": ("Zona", "¿En qué zona?", {"urbana": "Urbana", "rural": "Rural", **SKIP}),
    "composition": (
        "Hogar",
        "¿A quién representa este ejemplo?",
        {
            "individual": "Una persona",
            "familia": "Varias personas",
            "sin_vivienda": "Persona sin vivienda estable",
            **SKIP,
        },
    ),
    "members": (
        "Personas",
        "¿Cuántas personas integran el hogar, incluyéndote?",
        {"2": "2", "3": "3", "4": "4", **SKIP},
    ),
    "dependents": (
        "Dependientes",
        "¿Cuántas personas del hogar dependen de tus ingresos o cuidados?",
        {"0": "Ninguna", "1": "1", "2": "2", **SKIP},
    ),
    "support": (
        "Apoyo adicional",
        "¿Qué apoyo facilitaría recibir atención?",
        {
            "movilidad": "Traslado",
            "acompanamiento": "Acompañamiento",
            "presencial": "Atención presencial",
            "ninguno": "Ninguno",
            **SKIP,
        },
    ),
    "activity": (
        "Actividad económica",
        "¿Cuál es la actividad principal?",
        {
            "venta": "Comercio",
            "comida": "Alimentos",
            "servicios": "Servicios",
            "otra": "Otra",
            "ninguna": "Sin actividad",
            **SKIP,
        },
    ),
    "workers": (
        "Trabajadores",
        "¿Cuántas personas trabajan en el negocio, incluyéndote si corresponde?",
        {"0": "0", "1": "1", "2": "2", "5": "5", **SKIP},
    ),
    "operation": (
        "Funcionamiento",
        "¿Cómo funciona el negocio ahora?",
        {"abierto": "Abierto", "parcial": "Parcialmente", "cerrado": "Cerrado", **SKIP},
    ),
    "verification": (
        "Soportes",
        "¿Podrías verificar el negocio más adelante en un portal seguro? No envíes documentos aquí.",
        {
            "available": "Sí, tengo soportes",
            "assisted": "Necesito apoyo",
            "none": "No tengo soportes",
            **SKIP,
        },
    ),
    "before": (
        "Ingreso mensual anterior",
        "¿Cuál era el ingreso mensual antes de la afectación?",
        MONEY,
    ),
    "after": ("Ingreso mensual actual", "¿Cuál es el ingreso mensual ahora?", MONEY),
    "damage": (
        "Afectación",
        "¿Qué se vio afectado principalmente?",
        {
            "vivienda": "Vivienda",
            "ingreso": "Ingresos",
            "inventario": "Inventario",
            "equipo": "Herramientas",
            "otro": "Otro",
            **SKIP,
        },
    ),
    "need": (
        "Necesidad principal",
        "¿Qué hace más falta en este momento?",
        {
            "alimentos": "Alimentos",
            "alojamiento": "Alojamiento",
            "servicios": "Servicios básicos",
            "cuidado": "Cuidados",
            "actividad": "Retomar el trabajo",
            "otro": "Otro",
        },
    ),
    "essential_cost": ("Gastos urgentes", "¿Cuánto costaría cubrir las necesidades inmediatas?", MONEY),
    "recovery_cost": (
        "Recuperación",
        "¿Qué costo adicional tendría reponer lo perdido? Excluye lo que ya anotaste.",
        MONEY,
    ),
    "received": (
        "Ayuda recibida",
        "¿Cuánto has recibido ya para estos mismos gastos? Elige $0 si no recibiste ayuda.",
        MONEY,
    ),
    "requested": ("Monto solicitado", "¿Cuánto pedirías en este ejemplo?", MONEY),
    "payment": (
        "Medio de pago",
        "¿Qué forma de entrega podrías usar? Solo elige una opción.",
        {
            "digital": "Cuenta o billetera",
            "efectivo": "Efectivo",
            "especie": "En especie",
            "ninguno": "Sin medio de pago",
            **SKIP,
        },
    ),
}
COMMON = ("consent", "city", "area")
FINISH = (
    "before",
    "after",
    "damage",
    "need",
    "essential_cost",
    "recovery_cost",
    "received",
    "requested",
    "payment",
)
FORMS = {
    "hogar": COMMON + ("composition", "members", "dependents", "support", "activity") + FINISH,
    "negocio": COMMON + ("activity", "workers", "operation", "verification") + FINISH,
    "urgente": COMMON
    + ("need", "damage", "support", "essential_cost", "received", "requested", "payment"),
}
COUNTS = {"members": (2, 99), "dependents": (0, 98), "workers": (0, 999)}


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def fields(answers):
    keys = FORMS[answers["kind"]]
    if answers.get("composition") == "individual":
        return tuple(k for k in keys if k not in ("members", "dependents"))
    return keys


def bounds(field, answers):
    lo, hi = COUNTS[field]
    if field == "dependents" and type(answers.get("members")) is int:
        hi = min(hi, answers["members"] - 1)
    return lo, hi


def parse(field, text, answers):
    options = FIELDS[field][2]
    if text == "omitir" and text in options:
        return None
    if options is MONEY:
        if not re.fullmatch(r"0|[1-9][0-9]{0,5}", text):
            raise ValueError(
                "Escribe de 0 a 999999 en miles de pesos, sin signos, letras ni separadores."
            )
        return amount(int(text) * 1000)
    if field in COUNTS:
        lo, hi = bounds(field, answers)
        if not re.fullmatch(r"0|[1-9][0-9]{0,2}", text) or not lo <= int(text) <= hi:
            raise ValueError(f"Escribe un número entero entre {lo} y {hi}.")
        return int(text)
    if text not in options:
        raise ValueError("Elige una de las opciones del paso actual.")
    return text


def money(value):
    return "Sin dato" if value is None else "$" + ui.number(value)


def display(field, value):
    if value is None:
        return "Sin dato"
    if FIELDS[field][2] is MONEY:
        return money(value)
    if field in COUNTS:
        return str(value)
    return FIELDS[field][2][value]


def page(a, step):
    keys = fields(a)

    def action(label, value):
        return ui.button(label, f"f:{a['_turn']}:{value}")

    if step == len(keys):
        lines = ["<b>Revisa los datos de la prueba</b>", KINDS[a["kind"]], ""]
        for k in keys[1:]:
            lines.append(f"{FIELDS[k][0]} · {ui.safe(display(k, a[k]))}")
        lines.append(
            "\nAl confirmar solo guardas una simulación. No se solicita ayuda ni se envía una alerta."
        )
        text = "\n".join(lines)
        keyboard = [[action("Confirmar prueba", "confirmar"), action("Editar", "editar")]]
    else:
        field = keys[step]
        label, question, options = FIELDS[field]
        text = f"<b>{KINDS[a['kind']]} · Paso {step + 1} de {len(keys)}</b>\n\n{question}"
        if step == 0:
            text = (
                "<b>Solo es una prueba.</b> Usa datos ficticios. No se solicita ayuda ni se envían alertas. No compartas documentos, teléfonos ni datos bancarios.\n\n"
                + text
            )
            if a["kind"] == "urgente":
                text = (
                    "Si estás en peligro, contacta ahora a los servicios locales de emergencia. Este chat no moviliza ayuda.\n\n"
                    + text
                )
        if options is MONEY:
            text += "\n\nElige un valor o escribe miles de pesos sin puntos. Por ejemplo, escribe <b>250</b> para $250.000."
        if field in COUNTS:
            lo, hi = bounds(field, a)
            text += f"\nElige una opción o escribe de {lo} a {hi}."
            options = {k: v for k, v in options.items() if k == "omitir" or lo <= int(k) <= hi}
        choices = [action(v, k) for k, v in options.items()]
        keyboard = [choices[i : i + 2] for i in range(0, len(choices), 2)]
    keyboard.append(([action("Atrás", "atras")] if step else []) + [action("Cancelar", "cancelar")])
    return text, keyboard


def summary(ref, assessment):
    return "\n".join(
        [
            "<b>Evaluación de prueba</b>",
            f"Referencia · <code>{ui.safe(ref)}</code>",
            "Fecha · " + ui.date_label(assessment["assessed_at"]),
            "Necesidad · " + display("need", assessment["need"]),
            "Gastos declarados · " + money(assessment["declared_needs"]),
            "Ayuda recibida · " + money(assessment["received"]),
            "Monto solicitado · " + money(assessment["requested"]),
            "Brecha declarada · " + money(assessment["unmet_need"]),
            "Formulario completado · " + ui.number(assessment["form_completeness"] * 100) + " %",
            *assessment["reasons"],
            "\nSin recomendación, aprobación ni desembolso. Esta simulación no tramita asistencia.",
        ]
    )


def evaluation(conn, actor, ref="", admin=False):
    if ref:
        row = conn.execute(
            "SELECT ref,assessment FROM pilot_evaluations WHERE ref=? AND (actor=? OR ?)",
            (ref, actor, int(admin)),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT ref,assessment FROM pilot_evaluations WHERE actor=? ORDER BY rowid DESC LIMIT 1",
            (actor,),
        ).fetchone()
    if not row:
        return "No hay una evaluación de prueba disponible para ti."
    return summary(row[0], json.loads(row[1]))


def transition(conn, actor, a, step, status, text, callback):
    if not callback and text in ("/hogar", "/negocio", "/urgente"):
        text = "new:" + text[1:]
        callback = True
    active = status == "draft" and a.get("version") == VERSION
    if callback and text.startswith("new:") and text[4:] in KINDS:
        if active and a["kind"] != text[4:]:
            return "Ya tienes un borrador. Puedes retomarlo o cancelarlo antes de iniciar otro.", [
                [
                    ui.button("Retomar", "resume"),
                    ui.button("Cancelar borrador", f"f:{a['_turn']}:cancelar"),
                ]
            ]
        if not active:
            a, step, status = {"kind": text[4:], "version": VERSION}, 0, "draft"
    elif not callback and text == "/cancel" and status == "draft":
        status = "cancelled"
    elif not active:
        return "Para comenzar, elige una opción.", ui.home()
    elif callback and text == "resume":
        pass
    else:
        keys = fields(a)
        if callback:
            prefix = f"f:{a['_turn']}:"
            if not text.startswith(prefix):
                prompt, buttons = page(a, step)
                return "Usa las opciones del paso actual.\n\n" + prompt, buttons
            value = text[len(prefix) :]
        else:
            value = {"/editar": "editar", "/atras": "atras"}.get(text, text)
        if value == "cancelar" or (step == 0 and value == "declino"):
            status = "cancelled"
        elif value in ("editar", "atras") and step:
            step = 1 if value == "editar" else step - 1
            for field in keys[step:]:
                a.pop(field, None)
            if step == 0:
                a.pop("consent_at", None)
        elif step == len(keys) and value == "confirmar":
            ref = uuid4().hex[:16]
            result = summarize_case_assessment(a, keys[1:], as_of=now())
            stored = {k: v for k, v in a.items() if k != "_turn"}
            conn.execute(
                "INSERT INTO pilot_evaluations(ref,actor,answers,assessment) VALUES(?,?,?,?)",
                (ref, actor, json.dumps(stored), json.dumps(result)),
            )
            conn.execute("DELETE FROM drafts WHERE actor=?", (actor,))
            return "<b>Prueba confirmada</b>\n" + summary(ref, result), [
                [ui.button("Volver al menú", "home")]
            ]
        elif step < len(keys):
            field = keys[step]
            try:
                a[field] = parse(field, value, a)
            except ValueError as exc:
                prompt, buttons = page(a, step)
                return str(exc) + "\n\n" + prompt, buttons
            if field == "consent":
                a["consent_at"] = now()
            step += 1
        else:
            return page(a, step)
    if status == "cancelled":
        conn.execute("DELETE FROM drafts WHERE actor=?", (actor,))
        return "Borrador cancelado.", ui.home()
    a["_turn"] = secrets.token_hex(6)
    conn.execute("INSERT OR REPLACE INTO drafts VALUES(?,?,?,?)", (actor, json.dumps(a), step, status))
    return page(a, step)
