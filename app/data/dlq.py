"""
Dead-Letter Queue (DLQ) for rejected records.

Stores data that failed validation or cleaning, along with the
reason for rejection.  This ensures that no invalid data silently
disappears from the pipeline:
  Ingesta → Validación (❌) → DLQ

Every rejected record should include context about *why* it was
rejected so operators can triage and remediate.
"""

from typing import Any

# In-memory list acting as the dead-letter queue.
dead_letter_queue: list[dict[str, Any]] = []
