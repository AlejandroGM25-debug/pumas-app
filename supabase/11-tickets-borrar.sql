-- PUMA'S BAND · Gestión — permitir borrar tickets de compras subidos por error (22/12/2026, pedido por Alejandro).
-- Quien lleva Contabilidad (zona «tesoreria») puede borrar archivos del almacén «tickets».
-- Pegar en Supabase → SQL Editor → Run. Se puede repetir sin problema.
drop policy if exists "tickets borrar" on storage.objects;
create policy "tickets borrar" on storage.objects for delete to authenticated
  using (bucket_id = 'tickets' and public.tengo('tesoreria'));

-- Comprobación: debe salir «tickets borrar»
select policyname from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname like 'tickets%';
