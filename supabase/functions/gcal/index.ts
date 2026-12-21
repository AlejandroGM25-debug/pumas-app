// @ts-nocheck
// PUMA'S BAND · Gestión — Edge Function «gcal»: copia Google Calendar en la app cada hora.
// Desde el 21/12/2026 la app también escribe en el calendario (función «calendario» + script de Google):
// aquí se lee «CANCELADO» delante del título y se guarda gcalH para no confundir lo que escribe la app con un cambio en Google.
import { createClient } from 'npm:@supabase/supabase-js@2';

// ===== Lógica de Google Calendar → app (misma que la app de Claude), sin dependencias =====
const PUE_ALIAS = { 'monforte del cid': 'monforte', 'crevillent': 'crevillente', 'hondon nieves': 'hondon de las nieves', 'elx': 'elche', 'vila': 'villajoyosa', 'la vila joiosa': 'villajoyosa', 'villajoyosa': 'villajoyosa', 'sant joan': 'san juan', 'mutxamel': 'muchamiel' };
const pueKey = (p) => { const k = String(p || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim(); return PUE_ALIAS[k] || k; };
const gNorm = (x) => String(x || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const STOP = ['posible', 'contrato', 'ayuntamiento', 'ayto', 'ayt', 'charanga', 'grupos', 'manana', 'tarde', 'noche', 'del', 'las', 'los', 'con', 'para'];
const gToks = (x) => new Set(gNorm(x).split(/[^a-z0-9]+/).filter((w) => w.length >= 3 && !STOP.includes(w)));
function gSim(a, b) { const A = gToks(a), B = gToks(b); if (!A.size || !B.size) return 0; let n = 0; for (const w of A) if (B.has(w)) n++; return n / Math.min(A.size, B.size); }
const p2 = (n) => String(n).padStart(2, '0');
function gTipo(t) { const x = gNorm(t); return /despedida|boda|cumple|comunion|privad|bautizo/.test(x) ? 'Boda / evento privado' : /procesi/.test(x) ? 'Procesión' : /ofrenda/.test(x) ? 'Ofrenda' : /hoguer/.test(x) ? 'Hogueras' : /tardeo/.test(x) ? 'Tardeo' : /desfile|entrada|retreta|entraeta/.test(x) ? 'Desfile' : /moros|cristian|bandera|embajada|diana|alardo|capitan/.test(x) ? 'Moros y Cristianos' : /pasacall|acompa/.test(x) ? 'Pasacalles' : 'Otro'; }
// Lo que el calendario sabe de un acto. Si en la app cambia, la función «calendario» lo lleva a Google.
// la hora del acto se escribe libre en la app («11:30, tras la misa»): si el calendario trae la misma hora, se conserva el texto de la app
const horaDe = (t) => { const m = String(t || '').match(/(\d{1,2})(?:[:.h](\d{2}))?/); if (!m || +m[1] > 23 || +(m[2] || 0) > 59) return ''; return String(m[1]).padStart(2, '0') + ':' + (m[2] || '00'); };
const calHash = (a) => [a.titulo || '', a.fecha || '', a.hora || '', a.estado || '', a.pueblo || ''].join('|');
const startDate = (e) => e.start?.date || String(e.start?.dateTime || '').slice(0, 10);

function gParse(e, actos) {
  let t = String(e.summary || '').trim(), desc = String(e.description || '').trim();
  let posible = false, cancelado = false;
  for (let m; (m = t.match(/^\s*(posible|cancelad[oa])\b[\s:.-]*/i));) { if (/^posible$/i.test(m[1])) posible = true; else cancelado = true; t = t.slice(m[0].length); }
  const fecha = startDate(e); let hora = e.start?.dateTime ? String(e.start.dateTime).slice(11, 16) : '';
  const R = [/\(?\b(\d{1,2})(?:[:.](\d{2}))?\s*h?\s*(?:-|–|a)\s*\d{1,2}(?:[:.]\d{2})?\s*h\b\.?\)?/i, /\(?\b(\d{1,2})[:.](\d{2})\s*h\b[^)]*\)?/i, /\(?\b(\d{1,2})\s*h\b\.?\)?/i];
  for (const src of ['t', 'd']) { if (hora) break; for (const r of R) { const v = src === 't' ? t : desc, m = v.match(r); if (m && +m[1] < 24) { hora = p2(m[1]) + ':' + (m[2] || '00'); if (src === 't') t = t.replace(m[0], ' '); break; } } }
  t = t.replace(/\s{2,}/g, ' ').replace(/^[\s\-–·,]+|[\s\-–·,]+$/g, ''); t = t.charAt(0).toUpperCase() + t.slice(1);
  const loc = String(e.location || '').trim(), pues = [...new Set(actos.map((a) => a.pueblo).filter(Boolean))];
  let pueblo = '', lugar = ''; if (loc) { if (pues.some((p) => pueKey(p) === pueKey(loc))) pueblo = pues.find((p) => pueKey(p) === pueKey(loc)); else lugar = loc; }
  if (!pueblo) { const tn = ' ' + gNorm(t) + ' '; const hit = pues.filter((p) => tn.includes(' ' + gNorm(p) + ' ') || tn.includes(' ' + pueKey(p) + ' ')).sort((a, b) => b.length - a.length)[0]; if (hit) pueblo = hit; }
  return { fecha, hora, titulo: t || 'Acto', pueblo, lugar, posible, cancelado, notas: desc };
}

// ---- iCal (.ics) → eventos con la misma forma que daba la API de Google ----
function madrid(d) {
  const f = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  const o = {}; for (const p of f.formatToParts(d)) o[p.type] = p.value;
  return `${o.year}-${o.month}-${o.day}T${o.hour}:${o.minute}:00`;
}
const unesc = (v) => v.replace(/\\n/gi, '\n').replace(/\\([,;\\])/g, '$1');
function icsDate(prop) {
  if (!prop) return null;
  const v = prop.val.trim(), isDate = prop.params.some((p) => /^VALUE=DATE$/i.test(p)) || /^\d{8}$/.test(v);
  if (isDate) return { date: `${v.slice(0, 4)}-${v.slice(4, 6)}-${v.slice(6, 8)}` };
  const m = v.match(/^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})(Z?)$/); if (!m) return null;
  if (m[7]) return { dateTime: madrid(new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]))) };
  return { dateTime: `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:00` }; // hora local (TZID del calendario)
}
function parseICS(txt) {
  const lines = String(txt).replace(/\r?\n[ \t]/g, '').split(/\r?\n/), evs = []; let cur = null;
  for (const line of lines) {
    if (line === 'BEGIN:VEVENT') { cur = {}; continue; }
    if (line === 'END:VEVENT') { if (cur) evs.push(cur); cur = null; continue; }
    if (!cur) continue;
    const i = line.indexOf(':'); if (i < 0) continue;
    const [name, ...params] = line.slice(0, i).split(';'), N = name.toUpperCase();
    if (!(N in cur)) cur[N] = { val: line.slice(i + 1), params };
  }
  return evs.map((c) => {
    const uid = (c.UID?.val || '').replace(/@google\.com$/i, ''), rid = c['RECURRENCE-ID']?.val;
    const lm = c['LAST-MODIFIED']?.val || c.DTSTAMP?.val || '', m = lm.match(/^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z?$/);
    return {
      id: rid ? `${uid}_${rid.replace(/[^0-9TZ]/g, '')}` : uid,
      summary: unesc(c.SUMMARY?.val || ''), description: unesc(c.DESCRIPTION?.val || ''), location: unesc(c.LOCATION?.val || ''),
      start: icsDate(c.DTSTART) || {}, updated: m ? `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:${m[6]}.000Z` : '',
      status: /CANCELLED/i.test(c.STATUS?.val || '') ? 'cancelled' : 'confirmed',
    };
  });
}

