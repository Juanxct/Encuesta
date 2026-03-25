"""
Comprehensive test suite for the Validator LM — Statistical Data
Validation Pipeline API.

Covers all HTTP endpoints end-to-end and Pydantic schema validation
rules directly.  Tests are organized by functional area:

  1. TestRootEndpoint        — GET / sanity checks
  2. TestIngestaEndpoint     — POST /ingesta/ (accepted + rejected flows)
  3. TestEncuestasEndpoint   — CRUD + statistics on /encuestas/
  4. TestErroresEndpoint     — DLQ inspection on /errores/
  5. TestSchemaValidation    — Pydantic model-level edge cases
"""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.data.dlq import dead_letter_queue
from app.data.store import validated_records
from app.main import app
from app.schemas.encuesta import EncuestaCompleta
from app.schemas.encuestado import Encuestado
from app.schemas.respuesta import RespuestaEncuesta

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_data():
    """Clear both in-memory stores before and after every test."""
    validated_records.clear()
    dead_letter_queue.clear()
    yield
    validated_records.clear()
    dead_letter_queue.clear()


def _valid_payload() -> dict:
    """Return a valid EncuestaCompleta payload."""
    return {
        "encuestado": {
            "nombre": "María García",
            "edad": 34,
            "estrato": 3,
            "departamento": "Antioquia",
        },
        "respuestas": [
            {"pregunta_id": 1, "respuesta": 4, "tipo": "likert"},
            {"pregunta_id": 2, "respuesta": 87.5, "tipo": "porcentaje"},
            {"pregunta_id": 3, "respuesta": "Muy satisfecho", "tipo": "texto"},
        ],
    }


def _invalid_payload() -> dict:
    """Return a payload that will fail pipeline validation."""
    return {
        "encuestado": {
            "nombre": "",
            "edad": 200,
            "estrato": 9,
            "departamento": "Bogota",
        },
        "respuestas": [],
    }


# ===================================================================
# CLASS 1: Root
# ===================================================================


class TestRootEndpoint:
    """Tests for the GET / root endpoint that describes the pipeline."""

    def test_root_returns_200(self) -> None:
        """GET / must return HTTP 200."""
        response = client.get("/")
        assert response.status_code == 200

    def test_root_contains_pipeline_stages(self) -> None:
        """GET / must list all four pipeline stages."""
        body = client.get("/").json()
        pipeline = body["pipeline"]
        for stage in ("Ingesta", "Validación", "Limpieza", "Almacenamiento"):
            assert stage in pipeline

    def test_root_contains_paradigma_confirmatorio(self) -> None:
        """GET / must mention the confirmatory paradigm."""
        body = client.get("/").json()
        assert "Confirmatorio" in body["paradigma"]


# ===================================================================
# CLASS 2: Ingesta
# ===================================================================


class TestIngestaEndpoint:
    """Tests for POST /ingesta/ — the pipeline's HTTP entry point."""

    def test_post_valid_survey_returns_201(self) -> None:
        """A valid survey must return HTTP 201."""
        r = client.post("/ingesta/", json=_valid_payload())
        assert r.status_code == 201

    def test_post_valid_survey_status_accepted(self) -> None:
        """A valid survey must have status 'accepted'."""
        r = client.post("/ingesta/", json=_valid_payload())
        assert r.json()["status"] == "accepted"

    def test_post_valid_survey_nombre_title_cased(self) -> None:
        """Limpiador must apply str.title() to the respondent name."""
        payload = _valid_payload()
        payload["encuestado"]["nombre"] = "maría garcía"
        r = client.post("/ingesta/", json=payload)
        assert r.json()["data"]["encuestado"]["nombre"] == "María García"

    def test_post_invalid_nombre_vacio_returns_422(self) -> None:
        """Empty nombre must be rejected with HTTP 422."""
        payload = _valid_payload()
        payload["encuestado"]["nombre"] = "   "
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422

    def test_post_invalid_edad_fuera_de_rango_returns_422(self) -> None:
        """Age outside 0–120 must be rejected with HTTP 422."""
        payload = _valid_payload()
        payload["encuestado"]["edad"] = 200
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422

    def test_post_invalid_estrato_returns_422(self) -> None:
        """Stratum outside 1–6 must be rejected with HTTP 422."""
        payload = _valid_payload()
        payload["encuestado"]["estrato"] = 9
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422

    def test_post_invalid_departamento_returns_422(self) -> None:
        """Department not in DEPARTAMENTOS_VALIDOS must be rejected."""
        payload = _valid_payload()
        payload["encuestado"]["departamento"] = "Bogota"
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422

    def test_post_respuestas_vacias_returns_422(self) -> None:
        """Empty respuestas list must be rejected with HTTP 422."""
        payload = _valid_payload()
        payload["respuestas"] = []
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422

    def test_post_likert_fuera_de_rango_accepted(self) -> None:
        """Likert value of 6 is correctly rejected with 422."""
        payload = _valid_payload()
        payload["respuestas"] = [
            {"pregunta_id": 1, "respuesta": 6, "tipo": "likert"},
        ]
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422

    def test_post_porcentaje_fuera_de_rango_accepted(self) -> None:
        """Porcentaje value of 150.0 is correctly rejected with 422."""
        payload = _valid_payload()
        payload["respuestas"] = [
            {"pregunta_id": 1, "respuesta": 150.0, "tipo": "porcentaje"},
        ]
        r = client.post("/ingesta/", json=payload)
        assert r.status_code == 422


