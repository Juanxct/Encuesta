"""
In-memory store for validated records.

Simulates persistent storage for data that has successfully passed
every stage of the validation pipeline:
  Ingesta → Validación → Limpieza → **Almacenamiento**

Only records that clear validation and cleaning reach this store.
"""

from typing import Any

# In-memory list acting as the validated-data store.
validated_records: list[dict[str, Any]] = []
