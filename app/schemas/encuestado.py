"""
Schema: Encuestado (Survey Respondent).

Represents the **macro-level** demographic unit in the hierarchical
survey data structure. Each Encuestado is the top-level entity to
which one or more RespuestaEncuesta records are attached.

Pipeline position:
  Ingesta → [schema enforcement here] → Validación → Limpieza → Almacenamiento

Validators enforce statistical and domain constraints at ingestion:
  - edad:         0–120 (demographic plausibility)
  - estrato:      1–6   (Colombian socioeconomic classification)
  - departamento: must belong to a curated list of valid departments
  - nombre:       stripped of whitespace; must be non-empty
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator


# Valid Colombian departments (extendable).
DEPARTAMENTOS_VALIDOS: list[str] = [
    "Antioquia",
    "Cundinamarca",
    "Valle del Cauca",
    "Atlántico",
    "Bolívar",
    "Santander",
    "Nariño",
    "Boyacá",
    "Cauca",
    "Córdoba",
    "Magdalena",
    "Tolima",
    "Huila",
    "Cesar",
    "Meta",
    "Risaralda",
    "Caldas",
    "Norte de Santander",
    "Sucre",
    "Quindío",
]


class Encuestado(BaseModel):
    """Demographic profile of a survey respondent.

    Attributes:
        id: Optional unique identifier assigned after ingestion.
        nombre: Full name of the respondent.
        edad: Age in years.
        estrato: Socioeconomic stratum (Colombian stratification system, 1–6).
        departamento: Colombian department (geographic region) of residence.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "María García",
                "edad": 34,
                "estrato": 3,
                "departamento": "Antioquia",
            }
        }
    )

    id: Optional[int] = None
    nombre: str
    edad: int
    estrato: int
    departamento: str

    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------

    @field_validator("nombre", mode="before")
    @classmethod
    def nombre_no_vacio(cls, v: str) -> str:
        """Strip whitespace and reject empty names.

        Mode ``before`` ensures raw input is cleaned before Pydantic
        performs type coercion, catching pure-whitespace strings early.
        """
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError(
                "Nombre inválido: no puede estar vacío o contener solo espacios"
            )
        return v

    @field_validator("edad", mode="after")
    @classmethod
    def edad_en_rango(cls, v: int) -> int:
        """Age must be between 0 and 120 (demographic plausibility)."""
        if not (0 <= v <= 120):
            raise ValueError(
                "Edad inválida: debe estar entre 0 y 120"
            )
        return v

    @field_validator("estrato", mode="after")
    @classmethod
    def estrato_valido(cls, v: int) -> int:
        """Stratum must be 1–6 per the Colombian classification system."""
        if not (1 <= v <= 6):
            raise ValueError(
                "Estrato inválido: debe estar entre 1 y 6 "
                "(clasificación socioeconómica colombiana)"
            )
        return v

    @field_validator("departamento", mode="after")
    @classmethod
    def departamento_valido(cls, v: str) -> str:
        """Department must belong to the curated list of valid regions."""
        if v not in DEPARTAMENTOS_VALIDOS:
            raise ValueError(
                f"Departamento inválido: '{v}' no está en la lista de "
                f"departamentos permitidos. Opciones: {DEPARTAMENTOS_VALIDOS}"
            )
        return v
