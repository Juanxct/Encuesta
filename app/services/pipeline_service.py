"""
Pipeline orchestration service.

Coordinates the four-stage validation pipeline in strict sequential
order. Each record must pass every stage before reaching storage:

  1. Ingesta       — receive and normalize raw data
  2. Validación    — enforce schema + domain rules
  3. Limpieza      — apply minor deterministic corrections
  4. Almacenamiento — persist the validated, clean record

If validation fails at stage 2, the record is routed to the
Dead-Letter Queue and the pipeline short-circuits.

This module is the ONLY entry point for data ingestion.  Nothing
outside ``run_pipeline`` should write to the store or the DLQ.
"""

import logging
from typing import Any

from app.modules.almacenamiento import almacenar_datos, registrar_rechazo
from app.modules.ingesta import recibir_datos
from app.modules.limpiador import limpiar_datos
from app.modules.validador import validar_datos

logger = logging.getLogger("validator_lm")


def run_pipeline(data: dict[str, Any]) -> dict[str, Any]:
    """Execute the full validation pipeline on a single data record.

    Stages executed in strict order:
      1. **Ingesta**        — ``recibir_datos(data)``
      2. **Validación**     — ``validar_datos(normalized)``
         - If invalid → ``registrar_rechazo(normalized, errors)``
         - Returns early with rejection result.
      3. **Limpieza**       — ``limpiar_datos(normalized)``
      4. **Almacenamiento** — ``almacenar_datos(cleaned)``

    Args:
        data: Raw input payload to process.

    Returns:
        A result dictionary containing:
          - ``status``: ``"accepted"`` or ``"rejected"``
          - ``errors``: list of error strings (empty on success)
          - ``data``:   the final processed record (on success) or
                        the rejection envelope (on failure)
    """
    logger.info("[PIPELINE] Starting...")

    # Step 1 — Ingesta
    normalized = recibir_datos(data)

    # Step 2 — Validación
    is_valid, errors = validar_datos(normalized)
    if not is_valid:
        rejected = registrar_rechazo(normalized, errors)
        logger.info("[PIPELINE] Result: rejected")
        return {"status": "rejected", "errors": errors, "data": rejected}

    # Step 3 — Limpieza
    cleaned = limpiar_datos(normalized)

    # Step 4 — Almacenamiento
    stored = almacenar_datos(cleaned)

    logger.info("[PIPELINE] Result: accepted")
    return {"status": "accepted", "errors": [], "data": stored}
