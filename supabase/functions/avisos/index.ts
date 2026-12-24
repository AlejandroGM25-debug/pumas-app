// @ts-nocheck
// PUMA'S BAND · Gestión — Edge Function «avisos»: notificaciones en el móvil, aunque la app esté cerrada.
// La lanza un reloj de pg_cron cada minuto (supabase/08-reloj-avisos.sql) con la cabecera x-cron = CRON_SECRET.
// «Verify JWT» va desactivado: la función comprueba ella misma el secreto.
// Para cada persona que activó los avisos (config/push-<nombre> = {nombre, subs:[suscripciones]}) mira qué ha cambiado
// desde la última vez (config/pushvisto-<nombre>), con las mismas reglas que la campanita, y le manda una notificación.
// Secreto: VAPID_JWK (la clave privada con la que se firman los avisos; la pública va en la app).
import { createClient } from 'npm:@supabase/supabase-js@2';

// ===== Lógica (sin dependencias; se prueba con tools/prueba_push.mjs) =====
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const P_TXT = { Borrador: 'nuevo', Enviado: 'esperando respuesta', Aceptado: 'aceptado', Rechazado: 'rechazado' };
const normTxt = (s) => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[.,;·]+/g, ' ').replace(/\s+/g, ' ').trim();
const slug = (nombre) => (normTxt(nombre) || 'sin-nombre').replace(/[^a-z0-9]+/g, '-');
const huella = (a) => [a.fecha || '', a.hora || '', a.estado || '', a.titulo || '', a.pueblo || ''].join('|');
const fdmy = (f) => String(f || '').split('-').reverse().join('/');
const fCorta = (f) => { const [y, m, d] = String(f || '').split('-').map(Number); return d ? `${d} ${MESES[m - 1]} ${y}` : ''; };
const etiqueta = (a) => `${fCorta(a.fecha)} · ${a.titulo || a.pueblo || 'Acto'}`;
const pila = (n) => String(n || '').split(' ')[0];
function haceDias(TODAY, n) { const [y, m, d] = TODAY.split('-').map(Number); const x = new Date(Date.UTC(y, m - 1, d - n)); return x.toISOString().slice(0, 10); }
function foto(actos, TODAY) { const r = {}, desde = haceDias(TODAY, 30); for (const a of actos) if (a.fecha && a.fecha >= desde) r[a.id] = huella(a); return r; }

// las tareas del plan de acción de las actas (pestaña Reuniones) avisan a su responsable
function novedades(actos, presupuestos, visto, yo, TODAY, reuniones = []) {
  const snap = visto.a || {}, t = visto.t || 0, L = [], desde = haceDias(TODAY, 30);
  const mio = (a) => !!yo && a.updPor === yo && a.updT === a.upd;
  for (const a of actos) {
    if (!a.fecha || a.fecha < desde) continue;
    const h = snap[a.id];
    if (h === undefined) {
      if ((a.creadoPor && a.creadoPor === yo) || mio(a)) continue;
      L.push({ txt: `Acto nuevo: ${etiqueta(a)}${a.pueblo ? ' · ' + a.pueblo : ''}`, por: a.creadoPor || (String(a.id).startsWith('g-') ? 'Google Calendar' : '') }); continue;
    }
    if (h === huella(a) || mio(a)) continue;
    const [f0, h0, e0] = h.split('|'), cs = [];
    if (f0 !== (a.fecha || '')) cs.push(`cambia de fecha (antes el ${fdmy(f0)})`);
    if (h0 !== (a.hora || '')) cs.push(`cambia de hora: ${h0 || 'sin hora'} → ${a.hora || 'sin hora'}`);
    if (e0 !== (a.estado || '')) cs.push(`ahora está ${a.estado || 'Pendiente'}`);
    if (!cs.length) cs.push('cambia el nombre o el pueblo');
    L.push({ txt: `${etiqueta(a)}: ${cs.join(', ')}`, por: a.updT === a.upd ? a.updPor : (String(a.id).startsWith('g-') ? 'Google Calendar' : '') });
  }
  const ids = new Set(actos.map((a) => a.id));
  for (const [id, h] of Object.entries(snap)) { if (ids.has(id)) continue; const [f, , , tit, pue] = h.split('|'); if (f >= TODAY) L.push({ txt: `Acto borrado: ${fdmy(f)} · ${tit || 'Acto'}${pue ? ' · ' + pue : ''}` }); }
  for (const r of presupuestos) for (const x of r.hist || []) if (x.fecha > t && x.por !== yo) L.push({ txt: `Presupuesto «${r.titulo || 'sin nombre'}»${r.pueblo ? ' (' + r.pueblo + ')' : ''}: ${P_TXT[x.est] || x.est}`, por: x.por });
  for (const r of reuniones) for (const x of r.acciones || []) if (yo && (Array.isArray(x.resps) && x.resps.length ? x.resps : String(x.resp || '').split(/\s*,\s*/)).some((n) => normTxt(n) === normTxt(yo)) && (x.t || 0) > t && x.por !== yo && x.estado !== 'Hecho') L.push({ txt: `Tarea para ti: ${x.texto}${x.fecha ? ' (antes del ' + fdmy(x.fecha) + ')' : ''}`, por: x.por });
  return L;
}

