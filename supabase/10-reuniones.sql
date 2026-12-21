-- PUMA'S BAND · Gestión — actas de las reuniones (pestaña «Reuniones»).
-- Decidido por Alejandro el 22/12/2026: las actas las puede crear y editar toda la directiva (cualquiera que entra en la app).
-- Pegar entero en Supabase → SQL Editor → Run. Se puede ejecutar más de una vez sin problema.

create table if not exists public.reuniones (
  id   text primary key,
  data jsonb not null default '{}'::jsonb,
  upd  timestamptz not null default now());
alter table public.reuniones enable row level security;
grant select, insert, update, delete on public.reuniones to authenticated;
grant all on public.reuniones to service_role;

drop policy if exists leer on public.reuniones;
create policy leer on public.reuniones for select to authenticated
  using (public.es_miembro());
drop policy if exists escribir on public.reuniones;
create policy escribir on public.reuniones for all to authenticated
  using      (public.es_miembro())
  with check (public.es_miembro());

-- Que todos vean al momento lo que guarda otro
do $$ begin
  alter publication supabase_realtime add table public.reuniones;
exception when duplicate_object then null; end $$;

-- Comprobación: debe salir una fila con «reuniones»
select tablename from pg_tables where schemaname = 'public' and tablename = 'reuniones';
