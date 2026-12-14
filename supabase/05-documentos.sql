-- =====================================================================
-- PUMA'S BAND · Gestión — Presupuestos y contratos
-- Numeración ordenada (sin huecos ni repetidos) y carpeta privada de PDFs.
-- Se pega entero en Supabase → SQL Editor → Run. Se puede repetir sin
-- romper nada (no toca los contadores que ya existan).
-- =====================================================================

-- 1) Contadores: el último número usado de cada serie y año ------------
create table if not exists public.contadores (
  serie  text not null,          -- 'PPTO' (presupuestos) o 'CTO' (contratos)
  anio   int  not null,
  ultimo int  not null default 0,
  primary key (serie, anio)
);
alter table public.contadores enable row level security;
drop policy if exists leer on public.contadores;
create policy leer on public.contadores for select to authenticated using (public.es_miembro());
grant select on public.contadores to authenticated;
grant all on public.contadores to service_role;

-- El último presupuesto hecho a mano en 2026 fue el 112/2026
insert into public.contadores (serie, anio, ultimo) values ('PPTO', 2026, 112)
on conflict (serie, anio) do nothing;

-- Da el siguiente número y lo reserva (solo Cuadrantes, Tesorería o admin)
create or replace function public.siguiente_numero(p_serie text, p_anio int) returns int
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if not (public.tengo('cuadrantes') or public.tengo('tesoreria')) then
    raise exception 'No tienes permiso para numerar documentos';
  end if;
  if p_serie not in ('PPTO', 'CTO') then raise exception 'Serie no válida'; end if;
  insert into public.contadores as c (serie, anio, ultimo) values (p_serie, p_anio, 1)
  on conflict (serie, anio) do update set ultimo = c.ultimo + 1
  returning ultimo into n;
  return n;
end $$;
revoke all on function public.siguiente_numero(text, int) from public;
grant execute on function public.siguiente_numero(text, int) to authenticated;

-- 2) Carpeta privada para presupuestos, contratos y contratos firmados ---
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('documentos', 'documentos', false, 20971520,
        array['application/pdf','image/jpeg','image/png','image/webp','image/heic'])
on conflict (id) do nothing;

drop policy if exists "documentos leer"   on storage.objects;
drop policy if exists "documentos subir"  on storage.objects;
drop policy if exists "documentos cambiar" on storage.objects;
drop policy if exists "documentos borrar" on storage.objects;
create policy "documentos leer" on storage.objects for select to authenticated
  using (bucket_id = 'documentos' and public.es_miembro());
create policy "documentos subir" on storage.objects for insert to authenticated
  with check (bucket_id = 'documentos' and (public.tengo('cuadrantes') or public.tengo('tesoreria')));
create policy "documentos cambiar" on storage.objects for update to authenticated
  using (bucket_id = 'documentos' and (public.tengo('cuadrantes') or public.tengo('tesoreria')));
create policy "documentos borrar" on storage.objects for delete to authenticated
  using (bucket_id = 'documentos' and (public.tengo('cuadrantes') or public.tengo('tesoreria')));
