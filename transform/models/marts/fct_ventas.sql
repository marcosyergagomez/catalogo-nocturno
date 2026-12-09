-- Grano: una línea de pedido (pedido_id, linea).
select
  p.pedido_id,
  p.linea,
  d.producto_key,
  c.cliente_key,
  (
    extract(year from p.creado_en) * 10000
    + extract(month from p.creado_en) * 100
    + extract(day from p.creado_en)
  )::integer as fecha_key,
  p.cantidad,
  p.precio_unit_cents,
  p.cantidad * p.precio_unit_cents as importe_cents,
  p.creado_en
from {{ ref('stg_pedidos') }} p
left join {{ ref('dim_producto') }} d on d.code = p.code
left join {{ ref('dim_cliente') }} c on c.cliente_id = p.cliente_id
