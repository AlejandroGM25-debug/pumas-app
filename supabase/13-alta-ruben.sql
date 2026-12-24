-- PUMA'S BAND · Gestión — alta de Rubén Gandía (24/12/2026, pedido por Alejandro).
-- Inventario + Reuniones (crea y edita actas; borrar solo el admin). Las tareas las maneja todo el equipo.
-- Pegar en Supabase → SQL Editor → Run. Se puede repetir sin problema.
insert into public.equipo (nombre, email, zonas)
values ('Rubén Gandía', 'byneux@gmail.com', array['inventario', 'reuniones'])
on conflict (nombre) do update set email = excluded.email, zonas = excluded.zonas;
