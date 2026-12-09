select
  code,
  product_name,
  brands,
  last_modified_t,
  to_timestamp(last_modified_t) as last_modified_at,
  nutriscore_grade
from {{ source('raw', 'productos') }}