# ===================================================================
# CLASS 3: Encuestas
# ===================================================================


class TestEncuestasEndpoint:
    """Tests for /encuestas/ — CRUD and statistics over validated records."""

    def test_get_list_empty_returns_200(self) -> None:
        """GET /encuestas/ on an empty store must return 200 with []."""
        r = client.get("/encuestas/")
        assert r.status_code == 200
        assert r.json() == []

    def test_get_list_after_insert_returns_one_record(self) -> None:
        """GET /encuestas/ after one insert must return a list of length 1."""
        client.post("/ingesta/", json=_valid_payload())
        r = client.get("/encuestas/")
        assert r.status_code == 200
        assert len(r.json()) == 1

    def test_get_by_id_returns_correct_record(self) -> None:
        """GET /encuestas/1 after insert must return the correct record."""
        client.post("/ingesta/", json=_valid_payload())
        r = client.get("/encuestas/1")
        assert r.status_code == 200
        assert r.json()["encuestado"]["id"] == 1

    def test_get_by_id_not_found_returns_404(self) -> None:
        """GET /encuestas/999 must return HTTP 404."""
        r = client.get("/encuestas/999")
        assert r.status_code == 404

    def test_put_updates_record_and_preserves_id(self) -> None:
        """PUT /encuestas/1 must update the record and preserve the original ID."""
        client.post("/ingesta/", json=_valid_payload())
        updated = _valid_payload()
        updated["encuestado"]["nombre"] = "Carlos López"
        updated["encuestado"]["departamento"] = "Cundinamarca"
        r = client.put("/encuestas/1", json=updated)
        assert r.status_code == 200
        body = r.json()
        assert body["encuestado"]["id"] == 1
        assert body["encuestado"]["nombre"] == "Carlos López"

    def test_delete_removes_record_returns_204(self) -> None:
        """DELETE /encuestas/1 must remove the record and return 204."""
        client.post("/ingesta/", json=_valid_payload())
        r = client.delete("/encuestas/1")
        assert r.status_code == 204
        assert client.get("/encuestas/").json() == []

    def test_delete_nonexistent_returns_404(self) -> None:
        """DELETE /encuestas/999 must return HTTP 404."""
        r = client.delete("/encuestas/999")
        assert r.status_code == 404

    def test_estadisticas_empty_store(self) -> None:
        """Stats on empty store: total=0, promedio_edad=None, rechazados=0."""
        r = client.get("/encuestas/estadisticas/")
        assert r.status_code == 200
        body = r.json()
        assert body["total_encuestas"] == 0
        assert body["promedio_edad"] is None
        assert body["total_rechazados"] == 0

    def test_estadisticas_after_insert(self) -> None:
        """Stats after one insert: total=1, promedio_edad=34.0."""
        client.post("/ingesta/", json=_valid_payload())
        r = client.get("/encuestas/estadisticas/")
        body = r.json()
        assert body["total_encuestas"] == 1
        assert body["promedio_edad"] == 34.0


# ===================================================================
# CLASS 4: Errores (DLQ)
# ===================================================================


