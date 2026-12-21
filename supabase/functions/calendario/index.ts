// @ts-nocheck
// PUMA'S BAND · Gestión — Edge Function «calendario»: lo que hay que pasar de la app a Google Calendar.
// La llama el script de Google «Calendario.gs» (en la cuenta pumasbandcalendar) cada 10 minutos, con la cabecera
// x-cal = secreto CAL_SECRET. «Verify JWT» va desactivado: la función comprueba ella misma el secreto.
//   { accion: 'pendientes' } → { crear: [...], cambiar: [...], cancelar: [idsDeEvento] }
//   { accion: 'hecho', hechos: [{ id, gcal, gupd, gcalH }], cancelados: [idsDeEvento] } → guarda que ya está en el calendario
// Reglas (decididas por Alejandro el 21/12/2026):
//   - Se crean en el calendario los actos creados en la app desde ese día (tienen «creado») que aún no están allí.
//   - Si en la app cambia el nombre, la fecha, la hora, el estado o el pueblo de un acto que está en el calendario, se cambia allí.
//   - Cancelado o borrado en la app → «CANCELADO» delante del título del evento (no se borra).
import { createClient } from 'npm:@supabase/supabase-js@2';

// ===== Lógica (sin dependencias; se prueba con tools/prueba_calendario.mjs) =====
const calHash = (a) => [a.titulo || '', a.fecha || '', a.hora || '', a.estado || '', a.pueblo || ''].join('|');
const CAMPOS = ['titulo', 'fecha', 'hora', 'estado', 'pueblo'];
// la hora del acto se escribe libre en la app («11:30, tras la misa»): al calendario solo va la hora («11:30»), o nada si no hay
const horaDe = (t) => { const m = String(t || '').match(/(\d{1,2})(?:[:.h](\d{2}))?/); if (!m || +m[1] > 23 || +(m[2] || 0) > 59) return ''; return String(m[1]).padStart(2, '0') + ':' + (m[2] || '00'); };
const vista = (a) => ({ id: a.id, titulo: a.titulo || 'Acto', fecha: a.fecha, hora: horaDe(a.hora), estado: a.estado || 'Pendiente', pueblo: a.pueblo || '', lugar: a.lugar || '', h: calHash(a) });

function pendientes(actos, calsync, TODAY) {
  const crear = [], cambiar = [];
  for (const a of actos) {
    if (!a.fecha) continue;
    if (!a.gcal) {
      if (a.creado && a.fecha >= TODAY && a.estado !== 'Cancelado') crear.push(vista(a));
      continue;
    }
    // solo lo que cambió una persona en la app (updT === upd) y no coincide con lo que tiene el calendario
    if (!a.gcalH || a.updT !== a.upd || calHash(a) === a.gcalH) continue;
    const antes = a.gcalH.split('|'), cambios = {};
    CAMPOS.forEach((k, i) => { if (k === 'hora' ? horaDe(a.hora) !== horaDe(antes[i]) : (a[k] || '') !== (antes[i] || '')) cambios[k] = true; });
    if (a.fecha < TODAY && (antes[1] || '') < TODAY) continue; // actos ya pasados: no se toca el calendario
    cambiar.push({ ...vista(a), gcal: a.gcal, cambios, antes: { titulo: antes[0] || '', fecha: antes[1] || '', hora: horaDe(antes[2]), estado: antes[3] || '' } });
  }
  return { crear, cambiar, cancelar: [...new Set(calsync.cancelar || [])] };
}

// ===== Servidor =====
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json' } });
function claveSecreta() {
  try { const k = JSON.parse(Deno.env.get('SUPABASE_SECRET_KEYS') || '{}'); if (k.default) return k.default; } catch (_) { /* nada */ }
  return Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
}
const hoyMadrid = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid' }).format(new Date());

Deno.serve(async (req) => {
  try {
    const sec = Deno.env.get('CAL_SECRET');
    if (!sec || req.headers.get('x-cal') !== sec) return json({ error: 'No autorizado' }, 401);
    const db = createClient(Deno.env.get('SUPABASE_URL'), claveSecreta(), { auth: { persistSession: false } });
    const body = await req.json().catch(() => ({}));
    const { data: cs } = await db.from('config').select('data').eq('id', 'calsync').maybeSingle();
    const calsync = cs?.data || {};

    if (body.accion === 'pendientes') {
      const actos = [];
      for (let from = 0; ; from += 1000) {
        const { data, error } = await db.from('actos').select('id,data').range(from, from + 999);
        if (error) throw error;
        for (const x of data) actos.push({ ...x.data, id: x.id });
        if (data.length < 1000) break;
      }
      return json(pendientes(actos, calsync, hoyMadrid()));
    }

    if (body.accion === 'hecho') {
      const hechos = Array.isArray(body.hechos) ? body.hechos : [];
      for (const h of hechos) {
        if (!h?.id || !h.gcal) continue;
        const { data: row } = await db.from('actos').select('data').eq('id', h.id).maybeSingle();
        if (!row) continue;
        // no se toca data.upd: así no parece un cambio de nadie y no salta la campanita
        const data = { ...row.data, gcal: String(h.gcal), gupd: String(h.gupd || ''), gcalH: String(h.gcalH || '') };
        const { error } = await db.from('actos').upsert({ id: h.id, data, upd: new Date().toISOString() });
        if (error) throw error;
      }
      const hechosCanc = new Set(Array.isArray(body.cancelados) ? body.cancelados.map(String) : []);
      if (hechosCanc.size) {
        const resto = (calsync.cancelar || []).filter((x) => !hechosCanc.has(String(x)));
        const { error } = await db.from('config').upsert({ id: 'calsync', data: { ...calsync, cancelar: resto, ultimo: Date.now() }, upd: new Date().toISOString() });
        if (error) throw error;
      }
      return json({ ok: true, guardados: hechos.length, cancelados: hechosCanc.size });
    }
    return json({ error: 'Acción desconocida' }, 400);
  } catch (e) {
    return json({ error: String(e?.message || e) }, 500);
  }
});
