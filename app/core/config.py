"""
Core configuration for the Statistical Data Validation Pipeline.

Centralizes application settings used across all pipeline stages:
Ingesta → Validación → Limpieza → Almacenamiento.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Immutable application settings for the validation pipeline."""

    APP_NAME: str = "Validator LM — Statistical Data Pipeline"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"


# Singleton instance used throughout the application
settings = Settings()
