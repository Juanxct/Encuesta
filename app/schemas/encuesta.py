"""
Schema: EncuestaCompleta (Full Survey Submission).

Top-level container that binds the **macro** (respondent demographics)
and **micro** (individual answers) levels of the hierarchical survey
data structure into a single ingestible unit.

Hierarchy:
  EncuestaCompleta  ← this model (root)
    ├── Encuestado          (macro — demographic profile)
    └── List[RespuestaEncuesta]  (micro — one entry per question)

This is the primary payload shape expected by the ingestion endpoint.
The pipeline processes each EncuestaCompleta atomically:
  Ingesta → Validación → Limpieza → Almacenamiento

Validators ensure the submission is structurally complete before
entering the pipeline (e.g., at least one response is required).
"""

from typing import List

from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.encuestado import Encuestado
from app.schemas.respuesta import RespuestaEncuesta


class EncuestaCompleta(BaseModel):
    """Complete survey submission combining respondent and answers.

    Attributes:
        encuestado: Demographic data of the person who completed the survey.
        respuestas: Ordered list of individual answers, one per question.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "encuestado": {
                    "nombre": "María García",
                    "edad": 34,
                    "estrato": 3,
                    "departamento": "Antioquia",
                },
                "respuestas": [
                    {
                        "pregunta_id": 1,
                        "respuesta": 4,
                        "tipo": "likert",
                    },
                    {
                        "pregunta_id": 2,
                        "respuesta": 87.5,
                        "tipo": "porcentaje",
                    },
                    {
                        "pregunta_id": 3,
                        "respuesta": "Muy satisfecho con el servicio",
                        "tipo": "texto",
                    },
                ],
            }
        }
    )

    encuestado: Encuestado
    respuestas: List[RespuestaEncuesta]

    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------

    @field_validator("respuestas", mode="after")
    @classmethod
    def respuestas_no_vacia(cls, v: List[RespuestaEncuesta]) -> List[RespuestaEncuesta]:
        """Reject submissions with an empty response list.

        A survey with zero answers carries no statistical value and
        must be rejected at the gate.
        """
        if not v:
            raise ValueError(
                "Respuestas inválidas: la encuesta debe contener al menos "
                "una respuesta"
            )
        return v
