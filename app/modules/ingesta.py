"""
Ingesta module — Stage 1 of the validation pipeline.

Responsible for receiving and normalizing raw incoming data before
it is forwarded to the validation stage.

Pipeline position:
  **Ingesta** → Validación → Limpieza → Almacenamiento
"""

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

logger = logging.getLogger("validator_lm")


def _strip_strings(obj: Any) -> Any:
    """Recursively strip whitespace from all string values.

    Traverses dicts and lists, applying ``str.strip()`` to every
    string leaf encountered.  Non-string, non-container values are
    returned unchanged.

    Args:
        obj: Any JSON-compatible structure (dict, list, or scalar).

    Returns:
        A new structure with all string leaves stripped.
    """
    if isinstance(obj, dict):
        return {k: _strip_strings(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strip_strings(item) for item in obj]
    if isinstance(obj, str):
        return obj.strip()
    return obj


def recibir_datos(raw_data: dict[str, Any]) -> dict[str, Any]:
    """Receive and normalize raw data for pipeline processing.

    This function acts as the entry gate of the pipeline.  It:
      1. Strips whitespace from every string value (recursively).
      2. Injects a unique ``_ingestion_id`` (UUID4).
      3. Injects an ``_ingested_at`` UTC ISO-8601 timestamp.

    No validation is performed here — that is the validator's job.

    Args:
        raw_data: The unprocessed input payload.

    Returns:
        A normalized, metadata-enriched dictionary ready for the
        validation stage.
    """
    normalized: dict[str, Any] = _strip_strings(raw_data)

    ingestion_id = str(uuid4())
    normalized["_ingestion_id"] = ingestion_id
    normalized["_ingested_at"] = datetime.now(timezone.utc).isoformat()

    logger.info(f"[INGESTA] Received record _ingestion_id={ingestion_id}")
    return normalized
