select
  pedido_id,
  linea,
  cliente_id,
  code,
  cantidad,
  precio_unit_cents,
  creado_en,
  (creado_en at time zone 'UTC')::date as fecha
from {{ source('raw', 'pedidos') }}
