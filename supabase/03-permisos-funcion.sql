-- PUMA'S BAND · Gestión — permisos para la función «gcal» (usuario interno service_role).
-- Se ejecutó el 3-dic-2026 en Supabase → SQL Editor.
grant usage on schema public to service_role;
grant all on public.equipo, public.actos, public.musicos, public.movs, public.inv, public.config to service_role;
