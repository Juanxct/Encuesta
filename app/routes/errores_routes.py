"""
Routes — Errores (validation error / DLQ endpoints).

Exposes HTTP endpoints for inspecting and managing records that were
rejected by the validation pipeline and placed in the Dead-Letter Queue.

Tag: errores
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status

from app.core.decorators import log_request
from app.data.dlq import dead_letter_queue

logger = logging.getLogger("validator_lm")

router = APIRouter(
    prefix="/errores",
    tags=["errores"],
)


@router.get("/")
@log_request
async def listar_errores() -> list[dict[str, Any]]:
    """List all rejected records in the Dead-Letter Queue.

    Returns the complete contents of the DLQ.  When the queue is
    empty an empty list is returned (never HTTP 404).

    Each DLQ record has the shape::

        {
            "rejected_at": str,       # UTC ISO timestamp
            "errors":      list[str], # validation error messages
            "raw_payload": dict       # original submitted data
        }

    Returns:
        HTTP 200 with a JSON array of DLQ records.
    """
    return dead_letter_queue


@router.get("/{index}")
@log_request
async def obtener_error(index: int) -> dict[str, Any]:
    """Retrieve a single DLQ record by its zero-based index.

    Args:
        index: Zero-based position within the dead-letter queue.

    Returns:
        HTTP 200 with the matching DLQ record.

    Raises:
        HTTPException: 404 if the index is out of range.
    """
    if index < 0 or index >= len(dead_letter_queue):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Registro en índice {index} no existe en la DLQ",
        )
    return dead_letter_queue[index]


@router.delete("/{index}", status_code=status.HTTP_204_NO_CONTENT)
@log_request
async def eliminar_error(index: int) -> Response:
    """Remove a rejected record from the DLQ by its zero-based index.

    Once removed, the record is permanently discarded.  Remaining
    records shift down to fill the gap (list semantics).

    Args:
        index: Zero-based position within the dead-letter queue.

    Returns:
        HTTP 204 with no body on success.

    Raises:
        HTTPException: 404 if the index is out of range.
    """
    if index < 0 or index >= len(dead_letter_queue):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Registro en índice {index} no existe en la DLQ",
        )
    dead_letter_queue.pop(index)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