// ---- Avisos de dinero (24/12/2026, pedidos por Alejandro) ----
const MESES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const num = (v) => Number(v) || 0;
const eur = (n) => String(Math.round(num(n))).replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ' €'; // 1.000 € (con punto también en 4 cifras)
const esActuacionCon = (tipos) => (a) => !(tipos || []).some((t) => t.actuacion === false && normTxt(t.nombre) === normTxt(a?.tipo));
const diasEntre = (a, b) => Math.round((Date.UTC(...b.split('-').map((x, i) => i === 1 ? x - 1 : +x)) - Date.UTC(...a.split('-').map((x, i) => i === 1 ? x - 1 : +x))) / 864e5);
const quedaActo = (a, movs) => num(a.importe) - ((a.musicos || []).filter((m) => (a.conv?.[m]?.est || 'Confirmado') !== 'No puede').reduce((t, m) => t + num(a.pagos?.[m]), 0) - movs.filter((m) => m.tipo === 'Multa' && m.acto === a.id).reduce((t, m) => t + num(m.importe), 0)) - num(a.gasolina);
// Cobros atrasados: actos hechos hace 15 días o más sin cobrar. Solo a Contabilidad y admin.
// Cada acto avisa una vez al pasar los 15 días y luego cada 7 días mientras siga sin cobrar (visto.atr = {id: fecha del último aviso}).
function cobrosAtrasados(actos, tipos, visto, TODAY) {
  const esAct = esActuacionCon(tipos), atr = visto.atr || {}, nuevo = {}, toca = [];
  for (const a of actos) {
    if (!a.fecha || !esAct(a) || ['Cobrado', 'Cancelado'].includes(a.estado) || !(num(a.importe) > 0)) continue;
    const d = diasEntre(a.fecha, TODAY); if (d < 15) continue;
    nuevo[a.id] = atr[a.id] || '';
    if (!atr[a.id] || diasEntre(atr[a.id], TODAY) >= 7) { toca.push({ a, d }); nuevo[a.id] = TODAY; }
  }
  if (!toca.length) return { atr: nuevo };
  const todos = actos.filter((a) => nuevo[a.id] !== undefined), tot = todos.reduce((t, a) => t + num(a.importe), 0);
  toca.sort((p, q) => q.d - p.d);
  const body = toca.slice(0, 4).map(({ a, d }) => `${a.titulo || 'Acto'}${a.pueblo ? ' (' + a.pueblo + ')' : ''} · ${fCorta(a.fecha)} · ${d} días · ${eur(a.importe)}`).join('\n') + (toca.length > 4 ? `\n…y ${toca.length - 4} más` : '') + (todos.length > 1 ? `\nEn total, ${todos.length} actos sin cobrar: ${eur(tot)}` : '');
  return { atr: nuevo, datos: { title: toca.length === 1 ? "Puma's Band · Cobro atrasado" : `Puma's Band · ${toca.length} cobros atrasados`, body, n: toca.length, tag: 'cobros', url: '/#tesoreria' } };
}
// Resumen del mes: el día 1, desde las 9:00 (hora de España), a toda la directiva con avisos. Una vez al mes (visto.mes = 'AAAA-MM').
function resumenMes(actos, movs, tipos, visto, TODAY, hora, presupuestos = [], facturas = []) {
  const mesHoy = TODAY.slice(0, 7);
  if (visto.mes === mesHoy) return {};
  if (!visto.mes) return { mes: mesHoy }; // la primera vez solo se apunta el mes
  if (TODAY.slice(8) !== '01') return { mes: mesHoy }; // si un día 1 no se pudo, no se manda tarde
  if (hora < 9) return {};
  const [y, m] = mesHoy.split('-').map(Number), ant = m === 1 ? `${y - 1}-12` : `${y}-${String(m - 1).padStart(2, '0')}`;
  const esAct = esActuacionCon(tipos), ac = actos.filter((a) => String(a.fecha || '').startsWith(ant) && a.estado !== 'Cancelado' && esAct(a));
  const nombreMes = MESES_L[+ant.slice(5) - 1];
  if (!ac.length) return { mes: mesHoy, datos: { title: `Puma's Band · Resumen de ${nombreMes}`, body: `En ${nombreMes} no hubo actos.\nToca para ver el resumen completo.`, n: 0, tag: 'resumen', url: '/#resumen' } };
  const con = ac.reduce((t, a) => t + num(a.importe), 0), cob = ac.filter((a) => a.estado === 'Cobrado').reduce((t, a) => t + num(a.importe), 0);
  const conC = ac.filter((a) => (a.musicos || []).length && num(a.importe) > 0), q = conC.reduce((t, a) => t + quedaActo(a, movs), 0);
  const gas = movs.filter((x) => x.tipo === 'Gasto' && String(x.fecha || '').startsWith(ant)).reduce((t, x) => t + num(x.importe), 0);
  const y0 = `${+ant.slice(0, 4) - 1}${ant.slice(4)}`, n0 = actos.filter((a) => String(a.fecha || '').startsWith(y0) && a.estado !== 'Cancelado' && esAct(a)).length;
  const ymDe = (ms) => (ms ? new Date(ms).toISOString().slice(0, 7) : '');
  const hEn = (est) => presupuestos.filter((r) => (r.hist || []).some((x) => x.est === est && ymDe(x.fecha) === ant)).length;
  const facs = facturas.filter((f) => String(f.fecha || '').startsWith(ant)).length;
  const pag = ac.reduce((t, a) => t + (a.musicos || []).filter((m) => (a.conv?.[m]?.est || 'Confirmado') !== 'No puede').reduce((s, m) => s + num(a.pagos?.[m]), 0), 0);
  const L = [`${ac.length} acto${ac.length === 1 ? '' : 's'}${n0 ? ` (${n0} hace un año)` : ''} · contratado ${eur(con)}`, `Cobrado ${eur(cob)}${con - cob > 0 ? ' · falta por cobrar ' + eur(con - cob) : ' · todo cobrado'}`];
  if (pag) L.push(`Pagado a músicos: ${eur(pag)}`);
  if (conC.length) L.push(`Queda para el grupo: ${eur(q)}`);
  if (gas) L.push(`Compras y gastos: ${eur(gas)}`);
  const env = hEn('Enviado'), acep = hEn('Aceptado');
  if (env || acep || facs) L.push(`Presupuestos: ${env} enviados, ${acep} aceptados · Facturas: ${facs}`);
  L.push('Toca para ver el resumen completo.');
  return { mes: mesHoy, datos: { title: `Puma's Band · Resumen de ${nombreMes}`, body: L.join('\n'), n: 0, tag: 'resumen', url: '/#resumen' } };
}

