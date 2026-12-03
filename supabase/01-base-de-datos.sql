-- =====================================================================
-- PUMA'S BAND · Gestión — Paso 2: base de datos, permisos y fotos
-- Se pega entero en Supabase → SQL Editor → Run. Se puede repetir sin
-- romper nada.
-- =====================================================================

-- 1) Equipo: quién entra y en qué zonas puede editar ------------------
create table if not exists public.equipo (
  nombre text primary key,
  email  text unique,
  zonas  text[] not null default '{}'
);

insert into public.equipo (nombre, email, zonas) values
  ('Alejandro Gandía',  'alejandrogandia25@gmail.com', array['tesoreria','admin']),
  ('Roberto Sirvent',   null, array['tesoreria','sanciones']),
  ('Antonio Asensi',    null, array['cuadrantes','tesoreria']),
  ('Vicente Calpena',   null, array['cuadrantes','tesoreria']),
  ('Pablo García',      null, array['cuadrantes','inventario']),
  ('Alejandro Maestre', null, array['cuadrantes','inventario'])
on conflict (nombre) do update set zonas = excluded.zonas;

alter table public.equipo enable row level security;

-- 2) Funciones de ayuda ----------------------------------------------
create or replace function public.mis_zonas() returns text[]
language sql stable security definer set search_path = public as $$
  select coalesce(
    (select zonas from public.equipo
      where lower(email) = lower(auth.jwt() ->> 'email')),
    '{}'::text[])
$$;

create or replace function public.es_miembro() returns boolean
language sql stable security definer set search_path = public as $$
  select cardinality(public.mis_zonas()) > 0
$$;

create or replace function public.tengo(z text) returns boolean
language sql stable security definer set search_path = public as $$
  select z = any(public.mis_zonas()) or 'admin' = any(public.mis_zonas())
$$;

-- Antes de mandar el correo de acceso: ¿este correo está en la lista?
create or replace function public.correo_permitido(correo text) returns boolean
language sql stable security definer set search_path = public as $$
  select exists(select 1 from public.equipo
                 where lower(email) = lower(trim(correo)))
$$;

-- Nombre y zonas de quien ha entrado (para la cabecera de la app)
create or replace function public.yo() returns json
language sql stable security definer set search_path = public as $$
  select json_build_object('nombre', nombre, 'zonas', zonas)
    from public.equipo
   where lower(email) = lower(auth.jwt() ->> 'email')
$$;

revoke all on function public.mis_zonas(), public.es_miembro(), public.tengo(text),
  public.correo_permitido(text), public.yo() from public;
grant execute on function public.correo_permitido(text) to anon, authenticated;
grant execute on function public.mis_zonas(), public.es_miembro(), public.tengo(text),
  public.yo() to authenticated;

-- 3) Tablas de la app (las mismas colecciones que la app de Claude) ----
do $$
declare t text;
begin
  foreach t in array array['actos','musicos','movs','inv','config'] loop
    execute format('create table if not exists public.%I (
                      id   text primary key,
                      data jsonb not null default ''{}''::jsonb,
                      upd  timestamptz not null default now())', t);
    execute format('alter table public.%I enable row level security', t);
    execute format('grant select, insert, update, delete on public.%I to authenticated', t);
    execute format('drop policy if exists leer on public.%I', t);
    execute format('create policy leer on public.%I for select to authenticated
                      using (public.es_miembro())', t);
    execute format('drop policy if exists escribir on public.%I', t);
  end loop;
end $$;

-- Quién puede guardar en cada tabla (leer, pueden todos los del equipo)
create policy escribir on public.actos for all to authenticated
  using      (public.tengo('cuadrantes') or public.tengo('tesoreria'))
  with check (public.tengo('cuadrantes') or public.tengo('tesoreria'));

create policy escribir on public.musicos for all to authenticated
  using      (public.tengo('cuadrantes'))
  with check (public.tengo('cuadrantes'));

-- Movimientos: Tesorería; las multas y tarjetas solo quien pone sanciones
create policy escribir on public.movs for all to authenticated
  using (
    (coalesce(data->>'tipo','') <> 'Multa' and public.tengo('tesoreria'))
    or (data->>'tipo' = 'Multa' and public.tengo('sanciones')))
  with check (
    (coalesce(data->>'tipo','') <> 'Multa' and public.tengo('tesoreria'))
    or (data->>'tipo' = 'Multa' and public.tengo('sanciones')));

create policy escribir on public.inv for all to authenticated
  using      (public.tengo('inventario'))
  with check (public.tengo('inventario'));

-- config (saldos, Google Calendar, versión de datos): cualquiera del equipo
create policy escribir on public.config for all to authenticated
  using (public.es_miembro()) with check (public.es_miembro());

-- 4) Cambios en directo (que todos vean lo que guarda otro sin recargar)
do $$
declare t text;
begin
  foreach t in array array['actos','musicos','movs','inv','config'] loop
    begin
      execute format('alter publication supabase_realtime add table public.%I', t);
    exception when duplicate_object then null;
    end;
  end loop;
end $$;

-- 5) Fotos de tickets y facturas (privadas, máx. 20 MB) -----------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('tickets', 'tickets', false, 20971520,
        array['image/jpeg','image/png','image/webp','image/heic','application/pdf'])
on conflict (id) do nothing;

drop policy if exists "tickets leer"  on storage.objects;
drop policy if exists "tickets subir" on storage.objects;
create policy "tickets leer" on storage.objects for select to authenticated
  using (bucket_id = 'tickets' and public.es_miembro());
create policy "tickets subir" on storage.objects for insert to authenticated
  with check (bucket_id = 'tickets' and public.tengo('tesoreria'));
