"""
Validator LM — Standalone Analytics Client.

Connects to the running FastAPI validation pipeline at
http://127.0.0.1:8000, downloads validated survey data as CSV,
and generates a statistical report covering demographics,
response distributions, and individual records.

Usage:
    python cliente.py

Requirements: httpx, pandas (both must be installed).
The API server must be running before executing this script.
"""

import sys
from datetime import datetime
from pathlib import Path

import httpx
import pandas as pd

API_BASE = "http://127.0.0.1:8000"


def download_csv() -> str:
    """Download the validated surveys CSV from the API.

    Calls ``GET /encuestas/exportar/`` and writes the response
    body to ``exports/encuestas_{YYYYMMDD_HHMMSS}.csv``.

    Returns:
        The absolute path to the saved CSV file.

    Raises:
        SystemExit: If the API is not reachable or returns no data.
    """
    try:
        response = httpx.get(f"{API_BASE}/encuestas/exportar/", timeout=10.0)
        response.raise_for_status()
    except httpx.ConnectError:
        print(f"ERROR: La API no está corriendo en {API_BASE}")
        print("Ejecuta: uvicorn app.main:app --reload")
        sys.exit(1)

    csv_content = response.text

    # Check if CSV has data rows (more than just the header line)
    lines = [line for line in csv_content.strip().splitlines() if line.strip()]
    if len(lines) <= 1:
        print("INFO: No hay encuestas validadas aún.")
        print("Ingresa encuestas via POST /ingesta/ primero.")
        sys.exit(0)

    exports_dir = Path("exports")
    exports_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = exports_dir / f"encuestas_{timestamp}.csv"
    filepath.write_text(csv_content, encoding="utf-8")

    return str(filepath)


def fetch_rejection_count() -> int:
    """Fetch the number of rejected records from the DLQ endpoint.

    Calls ``GET /errores/`` and returns the length of the response
    list.

    Returns:
        Number of records in the Dead-Letter Queue.
    """
    try:
        response = httpx.get(f"{API_BASE}/errores/", timeout=10.0)
        response.raise_for_status()
        return len(response.json())
    except (httpx.ConnectError, httpx.HTTPStatusError):
        return 0


def generate_report(csv_path: str) -> str:
    """Generate a statistical report from the downloaded CSV.

    Loads the CSV into a pandas DataFrame and computes summary
    statistics across four sections: general overview, demographics,
    response analysis, and individual records.

    Args:
        csv_path: Path to the CSV file to analyze.

    Returns:
        The full report as a multi-line string.
    """
    df = pd.read_csv(csv_path)
    rejected = fetch_rejection_count()
    total_accepted = len(df)
    total_all = total_accepted + rejected
    tasa_aceptacion = (
        round(total_accepted / total_all * 100, 2) if total_all > 0 else 0.0
    )
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines: list[str] = []
    sep = "=" * 60

    # ── SECTION 1 — Resumen General ──────────────────────────────
    lines.append(sep)
    lines.append("  SECCIÓN 1 — Resumen General")
    lines.append(sep)
    lines.append(f"  Total encuestas validadas : {total_accepted}")
    lines.append(f"  Total rechazadas          : {rejected}")
    lines.append(f"  Tasa de aceptación        : {tasa_aceptacion}%")
    lines.append(f"  Fecha de generación       : {fecha}")
    lines.append("")

    # ── SECTION 2 — Estadísticas Demográficas ────────────────────
    lines.append(sep)
    lines.append("  SECCIÓN 2 — Estadísticas Demográficas")
    lines.append(sep)
    lines.append(f"  Promedio de edad : {round(df['edad'].mean(), 2)}")
    lines.append(f"  Edad mínima      : {df['edad'].min()}")
    lines.append(f"  Edad máxima      : {df['edad'].max()}")
    lines.append("")
    lines.append("  Distribución por estrato:")
    for estrato, count in df["estrato"].value_counts().sort_index().items():
        lines.append(f"    Estrato {estrato}: {count}")
    lines.append("")
    lines.append("  Distribución por departamento:")
    for dept, count in df["departamento"].value_counts().sort_index().items():
        lines.append(f"    {dept}: {count}")
    lines.append("")

    # ── SECTION 3 — Análisis de Respuestas ───────────────────────
    lines.append(sep)
    lines.append("  SECCIÓN 3 — Análisis de Respuestas")
    lines.append(sep)
    total_resp = int(df["total_respuestas"].sum())
    promedio_resp = round(df["total_respuestas"].mean(), 2)
    total_likert = int(df["respuestas_likert"].sum())
    total_pct = int(df["respuestas_porcentaje"].sum())
    total_texto = int(df["respuestas_texto"].sum())
    lines.append(f"  Total de respuestas registradas   : {total_resp}")
    lines.append(f"  Promedio de respuestas por encuesta: {promedio_resp}")
    lines.append("")
    lines.append("  Distribución por tipo:")
    lines.append(f"    Likert      : {total_likert}")
    lines.append(f"    Porcentaje  : {total_pct}")
    lines.append(f"    Texto       : {total_texto}")
    lines.append("")

    # ── SECTION 4 — Registros Individuales ───────────────────────
    lines.append(sep)
    lines.append("  SECCIÓN 4 — Registros Individuales")
    lines.append(sep)
    lines.append("")
    with pd.option_context(
        "display.max_columns", None,
        "display.width", 120,
        "display.max_colwidth", 30,
    ):
        lines.append(df.to_string(index=False))
    lines.append("")
    lines.append(sep)

    return "\n".join(lines)


def save_report(report: str) -> str:
    """Save the report text to a timestamped file.

    Writes to ``exports/reporte_{YYYYMMDD_HHMMSS}.txt``.

    Args:
        report: The full report string to save.

    Returns:
        The absolute path to the saved report file.
    """
    exports_dir = Path("exports")
    exports_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = exports_dir / f"reporte_{timestamp}.txt"
    filepath.write_text(report, encoding="utf-8")

    return str(filepath)


def main() -> None:
    """Entry point: download CSV, generate report, save and display."""
    print("Validator LM — Analytics Client")
    print("Conectando a la API...\n")

    csv_path = download_csv()
    report = generate_report(csv_path)

    print(report)

    report_path = save_report(report)

    print(f"\nReporte generado: {report_path}")
    print(f"CSV guardado: {csv_path}")


if __name__ == "__main__":
    main()