function mensaje(L) {
  const linea = (x) => (x.por === 'Google Calendar' ? 'Google Calendar: ' : x.por ? pila(x.por) + ': ' : '') + x.txt;
  if (L.length === 1) return { title: "Puma's Band · Novedad", body: linea(L[0]), n: 1, tag: 'novedades', url: '/#novedades' };
  const vis = L.slice(0, 4).map(linea);
  return { title: `Puma's Band · ${L.length} novedades`, body: vis.join('\n') + (L.length > 4 ? `\n…y ${L.length - 4} más` : ''), n: L.length, tag: 'novedades', url: '/#novedades' };
}

// ---- Web Push (RFC 8291 aes128gcm + VAPID RFC 8292) solo con Web Crypto ----
const te = new TextEncoder();
const b64u = (u8) => btoa(String.fromCharCode(...new Uint8Array(u8))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const deb64u = (s) => { s = String(s).replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '='; return Uint8Array.from(atob(s), (c) => c.charCodeAt(0)); };
const junta = (...xs) => { const n = xs.reduce((s, x) => s + x.length, 0), r = new Uint8Array(n); let i = 0; for (const x of xs) { r.set(x, i); i += x.length; } return r; };
async function hkdf(salt, ikm, info, bytes) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt, info }, k, bytes * 8));
}
async function cifrar(texto, p256dh, auth, prueba) {
  const ua = deb64u(p256dh), secreto = deb64u(auth);
  const yo = prueba?.par || await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const asPub = new Uint8Array(await crypto.subtle.exportKey('raw', yo.publicKey));
  const uaKey = await crypto.subtle.importKey('raw', ua, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const ecdh = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaKey }, yo.privateKey, 256));
  const ikm = await hkdf(secreto, ecdh, junta(te.encode('WebPush: info\0'), ua, asPub), 32);
  const salt = prueba?.salt || crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, te.encode('Content-Encoding: aes128gcm\0'), 16);
  const nonce = await hkdf(salt, ikm, te.encode('Content-Encoding: nonce\0'), 12);
  const k = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['encrypt']);
  const cif = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, k, junta(te.encode(texto), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]); // 4096
  return junta(salt, rs, new Uint8Array([asPub.length]), asPub, cif);
}
async function vapid(endpoint, jwk, sub = 'mailto:pumasbandinfo@gmail.com') {
  const aud = new URL(endpoint).origin, exp = Math.floor(Date.now() / 1000) + 12 * 3600;
  const cab = b64u(te.encode(JSON.stringify({ typ: 'JWT', alg: 'ES256' }))), cue = b64u(te.encode(JSON.stringify({ aud, exp, sub })));
  const k = await crypto.subtle.importKey('jwk', { ...jwk, ext: true }, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const firma = new Uint8Array(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, k, te.encode(cab + '.' + cue)));
  const pub = junta(new Uint8Array([4]), deb64u(jwk.x), deb64u(jwk.y));
  return `vapid t=${cab}.${cue}.${b64u(firma)}, k=${b64u(pub)}`;
}
async function enviar(s, datos, jwk, fetchFn = fetch) {
  const cuerpo = await cifrar(JSON.stringify(datos), s.keys.p256dh, s.keys.auth);
  const r = await fetchFn(s.endpoint, { method: 'POST', body: cuerpo, headers: { TTL: '86400', Urgency: 'normal', 'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream', Authorization: await vapid(s.endpoint, jwk) } });
  const txt = r.status >= 300 && r.text ? String(await r.text().catch(() => '')).slice(0, 300) : '';
  return { status: r.status, txt };
}

