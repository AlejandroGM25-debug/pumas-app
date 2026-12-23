-- PUMA'S BAND · Gestión — zona «repertorio» y alta de Alejandro Abellán (23/12/2026, pedido por Alejandro).
-- Quien lleva «repertorio» (sin Cuadrantes) puede cambiar SOLO el repertorio de los actos; no puede crear ni borrar actos.
-- Pegar en Supabase → SQL Editor → Run. Se puede repetir sin problema.

-- 1) Alta: Inventario y Repertorio
insert into public.equipo (nombre, email, zonas)
values ('Alejandro Abellán', 'abellan889o@gmail.com', array['inventario', 'repertorio'])
on conflict (nombre) do update set email = excluded.email, zonas = excluded.zonas;

-- 2) Permiso para cambiar actos a quien lleva «repertorio»
drop policy if exists repertorio on public.actos;
create policy repertorio on public.actos for update to authenticated
  using (public.tengo('repertorio')) with check (public.tengo('repertorio'));

-- 3) …pero solo el repertorio (y la marca de quién y cuándo cambió)
create or replace function public.actos_solo_repertorio() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if coalesce(auth.role(), '') = 'service_role' or public.tengo('cuadrantes') or public.tengo('tesoreria') then
    return new;
  end if;
  if (old.data - array['repertorio', 'upd', 'updT', 'updPor']) is distinct from (new.data - array['repertorio', 'upd', 'updT', 'updPor']) then
    raise exception 'Solo puedes cambiar el repertorio del acto.' using errcode = '42501';
  end if;
  return new;
end $$;
drop trigger if exists actos_solo_repertorio on public.actos;
create trigger actos_solo_repertorio before update on public.actos
  for each row execute function public.actos_solo_repertorio();

-- Comprobación: debe salir Alejandro Abellán con inventario y repertorio
select nombre, email, zonas from public.equipo where nombre = 'Alejandro Abellán';
