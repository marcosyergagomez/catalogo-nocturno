"""Carga a mano de dimensiones y hechos (semana 7), antes de dbt."""

from __future__ import annotations

from datetime import date, timedelta

import psycopg

FESTIVOS_ES = {
    date(2026, 1, 1),
    date(2026, 1, 6),
    date(2026, 5, 1),
    date(2026, 8, 15),
    date(2026, 10, 12),
    date(2026, 11, 1),
    date(2026, 12, 6),
    date(2026, 12, 8),
    date(2026, 12, 25),
}


def cargar_dim_producto(conn: psycopg.Connection) -> int:
    """SCD1 por code: inserta nuevos y actualiza nombre/marca/nutriscore/categoría."""
    filas = conn.execute(
        """
        select p.code, p.product_name, p.brands, p.nutriscore_grade
        from productos p
        order by p.code
        """
    ).fetchall()
    escritas = 0
    with conn.transaction():
        for code, nombre, brands, nutri in filas:
            categoria = (nutri or "sin_nutri").upper()
            existe = conn.execute(
                "select producto_key from dim_producto where code = %s",
                (code,),
            ).fetchone()
            if existe is None:
                conn.execute(
                    """
                    insert into dim_producto (
                      code, product_name, brands, nutriscore_grade, categoria
                    ) values (%s, %s, %s, %s, %s)
                    """,
                    (code, nombre, brands, nutri, categoria),
                )
            else:
                conn.execute(
                    """
                    update dim_producto
                    set product_name = %s,
                        brands = %s,
                        nutriscore_grade = %s,
                        categoria = %s
                    where code = %s
                    """,
                    (nombre, brands, nutri, categoria, code),
                )
            escritas += 1
    return escritas


def cargar_dim_cliente(conn: psycopg.Connection) -> int:
    filas = conn.execute(
        "select cliente_id, nombre from clientes order by cliente_id"
    ).fetchall()
    escritas = 0
    with conn.transaction():
        for cliente_id, nombre in filas:
            existe = conn.execute(
                "select cliente_key from dim_cliente where cliente_id = %s",
                (cliente_id,),
            ).fetchone()
            if existe is None:
                conn.execute(
                    "insert into dim_cliente (cliente_id, nombre) values (%s, %s)",
                    (cliente_id, nombre),
                )
            else:
                conn.execute(
                    "update dim_cliente set nombre = %s where cliente_id = %s",
                    (nombre, cliente_id),
                )
            escritas += 1
    return escritas


def cargar_dim_fecha(conn: psycopg.Connection, inicio: date, fin: date) -> int:
    escritas = 0
    with conn.transaction():
        dia = inicio
        while dia <= fin:
            fecha_key = dia.year * 10000 + dia.month * 100 + dia.day
            conn.execute(
                """
                insert into dim_fecha (
                  fecha_key, fecha, anio, mes, dia, dia_semana, es_festivo
                ) values (%s, %s, %s, %s, %s, %s, %s)
                on conflict (fecha_key) do update set
                  es_festivo = excluded.es_festivo
                """,
                (
                    fecha_key,
                    dia,
                    dia.year,
                    dia.month,
                    dia.day,
                    dia.isoweekday(),
                    dia in FESTIVOS_ES,
                ),
            )
            escritas += 1
            dia += timedelta(days=1)
    return escritas


def reconstruir_fct_ventas(conn: psycopg.Connection) -> int:
    """Recarga completa: grano (pedido_id, linea), left join a dimensiones."""
    with conn.transaction():
        conn.execute("delete from fct_ventas")
        conn.execute(
            """
            insert into fct_ventas (
              pedido_id, linea, producto_key, cliente_key, fecha_key,
              cantidad, precio_unit_cents, importe_cents, creado_en
            )
            select
              p.pedido_id,
              p.linea,
              d.producto_key,
              c.cliente_key,
              (extract(year from p.creado_en) * 10000
               + extract(month from p.creado_en) * 100
               + extract(day from p.creado_en))::integer as fecha_key,
              p.cantidad,
              p.precio_unit_cents,
              p.cantidad * p.precio_unit_cents as importe_cents,
              p.creado_en
            from pedidos p
            left join dim_producto d on d.code = p.code
            left join dim_cliente c on c.cliente_id = p.cliente_id
            """
        )
        total = conn.execute("select count(*) from fct_ventas").fetchone()[0]
    return int(total)
