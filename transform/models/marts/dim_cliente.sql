select
  row_number() over (order by cliente_id) as cliente_key,
  cliente_id,
  nombre
from {{ ref('stg_clientes') }}
