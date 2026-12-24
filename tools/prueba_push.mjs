// Prueba de la función «avisos» (notificaciones en el móvil), sin tocar nada real.
// Comprueba el cifrado con una librería independiente (http_ece) y la lógica de a quién avisar y de qué.
// Uso:  NODE_PATH=<carpeta con node_modules/http_ece> node tools/prueba_push.mjs      (npm i http_ece@1.2.0 en esa carpeta)
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(path.join(process.env.NODE_PATH || RAIZ, 'x.js'));
const ece = req('http_ece');
const src = fs.readFileSync(path.join(RAIZ, 'supabase/functions/avisos/index.ts'), 'utf8').split('// ===== Servidor')[0].replace(/^import .*$/m, '');
const F = new Function(src + '\nreturn { cifrar, vapid, pasada, novedades, mensaje, slug, cobrosAtrasados, resumenMes };')();

let fallos = 0; const ver = (c, t) => { console.log((c ? '  OK   ' : '  FALLO ') + t); if (!c) fallos++; };
const b64u = (b) => Buffer.from(b).toString('base64url');

// un «móvil» de prueba: sus claves de suscripción
const movil = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
const movilPub = new Uint8Array(await crypto.subtle.exportKey('raw', movil.publicKey));
const movilJwk = await crypto.subtle.exportKey('jwk', movil.privateKey);
const auth = crypto.getRandomValues(new Uint8Array(16));
const sub = (ep) => ({ endpoint: ep, keys: { p256dh: b64u(movilPub), auth: b64u(auth) } });
const descifra = (cuerpo) => {
  const ecdh = req('crypto').createECDH('prime256v1'); ecdh.setPrivateKey(Buffer.from(movilJwk.d, 'base64url'));
  return ece.decrypt(Buffer.from(cuerpo), { version: 'aes128gcm', privateKey: ecdh, dh: undefined, authSecret: Buffer.from(auth) }).toString('utf8');
};
// clave de firma del servidor (como el secreto VAPID_JWK)
const srv = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
const jwk = await crypto.subtle.exportKey('jwk', srv.privateKey);

console.log('Cifrado y firma');
const cuerpo = await F.cifrar(JSON.stringify({ title: 'Hola', body: 'Acto nuevo' }), b64u(movilPub), b64u(auth));
ver(JSON.parse(descifra(cuerpo)).body === 'Acto nuevo', 'el móvil puede descifrar el aviso (estándar aes128gcm)');
const cab = await F.vapid('https://fcm.googleapis.com/fcm/send/abc', jwk);
const [, t, k] = cab.match(/^vapid t=([^,]+), k=(.+)$/) || [];
const [h, c, firma] = t.split('.'), claims = JSON.parse(Buffer.from(c, 'base64url'));
const pub = await crypto.subtle.importKey('raw', Buffer.from(k, 'base64url'), { name: 'ECDSA', namedCurve: 'P-256' }, false, ['verify']);
const okFirma = await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, pub, Buffer.from(firma, 'base64url'), new TextEncoder().encode(h + '.' + c));
ver(okFirma && claims.aud === 'https://fcm.googleapis.com' && claims.exp > Date.now() / 1000, 'la firma del servidor es válida y va para el servicio de avisos correcto');

