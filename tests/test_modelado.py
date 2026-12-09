"""Generador reproducible y carga dimensional contra Postgres."""

import os
from datetime import date
from pathlib import Path

import psycopg
import pytest

from catalogo.cargar import cargar_lote
from catalogo.generar_pedidos import generar
from catalogo.modelado import (
    cargar_dim_cliente,
    cargar_dim_fecha,
    cargar_dim_producto,
    reconstruir_fct_ventas,
)

DSN = os.environ.get(
    "CATALOGO_TEST_DSN",
    "postgresql://aulanorte:aulanorte@localhost:5432/aulanorte",
)
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def conn():
    try:
        connection = psycopg.connect(DSN, autocommit=True)
    except psycopg.OperationalError as error:
        pytest.skip(f"Postgres no disponible ({error})")

    for nombre in (
        "fct_ventas",
        "dim_fecha",
        "dim_cliente",
        "dim_producto",
        "pedidos",
        "tarifas",
        "clientes",
        "productos",
    ):
        connection.execute(f"drop table if exists {nombre} cascade")
    for sql in (
        "001_crear_productos.sql",
        "002_crear_raw_ventas.sql",
        "003_crear_marts.sql",
    ):
        connection.execute((ROOT / "sql" / sql).read_text(encoding="utf-8"))

    cargar_lote(
        connection,
        [
            {
                "code": "8410000000001",
                "product_name": "Leche entera",
                "brands": "Granja",
                "last_modified_t": 1_774_000_000,
                "nutriscore_grade": "b",
            },
            {
                "code": "8410000000002",
                "product_name": "Yogur",
                "brands": "Lacteos",
                "last_modified_t": 1_774_000_001,
                "nutriscore_grade": "a",
            },
        ],
    )
    yield connection
    connection.close()


def test_generador_misma_semilla_repite(conn):
    a = generar(conn, semilla=42, dias=3, n_clientes=4, pedidos_por_dia=2)
    filas_a = conn.execute(
        "select pedido_id, linea, code, cantidad, precio_unit_cents "
        "from pedidos order by pedido_id, linea"
    ).fetchall()
    b = generar(conn, semilla=42, dias=3, n_clientes=4, pedidos_por_dia=2)
    filas_b = conn.execute(
        "select pedido_id, linea, code, cantidad, precio_unit_cents "
        "from pedidos order by pedido_id, linea"
    ).fetchall()
    assert a == b
    assert filas_a == filas_b
    assert a["pedidos"] == 6
    assert a["tarifas"] == 2


def test_modelado_estrella(conn):
    generar(conn, semilla=7, dias=2, n_clientes=3, pedidos_por_dia=2)
    assert cargar_dim_producto(conn) == 2
    assert cargar_dim_cliente(conn) == 3
    assert cargar_dim_fecha(conn, date(2026, 12, 1), date(2026, 12, 14)) >= 14
    n = reconstruir_fct_ventas(conn)
    assert n > 0
    assert conn.execute("select count(*) from fct_ventas").fetchone()[0] == n