// ---- Sincronización: devuelve qué guardar, sin tocar cuadrante, coches ni pagos ----
function sincronizar(evsAll, actosIn, cfg, TODAY, ahora) {
  const y = +TODAY.slice(0, 4), fin = `${y + 2}-12-31`;
  const evs = evsAll.filter((e) => { const d = startDate(e); return d && d >= TODAY && d <= fin; });
  const actos = actosIn.map((a) => ({ ...a })), writes = new Map();
  const put = (a) => { if (a.gcal) a = { ...a, gcalH: calHash(a) }; const { id, ...r } = a; writes.set(id, { ...r, upd: ahora }); const i = actos.findIndex((x) => x.id === id); if (i >= 0) actos[i] = a; else actos.push(a); };
  const ign = new Set(cfg.ignore || []), vistos = new Set(); let nuevos = 0, cambios = 0;
  for (const e of evs) {
    if (!e?.id || e.status === 'cancelled' || ign.has(e.id)) continue;
    const d = gParse(e, actos); if (!d.fecha) continue; vistos.add(e.id);
    let a = actos.find((x) => x.gcal === e.id);
    if (!a) {
      const mismos = actos.filter((x) => !x.gcal && x.fecha === d.fecha), evDia = evs.filter((x) => startDate(x) === d.fecha).length;
      a = mismos.map((x) => [gSim(x.titulo, d.titulo), x]).filter(([v]) => v >= 0.34).sort((p, q) => q[0] - p[0])[0]?.[1] || (mismos.length === 1 && evDia === 1 ? mismos[0] : null);
      if (a) { put({ ...a, gcal: e.id, gupd: e.updated || '', hora: a.hora || d.hora, lugar: a.lugar || d.lugar, pueblo: a.pueblo || d.pueblo }); cambios++; continue; }
      put({ id: 'g-' + e.id.slice(0, 60), titulo: d.titulo, fecha: d.fecha, hora: d.hora, llegada: '', pueblo: d.pueblo, lugar: d.lugar, uniforme: '', indicaciones: '', tipo: gTipo(d.titulo), estado: d.cancelado ? 'Cancelado' : d.posible ? 'Pendiente' : 'Confirmado', cliente: '', contacto: '', importe: 0, bote: 0, gasolina: 0, cobro: '', pagadoMus: '', notas: d.notas, musicos: [], pagos: {}, inst: {}, estPago: {}, coches: [], material: [], origen: 'Google Calendar', gcal: e.id, gupd: e.updated || '' });
      nuevos++; continue;
    }
    if ((e.updated || '') !== (a.gupd || '')) {
      put({ ...a, titulo: d.titulo, fecha: d.fecha, hora: d.hora && d.hora !== horaDe(a.hora) ? d.hora : a.hora || d.hora, pueblo: d.pueblo || a.pueblo, lugar: d.lugar || a.lugar, estado: d.cancelado ? 'Cancelado' : a.estado === 'Pendiente' && !d.posible ? 'Confirmado' : a.estado, notas: a.origen === 'Google Calendar' ? d.notas : a.notas, gupd: e.updated || '' });
      cambios++;
    }
  }
  for (const a of actos) if (a.gcal && !a.gcalH && !writes.has(a.id) && vistos.has(a.gcal)) put({ ...a });
  const gone = actos.filter((a) => a.gcal && a.fecha >= TODAY && !vistos.has(a.gcal) && !ign.has(a.gcal) && a.estado !== 'Cancelado');
  const msg = [nuevos ? `${nuevos} acto${nuevos > 1 ? 's' : ''} nuevo${nuevos > 1 ? 's' : ''}` : '', cambios ? `${cambios} actualizado${cambios > 1 ? 's' : ''}` : ''].filter(Boolean).join(' y ') || 'todo estaba al día';
  const aviso = gone.length ? `Ya no están en Google Calendar: ${gone.map((a) => a.titulo + ' (' + a.fecha.split('-').reverse().join('/') + ')').join(', ')}. Revisa si hay que cancelarlos.` : '';
  return { writes, nuevos, cambios, gone: gone.map((a) => a.id), aviso, mensaje: `Google Calendar: ${msg}.` + (aviso ? ' ' + aviso : '') };
}

