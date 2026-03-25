"""
Validator LM — Statistical Data Validation Pipeline API.

FastAPI entry point. Initializes the application and registers all
routers that expose the pipeline stages over HTTP.

Architecture overview:
  Ingesta → Validación → Limpieza → Almacenamiento

The confirmatory paradigm is enforced: every piece of data must pass
strict validation before it can be stored. The frontend layer is
intentionally deferred until the pipeline is fully implemented.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.logging import setup_logging
from app.modules.almacenamiento import registrar_rechazo
from app.routes.ingesta_routes import router as ingesta_router
from app.routes.encuestas_routes import router as encuestas_router
from app.routes.errores_routes import router as errores_router
from app.routes.estadisticas_routes import router as estadisticas_router

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = setup_logging()

# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "REST API for statistical data ingestion and validation. "
        "Follows a confirmatory paradigm: validation first, visualization later."
    ),
)

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Custom HTTP 422 handler.

    Captures Pydantic/FastAPI validation errors and returns a
    structured JSON response with field-level detail.
    Logs every failed ingestion attempt to console.
    """
    errors = []
    for error in exc.errors():
        loc = " -> ".join(str(l) for l in error["loc"] if l != "body")
        errors.append({
            "campo": loc,
            "mensaje": error["msg"],
            "valor_recibido": error.get("input", None),
        })

    # --- Register the rejection in the DLQ ---
    raw_payload = {}
    if exc.body is not None:
        if isinstance(exc.body, dict):
            raw_payload = exc.body
        elif isinstance(exc.body, (str, bytes)):
            import json
            try:
                raw_payload = json.loads(exc.body)
            except (json.JSONDecodeError, TypeError):
                raw_payload = {"_raw": str(exc.body)}
        else:
            raw_payload = {"_raw": str(exc.body)}

    error_messages = [
        f"campo '{e['campo']}': {e['mensaje']}" for e in errors
    ]
    registrar_rechazo(raw_payload, error_messages)

    logger.warning(
        f"[422] Validation failed on {request.method} "
        f"{request.url.path} — {len(errors)} error(s)"
    )

    return JSONResponse(
        status_code=422,
        content={
            "status": "rejected",
            "total_errores": len(errors),
            "errores": errors,
        },
    )


# ---------------------------------------------------------------------------
# Router registration
# ---------------------------------------------------------------------------
app.include_router(ingesta_router)
app.include_router(encuestas_router)
app.include_router(errores_router)
app.include_router(estadisticas_router)


# ---------------------------------------------------------------------------
# Root endpoint
# ---------------------------------------------------------------------------
@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    """Describe the validation pipeline concept.

    Returns a summary of the four-stage pipeline that every record
    must traverse before it is accepted into storage.
    """
    return {
        "sistema": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "pipeline": "Ingesta → Validación → Limpieza → Almacenamiento",
        "paradigma": "Confirmatorio — la validación precede a cualquier visualización",
    }


# ---------------------------------------------------------------------------
# Static files — frontend
# ---------------------------------------------------------------------------
app.mount("/frontend", StaticFiles(directory="frontend", html=True), name="frontend")