// Una pasada: a quién avisar, qué mandar y qué guardar. «db» es un objeto con leer/guardar para poder probarlo sin Supabase.
async function pasada({ actos, presupuestos, reuniones = [], config, TODAY, jwk, fetchFn, guardar, ahora = Date.now(), movs = [], equipo = [], hora = 12, facturas = [] }) {
  const tipos = config.find((x) => x.id === 'tipos')?.lista || [];
  const resumen = [];
  for (const c of config.filter((x) => String(x.id).startsWith('push-'))) {
    const nombre = c.nombre || '', subs = (c.subs || []).filter((s) => s?.endpoint && s.keys?.p256dh && s.keys?.auth);
    if (!nombre || !subs.length) continue;
    const vid = 'pushvisto-' + slug(nombre), visto = config.find((x) => x.id === vid);
    const nuevaFoto = { t: ahora, a: foto(actos, TODAY), nombre };
    if (!visto) { await guardar(vid, nuevaFoto); resumen.push({ nombre, enviados: 0, primera: true }); continue; }
    const L = novedades(actos, presupuestos, visto, nombre, TODAY, reuniones);
    // avisos de dinero
    const zs = equipo.find((e) => normTxt(e.nombre) === normTxt(nombre))?.zonas || [], conta = zs.includes('tesoreria') || zs.includes('admin');
    const extra = [], cambios = {};
    if (conta) { const r = cobrosAtrasados(actos, tipos, visto, TODAY); if (JSON.stringify(r.atr) !== JSON.stringify(visto.atr || {})) cambios.atr = r.atr; if (r.datos) extra.push(r.datos); }
    const rm = resumenMes(actos, movs, tipos, visto, TODAY, hora, presupuestos, facturas); if (rm.mes && rm.mes !== visto.mes) cambios.mes = rm.mes; if (rm.datos) extra.push(rm.datos);
    Object.assign(nuevaFoto, { atr: visto.atr, mes: visto.mes }, cambios);
    if (!L.length && !extra.length && !Object.keys(cambios).length && JSON.stringify(nuevaFoto.a) === JSON.stringify(visto.a || {})) continue; // nada nuevo: no se escribe (así no se mueve la app cada minuto)
    let enviados = 0; const muertas = new Set();
    for (const datos of [...(L.length ? [mensaje(L)] : []), ...extra]) {
      for (const s of subs) {
        try { const { status: st, txt } = await enviar(s, datos, jwk, fetchFn); if (st === 404 || st === 410) muertas.add(s.endpoint); else if (st < 300) enviados++; else console.log('aviso rechazado', nombre, new URL(s.endpoint).host, st, txt); }
        catch (e) { console.log('aviso no enviado', nombre, String(e?.message || e)); }
      }
    }
    if (muertas.size) await guardar(c.id, { ...c, id: undefined, subs: (c.subs || []).filter((s) => !muertas.has(s.endpoint)) });
    await guardar(vid, nuevaFoto);
    resumen.push({ nombre, novedades: L.length, extra: extra.map((x) => x.tag), enviados, quitadas: muertas.size });
  }
  return resumen;
}

