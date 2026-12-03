-- PUMA'S BAND · Gestión — copia automática de Google Calendar cada hora (minuto 7)
-- Se pega en Supabase → SQL Editor → Run. Se puede repetir sin problema.
-- El valor de x-cron es el mismo que el secreto CRON_SECRET de las Edge Functions (no se guarda aquí).
create extension if not exists pg_cron with schema pg_catalog;
create extension if not exists pg_net with schema extensions;

select cron.unschedule('gcal-cada-hora')
 where exists (select 1 from cron.job where jobname = 'gcal-cada-hora');

select cron.schedule('gcal-cada-hora', '7 * * * *', $$
  select net.http_post(
    url     := 'https://divfflrxfqahttemfsfp.supabase.co/functions/v1/gcal',
    headers := '{"Content-Type":"application/json","x-cron":"PEGAR_AQUI_EL_CRON_SECRET"}'::jsonb,
    body    := '{}'::jsonb)
$$);
