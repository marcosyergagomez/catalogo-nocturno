# catalogo-nocturno

![CI](https://github.com/marcosyergagomez/catalogo-nocturno/actions/workflows/ci.yml/badge.svg)

Carga nocturna de un catálogo de productos. Lee el export de Open Food Facts (TSV comprimido con gzip), se queda con España, valida cada fila y carga las válidas en Postgres. Si el mismo fichero se procesa otra vez, no duplica productos ni pisa una versión vieja sobre una más nueva. Las filas malas no se tiran: van a un JSONL de cuarentena, con el motivo.

Python 3.12 o superior. En ejecución hace falta `psycopg`. Para desarrollar, `pytest` y `ruff`.

## Qué hace una pasada

```mermaid
flowchart LR
    A[TSV.gz del proveedor] --> B[leer<br/>generador]
    B --> F[en:spain]
    F --> C{validar}
    C -- motivo --> Q[(cuarentena<br/>JSON Lines)]
    C -- válida --> L[lotes]
    L --> U[upsert con versión<br/>una transacción por lote]
    U --> P[(Postgres<br/>productos)]
    U --> M[métricas JSON]
```

La tabla `productos` tiene `code` (clave primaria), `product_name`, `brands`, `last_modified_t` y `nutriscore_grade`. El upsert actualiza solo cuando `last_modified_t` de la fila nueva es estrictamente mayor. Por eso la segunda pasada del mismo fichero escribe 0 filas.

`validar` rechaza un `code` vacío, un `product_name` vacío y una fecha que no sea un entero. `last_modified_t` se guarda como número.

## Qué está hecho

- `src/catalogo/extraer.py`: lectura del TSV.gz en streaming.
- `src/catalogo/validar.py`: reglas de arriba.
- `src/catalogo/cuarentena.py`: JSONL con la fila y el motivo.
- `src/catalogo/cargar.py`: upsert por lotes, una transacción por lote.
- `src/catalogo/pipeline.py`: une las piezas y devuelve métricas (`leidas`, `filtradas`, `validas`, `rechazadas`, `escritas`, `lotes`, `duracion_s`).
- `src/catalogo/config.py`: `Config` y `cargar_config` leen el entorno y fallan al arrancar si falta el DSN.
- `src/catalogo/logs.py`: nivel de log desde la configuración.
- `src/catalogo/cli.py`: `catalogo run --fichero ... --fecha ...`. Métricas en JSON por stdout, logs por stderr.
- `sql/001_crear_productos.sql` y Postgres 16 en `infra/docker-compose.yml` (el SQL se aplica al crear el volumen).
- `.github/workflows/ci.yml`: ruff y pytest con Postgres en cada push/PR.
- Tests de extracción, validación, carga, idempotencia del pipeline, configuración, logs, la CLI y los ejercicios de `src/practica/`.

## Qué falta

La muestra real del export no se sube a Git: hay que colocarla en `data/raw/`. `--fecha` se valida y queda en el log; todavía no filtra filas.

## Cómo ejecutarlo

Desde la raíz del repositorio, en PowerShell. El programa lee el entorno: no abre el fichero `.env`. `.env.example` solo lista los nombres. La contraseña local del compose es `aulanorte`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
docker compose -f infra/docker-compose.yml up -d
$env:CATALOGO_DSN = "postgresql://aulanorte:aulanorte@localhost:5432/aulanorte"
$env:CATALOGO_TAMANO_LOTE = "500"
$env:CATALOGO_CUARENTENA = "cuarentena"
$env:CATALOGO_LOG_NIVEL = "INFO"
catalogo run --fichero data/raw/muestra.tsv.gz --fecha 2026-11-27
```

En cmd el entorno se activa con `.venv\Scripts\activate.bat`. En bash, con `source .venv/bin/activate`.

`sql/001_crear_productos.sql` se aplica la primera vez que Docker crea el volumen. Usuario, base y puerto: `aulanorte`, `aulanorte`, `5432`. El fichero `data/raw/muestra.tsv.gz` no está en Git: hay que dejarlo ahí antes del `catalogo run`.

La salida estándar es un JSON con las métricas. Los logs van a la salida de error. Sin `CATALOGO_DSN` el proceso sale con código 1. Si falta `--fecha`, argparse sale con código 2. La segunda pasada del mismo fichero deja `escritas` en 0.

```powershell
pytest
ruff check src tests
```

Los tests que hablan con Postgres se saltan si el contenedor no está encendido. El resto corre igual.
