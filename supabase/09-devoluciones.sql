-- PUMA'S BAND · Gestión — compras adelantadas: solo quien lleva «Devoluciones» (y el admin) marca una compra como devuelta.
-- Decidido por Alejandro el 21/12/2026: cualquiera de Tesorería apunta la compra («Lo pagó de su bolsillo», queda Pendiente);
-- solo Roberto Sirvent, Vicente Calpena y el admin la marcan como devuelta o le cambian ese estado.
-- Se pega en Supabase → SQL Editor → Run. Se puede repetir sin problema.

-- 1) La zona nueva para Roberto y Vicente (public.tengo() ya da todo al admin)
update public.equipo set zonas = array(select distinct unnest(zonas || array['devoluciones']))
 where nombre in ('Roberto Sirvent', 'Vicente Calpena');

-- 2) La regla en la base de datos
create or replace function public.movs_devolucion() returns trigger
language plpgsql security definer set search_path = public as $$
declare antes jsonb;
begin
  if coalesce(auth.role(), '') = 'service_role' or public.tengo('devoluciones') then
    return case when tg_op = 'DELETE' then old else new end;
  end if;
  if tg_op = 'DELETE' then
    if coalesce(old.data->>'devEstado', '') = 'Devuelto' then
      raise exception 'Solo quien lleva Devoluciones puede borrar una compra ya devuelta.' using errcode = '42501';
    end if;
    return old;
  end if;
  if tg_op = 'UPDATE' then antes := old.data; else select data into antes from public.movs where id = new.id; end if;
  -- lo que toca la devolución: solo se vigila si antes o después está «Devuelto»
  if (coalesce(new.data->>'devEstado', '') = 'Devuelto' or coalesce(antes->>'devEstado', '') = 'Devuelto')
     and (coalesce(new.data->>'devEstado', '') is distinct from coalesce(antes->>'devEstado', '')
       or coalesce(new.data->>'devCuenta', '') is distinct from coalesce(antes->>'devCuenta', '')
       or coalesce(new.data->>'devFecha', '') is distinct from coalesce(antes->>'devFecha', '')
       or coalesce(new.data->>'pagadoPor', '') is distinct from coalesce(antes->>'pagadoPor', '')
       or coalesce(new.data->>'importe', '') is distinct from coalesce(antes->>'importe', '')) then
    raise exception 'Solo quien lleva Devoluciones puede marcar una compra como devuelta o cambiar su devolución.' using errcode = '42501';
  end if;
  return new;
end $$;

drop trigger if exists movs_devolucion on public.movs;
create trigger movs_devolucion before insert or update or delete on public.movs
  for each row execute function public.movs_devolucion();

select nombre, zonas from public.equipo where nombre in ('Roberto Sirvent', 'Vicente Calpena');
