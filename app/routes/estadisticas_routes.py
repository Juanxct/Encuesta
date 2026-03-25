"""
Routes — Estadísticas (statistics endpoints).

Exposes HTTP endpoints for retrieving aggregate statistics about
the validation pipeline (e.g., counts, rejection rates, distributions).

Tag: estadisticas
"""

from fastapi import APIRouter

router = APIRouter(
    prefix="/estadisticas",
    tags=["estadisticas"],
)

# TODO: Add endpoints for pipeline statistics (GET /resumen, GET /distribuciones, etc.)
