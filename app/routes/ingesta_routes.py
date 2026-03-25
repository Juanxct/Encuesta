"""
Routes — Ingesta (data ingestion endpoints).

Exposes the HTTP entry point for submitting raw survey data into the
four-stage validation pipeline:
  Ingesta → Validación → Limpieza → Almacenamiento

Tag: ingesta
"""

import logging
from typing import Any

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.schemas.encuesta import EncuestaCompleta
from app.services.pipeline_service import run_pipeline

logger = logging.getLogger("validator_lm")

router = APIRouter(
    prefix="/ingesta",
    tags=["ingesta"],
)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def ingestar_encuesta(body: EncuestaCompleta) -> JSONResponse:
    """Submit a complete survey into the validation pipeline.

    **``async def`` vs ``def`` in FastAPI:**

    FastAPI runs on an ASGI server (Uvicorn) that uses a single-threaded
    event loop.  Endpoints declared with ``async def`` run directly on
    that event loop, yielding control back to it whenever they ``await``
    an I/O operation (network call, disk read, database query).  This
    allows the server to handle thousands of concurrent connections
    without spawning OS threads.

    Endpoints declared with plain ``def`` are automatically offloaded to
    a thread-pool executor so they don't block the event loop, but at
    the cost of one thread per concurrent request.

    **Why ``async`` is appropriate here:**

    An ingestion endpoint is I/O-bound by nature — downstream stages
    will eventually write to databases, publish to queues, or call
    external services.  Using ``async def`` ensures the event loop
    remains free while those operations complete, maximizing throughput
    under concurrent load.

    **ASGI ↔ FastAPI relationship:**

    FastAPI is built on Starlette, which implements the ASGI
    (Asynchronous Server Gateway Interface) specification.  ASGI is the
    successor to WSGI designed for async Python.  When Uvicorn receives
    an HTTP request it translates it into an ASGI scope and hands it to
    Starlette/FastAPI, which dispatches it to the matching ``async``
    route handler on the event loop.

    Args:
        body: A validated ``EncuestaCompleta`` payload (Pydantic
              performs structural validation before this handler runs).

    Returns:
        HTTP 201 with the pipeline result if accepted.
        HTTP 422 with the pipeline result if rejected by domain rules.
    """
    result: dict[str, Any] = run_pipeline(body.model_dump())

    logger.info(f"[POST /ingesta/] status={result['status']}")

    if result["status"] == "accepted":
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content=result,
        )

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=result,
    )
