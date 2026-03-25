"""
Almacenamiento module — Stage 4 of the validation pipeline.

Persists validated and cleaned data into the storage layer.
Only data that has successfully passed validation AND cleaning
is eligible to be stored.

Records that fail validation are routed to the Dead-Letter Queue
via ``registrar_rechazo``.

Pipeline position:
  Ingesta → Validación → Limpieza → **Almacenamiento**
"""

import logging
from datetime import datetime, timezone
from typing import Any

from app.data.dlq import dead_letter_queue
from app.data.store import validated_records

logger = logging.getLogger("validator_lm")


def almacenar_datos(data: dict[str, Any]) -> dict[str, Any]:
    """Store a validated and cleaned record in the data store.

    Assigns a sequential integer ID starting from 1, injects it
    into ``data["encuestado"]["id"]``, stamps the record with
    ``_stored_at``, and appends it to the validated-records store.

    Args:
        data: A cleaned data dictionary that has passed all prior stages.

    Returns:
        The stored dictionary, enriched with ``id`` and ``_stored_at``.
    """
    record_id = len(validated_records) + 1

    # Inject sequential ID into the encuestado sub-dict
    encuestado = data.get("encuestado")
    if isinstance(encuestado, dict):
        encuestado["id"] = record_id

    data["_stored_at"] = datetime.now(timezone.utc).isoformat()

    validated_records.append(data)

    logger.info(f"[ALMACENAMIENTO] Stored record id={record_id}")
    return data


def registrar_rechazo(data: dict[str, Any], errores: list[str]) -> dict[str, Any]:
    """Record a rejected entry in the Dead-Letter Queue.

    Wraps the original payload and its validation errors into a
    rejection envelope that preserves full context for triage.

    Args:
        data: The data dictionary that failed validation.
        errores: List of validation error descriptions.

    Returns:
        The rejection envelope dictionary that was appended to the DLQ.
    """
    envelope: dict[str, Any] = {
        "rejected_at": datetime.now(timezone.utc).isoformat(),
        "errors": errores,
        "raw_payload": data,
    }

    dead_letter_queue.append(envelope)

    logger.warning(f"[DLQ] Rejected record. Errors: {errores}")
    return envelope
