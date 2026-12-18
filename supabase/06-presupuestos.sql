-- PUMA'S BAND · Gestión — presupuestos que todavía no son acto (pestaña «Presupuestos»).
-- Pegar entero en Supabase → SQL Editor → Run. Se puede ejecutar más de una vez sin problema.

create table if not exists public.presupuestos (
  id   text primary key,
  data jsonb not null default '{}'::jsonb,
  upd  timestamptz not null default now());

alter table public.presupuestos enable row level security;
grant select, insert, update, delete on public.presupuestos to authenticated;
grant all on public.presupuestos to service_role;

-- Leer: todo el equipo. Crear y cambiar: quien lleva Cuadrantes o Tesorería.
drop policy if exists leer on public.presupuestos;
create policy leer on public.presupuestos for select to authenticated
  using (public.es_miembro());
drop policy if exists escribir on public.presupuestos;
create policy escribir on public.presupuestos for all to authenticated
  using      (public.tengo('cuadrantes') or public.tengo('tesoreria'))
  with check (public.tengo('cuadrantes') or public.tengo('tesoreria'));

-- Que todos vean al momento lo que guarda otro
do $$
begin
  alter publication supabase_realtime add table public.presupuestos;
exception when duplicate_object then null;
end $$;

-- Comprobación: debe salir una fila con «presupuestos»
select tablename from pg_tables where schemaname = 'public' and tablename = 'presupuestos';
