"""Genera tarifa, clientes y pedidos simulados sobre el catálogo cargado.

Misma semilla → mismos datos. Pensado para el modelo dimensional (semana 7).
"""

from __future__ import annotations

import argparse
import os
import random
from datetime import UTC, date, datetime, timedelta

import psycopg


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="generar_pedidos")
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--dias", type=int, default=14)
    parser.add_argument("--clientes", type=int, default=8)
    parser.add_argument("--pedidos-por-dia", type=int, default=5)
    args = parser.parse_args(argv)

    dsn = os.environ.get("CATALOGO_DSN")
    if not dsn:
        raise SystemExit("Falta CATALOGO_DSN")

    with psycopg.connect(dsn) as conn:
        generar(conn, args.semilla, args.dias, args.clientes, args.pedidos_por_dia)
    return 0


def generar(
    conn: psycopg.Connection,
    semilla: int,
    dias: int,
    n_clientes: int,
    pedidos_por_dia: int,
) -> dict[str, int]:
    rng = random.Random(semilla)
    codes = [
        row[0] for row in conn.execute("select code from productos order by code").fetchall()
    ]
    if not codes:
        raise ValueError("No hay productos en la tabla productos. Carga el catálogo antes.")

    with conn.transaction():
        conn.execute("delete from pedidos")
        conn.execute("delete from tarifas")
        conn.execute("delete from clientes")

        tarifas = {}
        for code in codes:
            precio = rng.randint(80, 2500)
            tarifas[code] = precio
            conn.execute(
                "insert into tarifas (code, precio_cents, actualizado_en) values (%s, %s, %s)",
                (code, precio, date(2026, 12, 1)),
            )

        clientes = []
        for i in range(1, n_clientes + 1):
            cliente_id = f"C{i:03d}"
            nombre = f"Cliente {i}"
            clientes.append(cliente_id)
            conn.execute(
                "insert into clientes (cliente_id, nombre) values (%s, %s)",
                (cliente_id, nombre),
            )

        pedido_id = 1
        lineas = 0
        inicio = date(2026, 12, 1)
        for dia in range(dias):
            dia_pedido = inicio + timedelta(days=dia)
            for _ in range(pedidos_por_dia):
                cliente_id = rng.choice(clientes)
                n_lineas = rng.randint(1, 4)
                hora = rng.randint(8, 21)
                minuto = rng.randint(0, 59)
                creado = datetime(
                    dia_pedido.year,
                    dia_pedido.month,
                    dia_pedido.day,
                    hora,
                    minuto,
                    tzinfo=UTC,
                )
                for linea in range(1, n_lineas + 1):
                    if rng.random() < 0.01:
                        code = "CODE_INEXISTENTE"
                        precio = rng.randint(100, 500)
                    else:
                        code = rng.choice(codes)
                        precio = tarifas[code]
                        if rng.random() < 0.10:
                            precio = max(1, int(precio * 0.9))
                    cantidad = rng.randint(1, 5)
                    conn.execute(
                        """
                        insert into pedidos (
                          pedido_id, linea, cliente_id, code, cantidad,
                          precio_unit_cents, creado_en
                        ) values (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (pedido_id, linea, cliente_id, code, cantidad, precio, creado),
                    )
                    lineas += 1
                pedido_id += 1

    return {
        "tarifas": len(tarifas),
        "clientes": n_clientes,
        "pedidos": pedido_id - 1,
        "lineas": lineas,
    }


if __name__ == "__main__":
    raise SystemExit(main())
