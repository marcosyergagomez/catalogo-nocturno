select
  cliente_id,
  nombre
from {{ source('raw', 'clientes') }}