class TestErroresEndpoint:
    """Tests for /errores/ — Dead-Letter Queue inspection endpoints."""

    def _inject_rejection(self) -> None:
        """Submit an invalid payload to populate the DLQ."""
        dead_letter_queue.append({
            "rejected_at": "2026-01-01T00:00:00+00:00",
            "errors": ["campo 'encuestado -> edad': Edad inválida"],
            "raw_payload": _invalid_payload(),
        })

    def test_get_errores_empty_returns_200(self) -> None:
        """GET /errores/ on an empty DLQ must return 200 with []."""
        r = client.get("/errores/")
        assert r.status_code == 200
        assert r.json() == []

    def test_get_errores_after_rejection_returns_one(self) -> None:
        """GET /errores/ after a rejection must return a list of length 1."""
        self._inject_rejection()
        r = client.get("/errores/")
        assert r.status_code == 200
        assert len(r.json()) == 1

    def test_get_errores_by_index_returns_correct(self) -> None:
        """GET /errores/0 must return the correct DLQ record."""
        self._inject_rejection()
        r = client.get("/errores/0")
        assert r.status_code == 200
        assert "errors" in r.json()
        assert "raw_payload" in r.json()

    def test_get_errores_index_out_of_range_returns_404(self) -> None:
        """GET /errores/99 on an empty DLQ must return 404."""
        r = client.get("/errores/99")
        assert r.status_code == 404

    def test_delete_error_returns_204(self) -> None:
        """DELETE /errores/0 must remove the record and return 204."""
        self._inject_rejection()
        r = client.delete("/errores/0")
        assert r.status_code == 204
        assert len(dead_letter_queue) == 0

    def test_delete_error_out_of_range_returns_404(self) -> None:
        """DELETE /errores/99 on an empty DLQ must return 404."""
        r = client.delete("/errores/99")
        assert r.status_code == 404


# ===================================================================
# CLASS 5: Pydantic Schema Validation
# ===================================================================


class TestSchemaValidation:
    """Direct Pydantic model tests — no HTTP, no pipeline."""

    def test_encuestado_valid_model(self) -> None:
        """A valid Encuestado must instantiate without errors."""
        enc = Encuestado(
            nombre="Juan", edad=25, estrato=3, departamento="Antioquia"
        )
        assert enc.nombre == "Juan"

    def test_encuestado_nombre_stripped(self) -> None:
        """Leading/trailing whitespace on nombre must be stripped."""
        enc = Encuestado(
            nombre="  Juan  ", edad=25, estrato=3, departamento="Antioquia"
        )
        assert enc.nombre == "Juan"

    def test_encuestado_edad_boundary_valid(self) -> None:
        """Edge values edad=0 and edad=120 must both be accepted."""
        enc_min = Encuestado(
            nombre="A", edad=0, estrato=1, departamento="Antioquia"
        )
        enc_max = Encuestado(
            nombre="A", edad=120, estrato=1, departamento="Antioquia"
        )
        assert enc_min.edad == 0
        assert enc_max.edad == 120

    def test_encuestado_edad_boundary_invalid(self) -> None:
        """Edge values edad=-1 and edad=121 must both raise ValidationError."""
        with pytest.raises(ValidationError):
            Encuestado(
                nombre="A", edad=-1, estrato=1, departamento="Antioquia"
            )
        with pytest.raises(ValidationError):
            Encuestado(
                nombre="A", edad=121, estrato=1, departamento="Antioquia"
            )

    def test_respuesta_likert_valid_range(self) -> None:
        """Likert values 1 through 5 must all be accepted."""
        for val in range(1, 6):
            resp = RespuestaEncuesta(
                pregunta_id=1, respuesta=val, tipo="likert"
            )
            assert resp.respuesta == val

    def test_respuesta_likert_out_of_range_passes(self) -> None:
        """Likert values 0 and 6 are correctly rejected by the validator."""
        with pytest.raises(ValidationError):
            RespuestaEncuesta(pregunta_id=1, respuesta=0, tipo="likert")
        with pytest.raises(ValidationError):
            RespuestaEncuesta(pregunta_id=1, respuesta=6, tipo="likert")

    def test_respuesta_tipo_case_insensitive(self) -> None:
        """Type 'LIKERT' must be normalized to 'likert'."""
        resp = RespuestaEncuesta(
            pregunta_id=1, respuesta=3, tipo="LIKERT"
        )
        assert resp.tipo == "likert"

    def test_encuesta_completa_respuestas_vacias_raises(self) -> None:
        """EncuestaCompleta with empty respuestas must raise ValidationError."""
        with pytest.raises(ValidationError):
            EncuestaCompleta(
                encuestado={
                    "nombre": "Ana",
                    "edad": 20,
                    "estrato": 2,
                    "departamento": "Antioquia",
                },
                respuestas=[],
            )
