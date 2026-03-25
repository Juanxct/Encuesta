"""
Limpiador module — Stage 3 of the validation pipeline.

Handles minor, deterministic corrections on data that has already
passed validation. Cleaning must be safe and non-destructive — it
should never mask a validation failure.

Pipeline position:
  Ingesta → Validación → **Limpieza** → Almacenamiento
"""

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("validator_lm")


def limpiar_datos(data: dict[str, Any]) -> dict[str, Any]:
    """Apply minor, deterministic corrections to validated data.

    Rules applied:
      1. ``encuestado.nombre`` → ``str.title()`` (capitalize each word).
      2. Any ``respuesta`` of tipo ``"texto"`` → strip leading/trailing
         whitespace.
      3. Inject ``_cleaned_at`` UTC ISO-8601 timestamp.

    No re-validation is performed after cleaning.

    Args:
        data: A validated data dictionary from the validation stage.

    Returns:
        A cleaned copy of the data, ready for the storage stage.
    """
    # Work on a shallow copy to avoid mutating the caller's dict
    cleaned: dict[str, Any] = {**data}

    # Rule 1 — Capitalize respondent name
    encuestado = cleaned.get("encuestado")
    if isinstance(encuestado, dict) and "nombre" in encuestado:
        cleaned["encuestado"] = {
            **encuestado,
            "nombre": encuestado["nombre"].title(),
        }

    # Rule 2 — Strip whitespace from free-text responses
    respuestas = cleaned.get("respuestas")
    if isinstance(respuestas, list):
        cleaned_respuestas: list[dict[str, Any]] = []
        for resp in respuestas:
            if isinstance(resp, dict) and resp.get("tipo") == "texto":
                cleaned_resp = {
                    **resp,
                    "respuesta": resp["respuesta"].strip()
                    if isinstance(resp.get("respuesta"), str)
                    else resp.get("respuesta"),
                }
                cleaned_respuestas.append(cleaned_resp)
            else:
                cleaned_respuestas.append(resp)
        cleaned["respuestas"] = cleaned_respuestas

    # Rule 3 — Timestamp
    cleaned["_cleaned_at"] = datetime.now(timezone.utc).isoformat()

    logger.info("[LIMPIADOR] Cleaned record")
    return cleaned
