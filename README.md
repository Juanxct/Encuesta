
# EncuestAPI — Pipeline de Validación Estadística

API REST para la recolección, validación rigurosa y almacenamiento de datos de encuestas poblacionales. Construida con **FastAPI** y **Pydantic V2** bajo un paradigma estrictamente confirmatorio: toda pieza de datos debe pasar validación antes de ser almacenada.

## Arquitectura del Pipeline

```
Ingesta → Validación → Limpieza → Almacenamiento
```

Los datos que no superan la validación son derivados a una **Dead Letter Queue (DLQ)** para auditoría y trazabilidad.

## Tecnologías

- **Python 3.11+**
- **FastAPI** — Framework ASGI para APIs de alto rendimiento
- **Pydantic V2** — Validación de esquemas con tipado estático
- **Uvicorn** — Servidor ASGI
- **httpx** — Cliente HTTP para el script consumidor
- **pandas** — Generación de reportes estadísticos
- **pytest** — Suite de testing

## Estructura del Proyecto

```
Validator_LM/
├── app/
│   ├── main.py                  # Punto de entrada FastAPI
│   ├── core/
│   │   ├── config.py            # Configuración inmutable (Settings)
│   │   ├── logging.py           # Logging estructurado
│   │   └── decorators.py        # @log_request decorador personalizado
│   ├── schemas/
│   │   ├── encuestado.py        # Modelo Pydantic: datos demográficos
│   │   ├── respuesta.py         # Modelo Pydantic: respuestas (Union[int, float, str])
│   │   └── encuesta.py          # Modelo Pydantic: encuesta completa (anidado)
│   ├── modules/
│   │   ├── ingesta.py           # Etapa 1: normalización de datos crudos
│   │   ├── validador.py         # Etapa 2: validación contra esquema
│   │   ├── limpiador.py         # Etapa 3: limpieza determinista
│   │   └── almacenamiento.py    # Etapa 4: persistencia + DLQ
│   ├── routes/
│   │   ├── ingesta_routes.py    # POST /ingesta/
│   │   ├── encuestas_routes.py  # CRUD /encuestas/ + estadísticas + exportar CSV
│   │   ├── errores_routes.py    # GET/DELETE /errores/ (DLQ)
│   │   └── estadisticas_routes.py
│   ├── services/
│   │   └── pipeline_service.py  # Orquestador del pipeline (run_pipeline)
│   └── data/
│       ├── store.py             # Almacén in-memory (validated_records)
│       └── dlq.py               # Dead Letter Queue (dead_letter_queue)
├── frontend/
│   ├── index.html               # Landing page + Dashboard SPA
│   ├── styles.css               # Estilos con paleta azul/naranja
│   └── app.js                   # Lógica del frontend (carrusel, GSAP, formularios)
├── tests/
│   └── test_api.py              # Suite de tests (36 tests)
├── cliente.py                   # Script consumidor independiente (httpx + pandas)
├── requirements.txt
├── .gitignore
└── README.md
```

## Instalación y Ejecución

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/Validator_LM.git
cd Validator_LM
```

### 2. Crear y activar el entorno virtual

Se utiliza `venv` por ser la herramienta estándar de Python, sin dependencias externas. A diferencia de `conda`, que incluye gestión de paquetes no-Python y entornos más pesados, `venv` es ligero y suficiente para proyectos Python puros como este.

```bash
# Crear entorno virtual
python -m venv .venv

# Activar (Windows)
.venv\Scripts\activate

# Activar (macOS/Linux)
source .venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Ejecutar la API

```bash
uvicorn app.main:app --reload
```

La API estará disponible en `http://127.0.0.1:8000`.

### 5. Explorar la documentación interactiva

- **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

### 6. Abrir el frontend

- **Landing page**: [http://127.0.0.1:8000/frontend/](http://127.0.0.1:8000/frontend/)

## Endpoints

| Verbo | Ruta | Descripción | Status Code |
|-------|------|-------------|-------------|
| `POST` | `/ingesta/` | Enviar encuesta al pipeline | 201 / 422 |
| `GET` | `/encuestas/` | Listar encuestas validadas | 200 |
| `GET` | `/encuestas/{id}` | Obtener encuesta por ID | 200 / 404 |
| `PUT` | `/encuestas/{id}` | Actualizar encuesta | 200 / 404 / 422 |
| `DELETE` | `/encuestas/{id}` | Eliminar encuesta | 204 / 404 |
| `GET` | `/encuestas/estadisticas/` | Resumen estadístico | 200 |
| `GET` | `/encuestas/exportar/` | Descargar CSV | 200 |
| `GET` | `/errores/` | Listar DLQ (rechazados) | 200 |
| `GET` | `/errores/{index}` | Obtener error por índice | 200 / 404 |
| `DELETE` | `/errores/{index}` | Eliminar error de DLQ | 204 / 404 |

## Validaciones Implementadas

| Campo | Regla | Validador |
|-------|-------|-----------|
| `nombre` | No vacío, strip de espacios | `@field_validator` mode=`before` |
| `edad` | Entero entre 0 y 120 | `@field_validator` mode=`after` |
| `estrato` | Entero entre 1 y 6 | `@field_validator` mode=`after` |
| `departamento` | Debe estar en la lista de departamentos válidos de Colombia | `@field_validator` mode=`after` |
| `tipo` | Debe ser "likert", "porcentaje" o "texto" | `@field_validator` mode=`before` |
| `respuesta` | Cross-validation contra tipo (likert: 1-5, porcentaje: 0-100, texto: no vacío) | `@field_validator` mode=`after` |
| `respuestas` | Lista no vacía | `@field_validator` mode=`after` |

## Decorador Personalizado

El proyecto implementa `@log_request` en `app/core/decorators.py`, un decorador que registra en consola la entrada, salida, tiempo de ejecución y errores de cualquier función (sync o async). Utiliza `functools.wraps` para preservar los metadatos de la función original, lo cual es esencial para la generación automática del esquema OpenAPI de FastAPI.

## Async/Await y ASGI

El endpoint `POST /ingesta/` está implementado como `async def` con documentación inline explicando:
- La diferencia entre `def` y `async def` en el contexto de FastAPI
- En qué escenario práctico es indispensable usar `async/await`
- La relación entre ASGI (Uvicorn/Starlette) y la capacidad asíncrona de FastAPI

## Cliente Consumidor

El archivo `cliente.py` es un script independiente que:
1. Descarga el CSV de encuestas validadas desde la API
2. Genera un reporte estadístico con `pandas` (demografía, distribuciones, registros individuales)
3. Guarda el CSV y el reporte en la carpeta `exports/`

```bash
# Con la API corriendo en otra terminal
python cliente.py
```

## Tests

```bash
pytest -v
```

Resultado: **36 tests passed**.

## Autor

Juan Tibamoso - Alejandra Benedetti — 2026
