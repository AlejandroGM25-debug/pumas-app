-- PUMA'S BAND · Gestión — facturas (Tesorería › Facturas).
-- Pegar entero en Supabase → SQL Editor → Run. Se puede ejecutar más de una vez sin problema.

-- 1) Tabla de facturas: leer, todo el equipo; crear y cambiar, Cuadrantes o Tesorería
create table if not exists public.facturas (
  id   text primary key,
  data jsonb not null default '{}'::jsonb,
  upd  timestamptz not null default now());
alter table public.facturas enable row level security;
grant select, insert, update, delete on public.facturas to authenticated;
grant all on public.facturas to service_role;
drop policy if exists leer on public.facturas;
create policy leer on public.facturas for select to authenticated using (public.es_miembro());
drop policy if exists escribir on public.facturas;
create policy escribir on public.facturas for all to authenticated
  using      (public.tengo('cuadrantes') or public.tengo('tesoreria'))
  with check (public.tengo('cuadrantes') or public.tengo('tesoreria'));
do $$ begin
  alter publication supabase_realtime add table public.facturas;
exception when duplicate_object then null; end $$;

-- 2) Numeración: serie FAC, vuelve a 1 cada año. La última hecha a mano en 2026 fue la Nº 22
insert into public.contadores (serie, anio, ultimo) values ('FAC', 2026, 22)
on conflict (serie, anio) do nothing;

create or replace function public.siguiente_numero(p_serie text, p_anio int) returns int
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if not (public.tengo('cuadrantes') or public.tengo('tesoreria')) then
    raise exception 'No tienes permiso para numerar documentos';
  end if;
  if p_serie not in ('PPTO', 'CTO', 'FAC') then raise exception 'Serie no válida'; end if;
  insert into public.contadores as c (serie, anio, ultimo) values (p_serie, p_anio, 1)
  on conflict (serie, anio) do update set ultimo = c.ultimo + 1
  returning ultimo into n;
  return n;
end $$;
revoke all on function public.siguiente_numero(text, int) from public;
grant execute on function public.siguiente_numero(text, int) to authenticated;

-- 3) El IBAN de las facturas se guarda en la base de datos privada (config/agrupacion),
--    nunca en el código. Se pone desde la app: «Datos de la agrupación», o con:
-- update public.config set data = data || jsonb_build_object('iban', 'ES.. .... ....', 'banco', 'CAJAMAR') where id = 'agrupacion';

-- Comprobación: debe salir «facturas» y el contador FAC 2026 = 22
select 'facturas' as tabla, exists(select 1 from pg_tables where schemaname='public' and tablename='facturas') as creada,
       (select ultimo from public.contadores where serie='FAC' and anio=2026) as ultima_factura_2026;
