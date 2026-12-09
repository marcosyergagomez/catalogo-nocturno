select
  row_number() over (order by code) as producto_key,
  code,
  product_name,
  brands,
  nutriscore_grade,
  upper(coalesce(nutriscore_grade, 'sin_nutri')) as categoria
from {{ ref('stg_productos') }}
