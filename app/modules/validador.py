"""
Validador module — Stage 2 of the validation pipeline.

Enforces schema compliance and domain-level validation rules.
Acts as the strict gatekeeper: data that fails validation is
routed to the Dead-Letter Queue (DLQ) and never reaches storage.

Pipeline position:
  Ingesta → **Validación** → Limpieza → Almacenamiento
"""

import logging
from typing import Any

from pydantic import ValidationError

from app.schemas.encuesta import EncuestaCompleta

logger = logging.getLogger("validator_lm")


def validar_datos(data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate data against the EncuestaCompleta Pydantic schema.

    Attempts to instantiate ``EncuestaCompleta`` with the provided
    dictionary.  If instantiation succeeds, the data is structurally
    and semantically valid.  If a ``ValidationError`` is raised, each
    individual error is collected into a human-readable list.

    This function never raises — it always returns a result tuple.

    Args:
        data: The normalized data dictionary from the ingestion stage.

    Returns:
        A tuple ``(is_valid, errors)`` where ``is_valid`` is True when
        the record passes all checks, and ``errors`` is a list of
        human-readable error descriptions (empty when valid).
    """
    try:
        EncuestaCompleta(**data)
        logger.info("[VALIDADOR] Valid")
        return (True, [])
    except ValidationError as exc:
        errors: list[str] = []
        for err in exc.errors():
            loc = " -> ".join(str(part) for part in err["loc"])
            msg = err["msg"]
            errors.append(f"campo '{loc}': {msg}")
        logger.warning(f"[VALIDADOR] Invalid: {errors}")
        return (False, errors)
