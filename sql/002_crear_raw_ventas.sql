-- Capas raw para el modelo de ventas (semana 7).
-- La tarifa es de la tienda (simulada); el catálogo no trae precio.

create table if not exists tarifas (
  code text primary key references productos (code),
  precio_cents integer not null check (precio_cents > 0),
  actualizado_en date not null
);

create table if not exists clientes (
  cliente_id text primary key,
  nombre text not null
);

create table if not exists pedidos (
  pedido_id integer not null,
  linea integer not null,
  cliente_id text not null references clientes (cliente_id),
  code text not null,
  cantidad integer not null check (cantidad > 0),
  precio_unit_cents integer not null check (precio_unit_cents > 0),
  creado_en timestamptz not null,
  primary key (pedido_id, linea)
);

create index if not exists pedidos_creado_en_idx on pedidos (creado_en);
create index if not exists pedidos_code_idx on pedidos (code);
