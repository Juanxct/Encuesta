"""
Routes — Encuestas (survey management endpoints).

Exposes HTTP endpoints for listing, retrieving, updating, deleting,
and computing statistics over surveys that have been processed through
the validation pipeline.

Tag: encuestas
"""

import csv
import io
import logging
from collections import Counter
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import JSONResponse, StreamingResponse

from app.data.dlq import dead_letter_queue
from app.data.store import validated_records
from app.schemas.encuesta import EncuestaCompleta
from app.services.pipeline_service import run_pipeline

logger = logging.getLogger("validator_lm")

router = APIRouter(
    prefix="/encuestas",
    tags=["encuestas"],
)


# -----------------------------------------------------------------
# IMPORTANT: /estadisticas/ MUST be defined BEFORE /{encuesta_id}
# so FastAPI does not interpret "estadisticas" as a path parameter.
# -----------------------------------------------------------------


@router.get("/estadisticas/")
async def obtener_estadisticas() -> dict[str, Any]:
    """Return a statistical summary of all validated records.

    Computes aggregate metrics over the current in-memory store:
      - Total accepted surveys
      - Average respondent age (``None`` when store is empty)
      - Stratum distribution (counts per stratum 1–6)
      - Department distribution (counts per department)
      - Total rejected records sitting in the DLQ

    Returns:
        HTTP 200 with the statistics dictionary.
    """
    total = len(validated_records)

    # Average age — guard against empty store (division by zero)
    if total > 0:
        sum_edad = sum(
            r["encuestado"]["edad"]
            for r in validated_records
            if isinstance(r.get("encuestado"), dict)
        )
        promedio_edad: float | None = round(sum_edad / total, 2)
    else:
        promedio_edad = None

    # Stratum distribution (fixed keys 1–6)
    estrato_counter: Counter[int] = Counter()
    for r in validated_records:
        enc = r.get("encuestado")
        if isinstance(enc, dict):
            estrato_counter[enc.get("estrato", 0)] += 1
    distribucion_estrato = {str(i): estrato_counter.get(i, 0) for i in range(1, 7)}

    # Department distribution
    dept_counter: Counter[str] = Counter()
    for r in validated_records:
        enc = r.get("encuestado")
        if isinstance(enc, dict) and "departamento" in enc:
            dept_counter[enc["departamento"]] += 1
    distribucion_departamento = dict(dept_counter)

    return {
        "total_encuestas": total,
        "promedio_edad": promedio_edad,
        "distribucion_estrato": distribucion_estrato,
        "distribucion_departamento": distribucion_departamento,
        "total_rechazados": len(dead_letter_queue),
    }


@router.get("/")
async def listar_encuestas() -> list[dict[str, Any]]:
    """List all validated survey records.

    Returns the full contents of the in-memory validated-records
    store.  When the store is empty an empty list is returned
    (never HTTP 404).

    Returns:
        HTTP 200 with a JSON array of survey records.
    """
    return validated_records


# -----------------------------------------------------------------
# IMPORTANT: /exportar/ MUST be defined BEFORE /{encuesta_id}
# so FastAPI does not interpret "exportar" as a path parameter.
# -----------------------------------------------------------------


@router.get("/exportar/")
async def exportar_encuestas_csv() -> StreamingResponse:
    """Export all validated survey records as a downloadable CSV file.

    Converts the in-memory ``validated_records`` store into CSV format
    with flattened demographic columns and per-type response counts.
    The file is streamed directly to the client as a downloadable
    attachment named ``encuestas_validadas.csv``.

    Columns:
      id, nombre, edad, estrato, departamento,
      total_respuestas, respuestas_likert,
      respuestas_porcentaje, respuestas_texto

    If the store is empty, a CSV with headers only (no data rows) is
    returned with HTTP 200.

    Returns:
        StreamingResponse with ``media_type="text/csv"`` and
        Content-Disposition header for file download.
    """
    logger.info(
        f"[EXPORTAR] Exporting {len(validated_records)} records as CSV"
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)

    # Header row
    columns = [
        "id", "nombre", "edad", "estrato", "departamento",
        "total_respuestas", "respuestas_likert",
        "respuestas_porcentaje", "respuestas_texto",
    ]
    writer.writerow(columns)

    # Data rows
    for record in validated_records:
        enc = record.get("encuestado", {})
        respuestas = record.get("respuestas", [])

        total = len(respuestas)
        likert = sum(1 for r in respuestas if r.get("tipo") == "likert")
        porcentaje = sum(1 for r in respuestas if r.get("tipo") == "porcentaje")
        texto = sum(1 for r in respuestas if r.get("tipo") == "texto")

        writer.writerow([
            enc.get("id", ""),
            enc.get("nombre", ""),
            enc.get("edad", ""),
            enc.get("estrato", ""),
            enc.get("departamento", ""),
            total,
            likert,
            porcentaje,
            texto,
        ])

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=encuestas_validadas.csv"
        },
    )