// ===== Servidor =====
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json' } });
function claveSecreta() {
  try { const k = JSON.parse(Deno.env.get('SUPABASE_SECRET_KEYS') || '{}'); if (k.default) return k.default; } catch (_) { /* nada */ }
  return Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
}
async function todo(db, tabla) {
  const r = [];
  for (let from = 0; ; from += 1000) {
    const { data, error } = await db.from(tabla).select('id,data').range(from, from + 999);
    if (error) throw error;
    for (const x of data) r.push({ ...x.data, id: x.id });
    if (data.length < 1000) break;
  }
  return r;
}

const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type, x-cron', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };
Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  try {
    const jwk = JSON.parse(Deno.env.get('VAPID_JWK') || 'null');
    if (!jwk?.d) return json({ error: 'Falta el secreto VAPID_JWK' }, 500);
    const db = createClient(Deno.env.get('SUPABASE_URL'), claveSecreta(), { auth: { persistSession: false } });
    const esReloj = !!Deno.env.get('CRON_SECRET') && req.headers.get('x-cron') === Deno.env.get('CRON_SECRET');
    if (!esReloj) {
      // «Enviarme un aviso de prueba» desde la app: alguien del equipo con sesión iniciada, solo a sus propios móviles
      const jwt = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
      const { data } = await db.auth.getUser(jwt), email = (data?.user?.email || '').toLowerCase();
      const { data: eq } = email ? await db.from('equipo').select('nombre').eq('email', email).maybeSingle() : { data: null };
      if (!eq) return new Response(JSON.stringify({ error: 'No autorizado' }), { status: 401, headers: { ...CORS, 'Content-Type': 'application/json' } });
      const { data: fila } = await db.from('config').select('data').eq('id', 'push-' + slug(eq.nombre)).maybeSingle();
      const subs = (fila?.data?.subs || []), res = [];
      for (const s of subs) {
        try { const r = await enviar(s, { title: "Puma's Band · Prueba", body: 'Si ves esto, los avisos funcionan en este móvil 👍', n: 0, tag: 'prueba', url: '/#novedades' }, jwk); res.push({ servicio: new URL(s.endpoint).host, ...r }); }
        catch (e) { res.push({ servicio: new URL(s.endpoint).host, status: 0, txt: String(e?.message || e) }); }
      }
      console.log('prueba de aviso', eq.nombre, JSON.stringify(res));
      return new Response(JSON.stringify({ nombre: eq.nombre, moviles: subs.length, res }), { headers: { ...CORS, 'Content-Type': 'application/json' } });
    }
    const config = await todo(db, 'config');
    if (!config.some((x) => String(x.id).startsWith('push-'))) return json({ resumen: [] }); // nadie ha activado avisos
    const [actos, presupuestos, reuniones, movs, eq, facturas] = await Promise.all([todo(db, 'actos'), todo(db, 'presupuestos').catch(() => []), todo(db, 'reuniones').catch(() => []), todo(db, 'movs').catch(() => []), db.from('equipo').select('nombre,zonas'), todo(db, 'facturas').catch(() => [])]);
    const equipo = eq?.data || [];
    const TODAY = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid' }).format(new Date());
    const hora = +new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Madrid', hour: '2-digit', hourCycle: 'h23' }).format(new Date());
    const guardar = async (id, data) => { const { id: _, ...d } = data; const { error } = await db.from('config').upsert({ id, data: d, upd: new Date().toISOString() }); if (error) throw error; };
    const resumen = await pasada({ actos, presupuestos, reuniones, config, TODAY, jwk, guardar, movs, equipo, hora, facturas });
    if (resumen.some((r) => r.novedades || r.primera || r.extra?.length)) console.log('avisos', JSON.stringify(resumen));
    return json({ resumen });
  } catch (e) {
    return json({ error: String(e?.message || e) }, 500);
  }
});