console.log('A quién avisar y de qué');
const TODAY = '2099-01-01';
const actos = [
  { id: 'a1', titulo: 'Fiesta', fecha: '2099-01-12', hora: '10:00', pueblo: 'Agost', estado: 'Confirmado', updPor: 'Vicente Calpena', updT: 5, upd: 5 },
  { id: 'a2', titulo: 'Boda', fecha: '2099-04-01', pueblo: 'Novelda', estado: 'Pendiente', creadoPor: 'Vicente Calpena', creado: 4, upd: 4 },
  { id: 'a3', titulo: 'Mío', fecha: '2099-05-01', estado: 'Pendiente', creadoPor: 'Roberto Sirvent', creado: 4, upd: 4 },
];
let config = [
  { id: 'push-roberto-sirvent', nombre: 'Roberto Sirvent', subs: [sub('https://push.prueba/vivo'), sub('https://push.prueba/muerto')] },
  { id: 'pushvisto-roberto-sirvent', t: 1, a: { a1: '2099-01-10|10:00|Confirmado|Fiesta|Agost' } },
  { id: 'push-vicente-calpena', nombre: 'Vicente Calpena', subs: [sub('https://push.prueba/vicente')] },
];
const enviados = [], guardados = {};
const fetchFn = async (url, o) => { enviados.push({ url, cuerpo: o.body, cab: o.headers }); return { status: url.endsWith('muerto') ? 410 : 201 }; };
const guardar = async (id, d) => { guardados[id] = d; const i = config.findIndex((x) => x.id === id); const r = { ...d, id }; if (i >= 0) config[i] = r; else config.push(r); };
let res = await F.pasada({ actos, presupuestos: [], config: [...config], TODAY, jwk, fetchFn, guardar });
const aRob = enviados.filter((e) => e.url.includes('vivo'));
ver(aRob.length === 1, 'a Roberto le llega un aviso');
const datos = JSON.parse(descifra(aRob[0].cuerpo));
ver(datos.title.includes('2 novedades') && /Vicente: Acto nuevo: 1 abr 2099 · Boda/.test(datos.body) && /cambia de fecha/.test(datos.body), 'dice qué ha pasado y quién: «Vicente: Acto nuevo…» y el cambio de fecha');
ver(!/Mío/.test(datos.body), 'no le avisa de lo que hizo él mismo');
ver(aRob[0].cab['Content-Encoding'] === 'aes128gcm' && aRob[0].cab.TTL, 'el aviso lleva las cabeceras del estándar');
ver(!enviados.some((e) => e.url.includes('vicente')), 'a Vicente (primera vez) no le llega nada');
{ // tareas de las actas (pestaña Reuniones)
  const reuniones = [{ id: 'r1', fecha: '2099-01-05', acciones: [
    { id: 'x1', texto: 'Llamar a Novelda', resp: 'roberto sirvent', fecha: '2099-02-01', estado: 'Pendiente', t: 9, por: 'Alejandro Gandía' },
    { id: 'x2', texto: 'Ya hecha', resp: 'Roberto Sirvent', estado: 'Hecho', t: 9, por: 'Alejandro Gandía' },
    { id: 'x3', texto: 'Me la puse yo', resp: 'Roberto Sirvent', t: 9, por: 'Roberto Sirvent' },
    { id: 'x4', texto: 'Antigua', resp: 'Roberto Sirvent', t: 0, por: 'Alejandro Gandía' }] }];
  const L = F.novedades([], [], { t: 1, a: {} }, 'Roberto Sirvent', TODAY, reuniones);
  ver(L.length === 1 && /Tarea para ti: Llamar a Novelda \(antes del 01\/02\/2099\)/.test(L[0].txt) && L[0].por === 'Alejandro Gandía', 'avisa al responsable de una tarea nueva de una reunión (aunque su nombre esté escrito en minúsculas)');
  ver(F.novedades([], [], { t: 1, a: {} }, 'Vicente Calpena', TODAY, reuniones).length === 0, 'a los demás no les avisa');
  const varios = [{ id: 'r2', acciones: [{ id: 'y1', texto: 'Comprar timbales', resps: ['Roberto Sirvent', 'Vicente Calpena'], resp: 'Roberto Sirvent, Vicente Calpena', estado: 'Pendiente', t: 9, por: 'Alejandro Gandía' }] }];
  ver(['Roberto Sirvent', 'Vicente Calpena'].every((n) => F.novedades([], [], { t: 1, a: {} }, n, TODAY, varios).length === 1) && F.novedades([], [], { t: 1, a: {} }, 'Pascual Sellés', TODAY, varios).length === 0, 'una tarea de varias personas avisa a cada una de ellas');
}
ver(!!guardados['pushvisto-vicente-calpena'], 'y se guarda su punto de partida');
ver(guardados['push-roberto-sirvent']?.subs.length === 1 && guardados['push-roberto-sirvent'].subs[0].endpoint.endsWith('vivo'), 'el móvil que ya no existe (410) se quita de la lista');
enviados.length = 0;
res = await F.pasada({ actos, presupuestos: [], config: [...config], TODAY, jwk, fetchFn, guardar });
ver(enviados.length === 0, 'al minuto siguiente no se repite el aviso');
actos[1] = { ...actos[1], estado: 'Cancelado', updPor: 'Antonio Asensi', updT: 9, upd: 9 };
await F.pasada({ actos, presupuestos: [{ id: 'p1', titulo: 'Ppto', pueblo: 'Elda', hist: [{ est: 'Enviado', por: 'Antonio Asensi', fecha: Date.now() + 1000 }] }], config: [...config], TODAY, jwk, fetchFn, guardar, ahora: Date.now() + 2000 });
const d2 = enviados.filter((e) => e.url.includes('vicente')).map((e) => JSON.parse(descifra(e.cuerpo)));
ver(d2.length === 1 && /Antonio: 1 abr 2099 · Boda: ahora está Cancelado/.test(d2[0].body) && /Presupuesto «Ppto» \(Elda\): esperando respuesta/.test(d2[0].body), 'a Vicente le avisan de la cancelación y del presupuesto de Antonio');
ver(F.mensaje([{ txt: 'Uno' }]).title === "Puma's Band · Novedad", 'con una sola novedad, el título es «Novedad»');
console.log('Avisos de dinero: cobros atrasados y resumen del mes');
{ const T = '2026-12-24';
  const ac = [{ id: 'c1', titulo: 'Desfile', pueblo: 'Elda', fecha: '2026-12-01', estado: 'Confirmado', importe: 1000 },
    { id: 'c2', titulo: 'Reciente', fecha: '2026-12-20', estado: 'Confirmado', importe: 500 },
    { id: 'c3', titulo: 'Cobrado', fecha: '2026-11-01', estado: 'Cobrado', importe: 700 },
    { id: 'c4', titulo: 'Cena', fecha: '2026-11-01', estado: 'Confirmado', importe: 300, tipo: 'Cena' }];
  const tipos = [{ nombre: 'Cena', actuacion: false }];
  let r = F.cobrosAtrasados(ac, tipos, {}, T);
  ver(r.datos && /Desfile \(Elda\) · 1 dic 2026 · 23 días · 1\.000 €/.test(r.datos.body) && !/Reciente|Cobrado|Cena/.test(r.datos.body) && r.datos.url === '/#tesoreria', 'avisa de los actos hechos hace 15 días o más sin cobrar (no de los recientes, cobrados ni de lo que no es actuación)');
  ver(!F.cobrosAtrasados(ac, tipos, { atr: r.atr }, '2026-12-27').datos, 'no repite el aviso a los pocos días');
  ver(!!F.cobrosAtrasados(ac, tipos, { atr: r.atr }, '2026-12-31').datos, 'pero lo recuerda a la semana si sigue sin cobrar');
  const mv = [{ tipo: 'Multa', acto: 'n1', importe: 5 }, { tipo: 'Gasto', fecha: '2026-11-10', importe: 40 }];
  const nov = [{ id: 'n1', titulo: 'A', fecha: '2026-11-05', estado: 'Cobrado', importe: 1000, gasolina: 50, musicos: ['m1', 'm2'], pagos: { m1: 300, m2: 300 } },
    { id: 'n2', titulo: 'B', fecha: '2026-11-20', estado: 'Confirmado', importe: 500 }];
  ver(F.resumenMes(nov, mv, [], {}, '2026-12-01', 10).mes === '2026-12' && !F.resumenMes(nov, mv, [], {}, '2026-12-01', 10).datos, 'la primera vez solo apunta el mes, no manda nada');
  ver(!F.resumenMes(nov, mv, [], { mes: '2026-11' }, '2026-12-01', 8).datos, 'el día 1 espera a las 9:00');
  const m = F.resumenMes(nov, mv, [], { mes: '2026-11' }, '2026-12-01', 9);
  ver(m.datos?.title === "Puma's Band · Resumen de noviembre" && /2 actos · contratado 1\.500 €/.test(m.datos.body) && /Cobrado 1\.000 € · falta por cobrar 500 €/.test(m.datos.body) && /Queda para el grupo: 355 €/.test(m.datos.body) && /Compras y gastos: 40 €/.test(m.datos.body) && /Pagado a músicos: 600 €/.test(m.datos.body) && m.datos.url === '/#resumen', 'el día 1 manda el resumen del mes anterior: ' + JSON.stringify(m.datos?.body));
  ver(!F.resumenMes(nov, mv, [], { mes: '2026-12' }, '2026-12-01', 12).datos, 'y solo una vez');
  // en la pasada: solo Contabilidad/admin reciben los cobros
  const cfg = [{ id: 'push-ana', nombre: 'Ana', subs: [sub('https://push.prueba/ana')] }, { id: 'pushvisto-ana', t: Date.now(), a: {}, mes: '2026-12' },
    { id: 'push-pepe', nombre: 'Pepe', subs: [sub('https://push.prueba/pepe')] }, { id: 'pushvisto-pepe', t: Date.now(), a: {}, mes: '2026-12' }];
  const env = []; const ff = async (url, o) => { env.push({ url, cuerpo: o.body }); return { status: 201 }; };
  await F.pasada({ actos: ac, presupuestos: [], config: cfg, TODAY: T, jwk, fetchFn: ff, guardar: async () => {}, equipo: [{ nombre: 'Ana', zonas: ['tesoreria'] }, { nombre: 'Pepe', zonas: ['inventario'] }] });
  ver(env.some((e) => e.url.endsWith('ana') && /cobros? atrasados?/i.test(JSON.parse(descifra(e.cuerpo)).title)) && !env.some((e) => e.url.endsWith('pepe') && /atrasado/i.test(JSON.parse(descifra(e.cuerpo)).title)), 'el aviso de cobros solo llega a quien lleva Contabilidad');
}
console.log('Lo que hace el móvil al recibir el aviso (web/sw.js)');
{ const vm = await import('node:vm'); const oy = {}; const notis = []; let abierta = null, badge = null;
  const self = { addEventListener: (t, f) => (oy[t] = f), location: { origin: 'https://app.pumasband.com' }, navigator: { setAppBadge: async (n) => { badge = n; } },
    registration: { showNotification: async (t, o) => notis.push({ t, o }) }, clients: { matchAll: async () => [], openWindow: async (u) => { abierta = u; } } };
  vm.runInNewContext(fs.readFileSync(path.join(RAIZ, 'web/sw.js'), 'utf8'), { self, caches: {}, fetch, URL, Promise, setTimeout });
  let espera; await oy.push({ data: { json: () => ({ title: "Puma's Band · Novedad", body: 'Vicente: Acto nuevo', n: 3, url: '/#novedades' }) }, waitUntil: (p) => (espera = p) }); await espera;
  ver(notis[0]?.t === "Puma's Band · Novedad" && notis[0].o.body === 'Vicente: Acto nuevo' && badge === 3, 'enseña la notificación y pone el número en el icono');
  await oy.notificationclick({ notification: { close() {}, data: notis[0].o.data }, waitUntil: (p) => (espera = p) }); await espera;
  ver(abierta === 'https://app.pumasband.com/#novedades', 'al tocarla abre la app en las novedades'); }
console.log(fallos ? `${fallos} FALLO(S)` : 'TODO OK'); process.exit(fallos ? 1 : 0);
