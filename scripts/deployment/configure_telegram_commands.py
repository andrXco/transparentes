#!/usr/bin/env python3
"""Preview by default. Apply Telegram menus for the deployed service's private tester IDs."""

import argparse
import re
import subprocess

import requests

if __package__:
    from .telegram_webhook import PROJECT, REGION, SERVICE, gcloud, secret
else:
    from telegram_webhook import PROJECT, REGION, SERVICE, gcloud, secret

PUBLIC = {
    "start": "Abrir el menú de Transparentes",
    "menu": "Ver opciones",
    "hogar": "Prueba para una persona o un hogar",
    "negocio": "Prueba para un negocio",
    "urgente": "Simular un reporte urgente",
    "estado": "Mi estado",
    "ayuda": "Cómo usar el piloto",
    "cancel": "Cancelar un borrador",
}
ADMIN = {
    "admin": "Panel de inteligencia territorial",
    "estadisticas": "Estadísticas por municipio",
    "impacto": "Impacto registrado",
    "pobreza": "Pobreza multidimensional histórica",
    "economia": "Unidades económicas",
    "danos": "Daños observados",
    "conectividad": "Internet en manzanas",
    "fuentes": "Fuentes disponibles",
    "historico": "Registro histórico de damnificados",
    "evaluaciones": "Revisar evaluaciones de prueba",
    "logout": "Cerrar acceso al panel",
}


def private_ids(value):
    if not value.strip():
        return set()
    parts = [s.strip() for s in value.split(",")]
    if not all(re.fullmatch(r"[1-9][0-9]{0,15}", s) and int(s) < 2**52 for s in parts):
        raise ValueError("Invalid private chat list")
    return {int(s) for s in parts}


def deployed_ids():
    # Project just the non-secret allowlist variable. Never read arbitrary environment values.
    value = gcloud(
        "run",
        "services",
        "describe",
        SERVICE,
        f"--project={PROJECT}",
        f"--region={REGION}",
        '--format=value(spec.template.spec.containers[0].env.filter("name=TELEGRAM_DEMO_ADMIN_IDS").extract(value).flatten())',
    )
    if not value.strip():
        raise ValueError("No deployment allowlist found")
    return private_ids(value)


def plan(admins, remove):
    if admins & remove:
        raise ValueError("Remove access in the service before removing the menu")
    if any(private_ids(str(i)) != {i} for i in admins | remove):
        raise ValueError("Only positive private IDs")
    calls = []
    for chat in [None, *sorted(admins)]:
        scope = {"type": "default"} if chat is None else {"type": "chat", "chat_id": chat}
        commands = PUBLIC if chat is None else {**ADMIN, **PUBLIC}
        calls.append(
            (
                "setMyCommands",
                {
                    "scope": scope,
                    "commands": [{"command": k, "description": v} for k, v in commands.items()],
                },
            )
        )
    for chat in sorted(remove):
        calls.append(("deleteMyCommands", {"scope": {"type": "chat", "chat_id": chat}}))
    calls.append(
        (
            "setMyDescription",
            {
                "description": "Practica un registro para personas, hogares o negocios con datos ficticios. Este piloto no tramita ayudas ni atiende emergencias."
            },
        )
    )
    calls.append(("setChatMenuButton", {"menu_button": {"type": "commands"}}))
    return calls


def apply(calls):
    token = secret("transparentes-telegram-token")
    if not token:
        raise ValueError("Missing token")
    for method, payload in calls:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{token}/{method}",
                json=payload,
                timeout=(5, 20),
                allow_redirects=False,
            )
            if r.status_code != 200 or r.json().get("result") is not True:
                raise ValueError()
        except (requests.RequestException, ValueError, AttributeError):
            raise SystemExit(
                f"Error en {method}. Revisa la configuración y vuelve a ejecutar."
            ) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--remove-chat", action="append", default=[], help="Previously authorized private chat"
    )
    args = parser.parse_args()
    try:
        admins = deployed_ids()
        calls = plan(admins, private_ids(",".join(args.remove_chat)))
        print(f"Chats privados autorizados · {len(admins)}. Comandos ciudadanos · {', '.join(PUBLIC)}.")
        if args.apply:
            apply(calls)
            print("Menús registrados.")
        else:
            print("Vista previa sin cambios.")
    except (ValueError, subprocess.SubprocessError, OSError):
        raise SystemExit(
            "No se pudo validar la lista de acceso o leer la configuración. No se muestran credenciales."
        ) from None


if __name__ == "__main__":
    main()
