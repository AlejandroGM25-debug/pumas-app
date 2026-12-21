-- PUMA'S BAND · Gestión — avisos en el móvil: lanza la función «avisos» cada minuto.
-- Se pega en Supabase → SQL Editor → Run. Se puede repetir sin problema.
-- Usa la misma clave (x-cron) que el reloj de Google Calendar: la copia de ese reloj, así no hay que escribirla aquí.
create extension if not exists pg_cron with schema pg_catalog;
create extension if not exists pg_net with schema extensions;

do $$
declare clave text;
begin
  select substring(command from '"x-cron"\s*:\s*"([^"]+)"') into clave from cron.job where jobname = 'gcal-cada-hora';
  if clave is null then raise exception 'No encuentro el reloj de Google Calendar (gcal-cada-hora) para copiar su clave.'; end if;
  perform cron.unschedule('avisos-cada-minuto') where exists (select 1 from cron.job where jobname = 'avisos-cada-minuto');
  perform cron.schedule('avisos-cada-minuto', '* * * * *', format(
    $f$select net.http_post(url := 'https://divfflrxfqahttemfsfp.supabase.co/functions/v1/avisos', headers := %L::jsonb, body := '{}'::jsonb)$f$,
    json_build_object('Content-Type', 'application/json', 'x-cron', clave)::text));
end $$;

select jobname, schedule from cron.job where jobname in ('gcal-cada-hora', 'avisos-cada-minuto');
