"""Unpublished HTTPS portal contract, excluded from the Telegram runtime.

Field lengths are pilot input bounds, not proof that an identity or account exists.
Use only inside the authenticated portal. Never return raw values in validation errors.
"""

import re

NUMERIC_FIELDS = {
    "phone_co": (10, 10),  # Domestic format, without +57
    "CC": (1, 20),
    "TI": (1, 20),
    "NIT": (1, 20),
    "verification_digit": (1, 1),
}


def input_attributes(field):
    """Use these attributes on both initial and confirmation inputs."""
    minimum, maximum = NUMERIC_FIELDS[field]
    return {
        "type": "text",
        "inputmode": "numeric",
        "pattern": f"[0-9]{{{minimum},{maximum}}}",
        "minlength": minimum,
        "maxlength": maximum,
        "autocomplete": "off",
    }


def validate_confirmation(field, value, repeated):
    """Validate on the server too. Retain leading zeros and never coerce numbers."""
    if field not in NUMERIC_FIELDS:
        raise ValueError("Campo no admitido.")
    if value is None and repeated is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(input_attributes(field)["pattern"], value):
        raise ValueError("Usa solo dígitos y revisa la longitud.")
    if not isinstance(repeated, str) or value != repeated:
        raise ValueError("Los datos no coinciden. Revisa ambos campos.")
    return value