@router.get("/{encuesta_id}")
async def obtener_encuesta(encuesta_id: int) -> dict[str, Any]:
    """Retrieve a single validated survey by its ID.

    Searches ``validated_records`` for a record whose
    ``encuestado.id`` matches the path parameter.

    Args:
        encuesta_id: Sequential integer assigned during storage.

    Returns:
        HTTP 200 with the matching record.

    Raises:
        HTTPException: 404 if no record matches the given ID.
    """
    for record in validated_records:
        enc = record.get("encuestado")
        if isinstance(enc, dict) and enc.get("id") == encuesta_id:
            return record

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Encuesta con id={encuesta_id} no encontrada",
    )


@router.put("/{encuesta_id}")
async def actualizar_encuesta(
    encuesta_id: int,
    body: EncuestaCompleta,
) -> JSONResponse:
    """Replace an existing survey record with new data.

    The new payload is run through the full validation pipeline.
    If it passes, the old record is replaced in-place and the
    **original** ``encuesta_id`` is preserved (the pipeline assigns
    a new sequential ID internally, which we overwrite).

    If the new payload fails validation, the original record remains
    untouched and the rejection result is returned with HTTP 422.

    Args:
        encuesta_id: ID of the record to replace.
        body: The replacement ``EncuestaCompleta`` payload.

    Returns:
        HTTP 200 with the updated record on success.
        HTTP 422 with the rejection result on validation failure.

    Raises:
        HTTPException: 404 if no record matches the given ID.
    """
    # Locate existing record index
    target_index: int | None = None
    for idx, record in enumerate(validated_records):
        enc = record.get("encuestado")
        if isinstance(enc, dict) and enc.get("id") == encuesta_id:
            target_index = idx
            break

    if target_index is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encuesta con id={encuesta_id} no encontrada",
        )

    # Run the full pipeline on the new data
    result: dict[str, Any] = run_pipeline(body.model_dump())

    if result["status"] == "rejected":
        # Remove the record that run_pipeline stored (pipeline always
        # appends on accept, so on reject nothing was appended).
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=result,
        )

    # The pipeline accepted and appended a NEW record to the store.
    # We need to:
    #   1. Pop the newly appended record (last item)
    #   2. Restore the original encuesta_id
    #   3. Replace the old record at target_index
    new_record = validated_records.pop()  # remove pipeline's append
    if isinstance(new_record.get("encuestado"), dict):
        new_record["encuestado"]["id"] = encuesta_id
    validated_records[target_index] = new_record

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=new_record,
    )


@router.delete("/{encuesta_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_encuesta(encuesta_id: int) -> Response:
    """Delete a validated survey record by its ID.

    Removes the matching record from ``validated_records``.
    Returns HTTP 204 with no body on success.

    Args:
        encuesta_id: ID of the record to delete.

    Raises:
        HTTPException: 404 if no record matches the given ID.
    """
    for idx, record in enumerate(validated_records):
        enc = record.get("encuestado")
        if isinstance(enc, dict) and enc.get("id") == encuesta_id:
            validated_records.pop(idx)
            return Response(status_code=status.HTTP_204_NO_CONTENT)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Encuesta con id={encuesta_id} no encontrada",
    )
