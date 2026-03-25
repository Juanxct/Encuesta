"""
Schema: RespuestaEncuesta (Survey Response / Individual Answer).

Represents the **micro-level** data point in the hierarchical survey
structure. Each RespuestaEncuesta captures a single answer to a
specific survey question, along with metadata about the response type.

Hierarchy:
  EncuestaCompleta (top)
    └── Encuestado        (macro — who answered)
    └── RespuestaEncuesta (micro — what they answered)  ← this model

Validators enforce type-aware statistical constraints:
  - ``tipo`` must be one of the allowed response scales.
  - ``respuesta`` is cross-validated against ``tipo``:
      likert     → int   in [1, 5]
      porcentaje → float in [0.0, 100.0]
      texto      → non-empty str
"""

from typing import Union

from pydantic import BaseModel, field_validator, model_validator


# Allowed response-type labels.
TIPOS_VALIDOS: list[str] = ["likert", "porcentaje", "texto"]


class RespuestaEncuesta(BaseModel):
    """A single answer within a survey.

    Attributes:
        pregunta_id: Numeric identifier of the question being answered.
        respuesta: The respondent's answer, typed as int | float | str
                   to support Likert, percentage, and free-text scales.
        tipo: Response-type label used downstream for validation routing
              (e.g., ``"likert"``, ``"porcentaje"``, ``"texto"``).
    """

    pregunta_id: int
    tipo: str
    respuesta: Union[int, float, str]


    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------

    @field_validator("tipo", mode="before")
    @classmethod
    def tipo_normalizar_y_validar(cls, v: str) -> str:
        """Normalize to lowercase and ensure tipo is an allowed scale.

        Mode ``before`` so normalization happens before any downstream
        cross-validation that depends on the cleaned value.
        """
        if isinstance(v, str):
            v = v.strip().lower()
        if v not in TIPOS_VALIDOS:
            raise ValueError(
                f"Tipo inválido: '{v}'. Debe ser uno de: {TIPOS_VALIDOS}"
            )
        return v

    @field_validator("respuesta", mode="after")
    @classmethod
    def respuesta_coherente_con_tipo(cls, v: Union[int, float, str], info) -> Union[int, float, str]:
        """Validate respuesta against the declared tipo.

        Mode ``after`` ensures Pydantic has already coerced the value
        to its Python type before we apply domain rules.

        Rules:
          - likert:     must be int in [1, 5]
          - porcentaje: must be int or float in [0.0, 100.0]
          - texto:      must be a non-empty string
        """
        tipo = info.data.get("tipo")

        if tipo is None:
            # tipo failed its own validation; skip cross-validation.
            return v

        if tipo == "likert":
            if not isinstance(v, int) or isinstance(v, bool):
                raise ValueError(
                    "Respuesta inválida para tipo 'likert': debe ser un entero"
                )
            if not (1 <= v <= 5):
                raise ValueError(
                    "Respuesta inválida para tipo 'likert': "
                    "debe estar entre 1 y 5 (escala Likert)"
                )

        elif tipo == "porcentaje":
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                raise ValueError(
                    "Respuesta inválida para tipo 'porcentaje': "
                    "debe ser un número (int o float)"
                )
            if not (0.0 <= float(v) <= 100.0):
                raise ValueError(
                    "Respuesta inválida para tipo 'porcentaje': "
                    "debe estar entre 0.0 y 100.0"
                )

        elif tipo == "texto":
            if not isinstance(v, str) or not v.strip():
                raise ValueError(
                    "Respuesta inválida para tipo 'texto': "
                    "debe ser una cadena de texto no vacía"
                )

        return v
