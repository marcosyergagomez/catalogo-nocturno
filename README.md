# catalogo-nocturno

![CI](https://github.com/marcosyergagomez/catalogo-nocturno/actions/workflows/ci.yml/badge.svg)

Carga nocturna de un catálogo de productos. Lee el export de Open Food Facts (TSV comprimido con gzip), se queda con España, valida cada fila y carga las válidas en Postgres. Si el mismo fichero se procesa otra vez, no duplica productos ni pisa una versión vieja sobre una más nueva. Las filas malas no se tiran: van a un JSONL de cuarentena, con el motivo.

Los pedidos y la tarifa de la tienda son **simulados** (ningún dato abierto publica ventas reales de un supermercado). El catálogo sí es real. Datos de producto © Open Food Facts, contribuyentes; disponibles bajo [ODbL](https://opendatacommons.org/licenses/odbl/).

Python 3.12 o superior. En ejecución hace falta `psycopg`. Para desarrollar, `pytest` y `ruff`. Para el proyecto dbt, `dbt-postgres`.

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

## Modelo dimensional

Granos:

- `fct_ventas`: una línea de pedido `(pedido_id, linea)`.
- `dim_producto`: un producto (`code`), SCD1.
- `dim_cliente`: un cliente.
- `dim_fecha`: un día civil.

```mermaid
erDiagram
    dim_producto ||--o{ fct_ventas : producto_key
    dim_cliente  ||--o{ fct_ventas : cliente_key
    dim_fecha    ||--o{ fct_ventas : fecha_key
    fct_ventas {
      int pedido_id
      int linea
      int cantidad
      int importe_cents
    }
    dim_producto {
      int producto_key
      string code
      string product_name
    }
```

Capas: raw (`productos`, `tarifas`, `clientes`, `pedidos`) → staging (`stg_*` en dbt) → marts (`dim_*`, `fct_ventas`). La tarifa es de la tienda: el export de Open Food Facts no trae precio.

## Qué está hecho

- Pipeline OFF: extraer, validar, cuarentena, upsert, métricas (`filtradas` incluidas).
- Configuración por entorno, logs y CLI `catalogo run`.
- CI con Postgres, ruff y pytest.
- Generador reproducible `scripts/generar_pedidos.py` (tarifa + pedidos).
- SQL raw y marts (`sql/002`, `sql/003`) y carga a mano en `catalogo.modelado`.
- Proyecto dbt en `transform/` (`dbt_project.yml`, `profiles.yml.example`, staging y marts).
- Muestra pequeña en `data/raw/muestra.tsv.gz` para clonar y probar sin el export completo.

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
catalogo run --fichero data/raw/muestra.tsv.gz --fecha 2026-12-09
```

Si el volumen de Postgres ya existía antes de añadir `002`/`003`, aplica el SQL a mano:

```powershell
Get-Content sql/002_crear_raw_ventas.sql, sql/003_crear_marts.sql | docker exec -i aulanorte-pg psql -U aulanorte -d aulanorte
```

Generar ventas y construir el modelo a mano:

```powershell
python -m catalogo.generar_pedidos --semilla 42 --dias 14 --clientes 8
python -c "import os, psycopg; from datetime import date; from catalogo.modelado import *; conn=psycopg.connect(os.environ['CATALOGO_DSN']); cargar_dim_producto(conn); cargar_dim_cliente(conn); cargar_dim_fecha(conn, date(2026,12,1), date(2026,12,31)); print(reconstruir_fct_ventas(conn))"
```


dbt (perfil fuera del repo):

```powershell
pip install dbt-postgres
# Copia transform/profiles.yml.example a $HOME/.dbt/profiles.yml
$env:CATALOGO_PG_PASSWORD = "aulanorte"
cd transform
dbt debug
dbt run
```

```powershell
pytest
ruff check src tests scripts
```

Los tests que hablan con Postgres se saltan si el contenedor no está encendido.

## Qué falta

El export completo no se sube a Git. `--fecha` se valida y queda en el log; todavía no filtra filas. En dbt faltan tests genéricos, snapshot SCD2 e incremental (semanas 9–10).