// ===== Servidor (Supabase Edge Function «gcal») =====

const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type, x-cron', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { ...CORS, 'Content-Type': 'application/json' } });
function claveSecreta() {
  try { const k = JSON.parse(Deno.env.get('SUPABASE_SECRET_KEYS') || '{}'); if (k.default) return k.default; } catch (_) { /* nada */ }
  return Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  try {
    const db = createClient(Deno.env.get('SUPABASE_URL'), claveSecreta(), { auth: { persistSession: false } });
    // ¿Quién llama? O el reloj automático (x-cron) o alguien de Cuadrantes / admin con sesión iniciada
    let ok = !!Deno.env.get('CRON_SECRET') && req.headers.get('x-cron') === Deno.env.get('CRON_SECRET');
    if (!ok) {
      const jwt = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
      const { data } = await db.auth.getUser(jwt);
      const email = (data?.user?.email || '').toLowerCase();
      if (email) {
        const { data: eq } = await db.from('equipo').select('zonas').eq('email', email).maybeSingle();
        ok = !!eq && (eq.zonas.includes('cuadrantes') || eq.zonas.includes('admin'));
      }
    }
    if (!ok) return json({ error: 'No autorizado' }, 401);

    const url = Deno.env.get('GCAL_ICS_URL');
    if (!url) return json({ error: 'Falta el secreto GCAL_ICS_URL (dirección secreta del calendario)' }, 500);
    const r = await fetch(url);
    if (!r.ok) return json({ error: 'Google Calendar respondió ' + r.status + '. ¿Es correcta la dirección secreta?' }, 502);
    const evs = parseICS(await r.text());

    const actos = [];
    for (let from = 0; ; from += 1000) {
      const { data, error } = await db.from('actos').select('id,data').range(from, from + 999);
      if (error) throw error;
      for (const x of data) actos.push({ ...x.data, id: x.id });
      if (data.length < 1000) break;
    }
    const { data: cfgRow } = await db.from('config').select('data').eq('id', 'gcal').maybeSingle();
    const cfg = cfgRow?.data || {};

    const ahora = Date.now(), TODAY = madrid(new Date(ahora)).slice(0, 10);
    const res = sincronizar(evs, actos, cfg, TODAY, ahora);
    const filas = [...res.writes].map(([id, data]) => ({ id, data, upd: new Date(ahora).toISOString() }));
    for (let i = 0; i < filas.length; i += 100) {
      const { error } = await db.from('actos').upsert(filas.slice(i, i + 100));
      if (error) throw error;
    }
    const { error: ec } = await db.from('config').upsert({ id: 'gcal', data: { ...cfg, ignore: cfg.ignore || [], last: ahora, calendario: 'pumasbandcalendar@gmail.com', aviso: res.aviso }, upd: new Date(ahora).toISOString() });
    if (ec) throw ec;
    return json({ nuevos: res.nuevos, cambios: res.cambios, gone: res.gone, eventos: evs.length, mensaje: res.mensaje });
  } catch (e) {
    return json({ error: String(e?.message || e) }, 500);
  }
});
