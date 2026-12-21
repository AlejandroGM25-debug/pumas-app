// Prueba de ida y vuelta con Google Calendar (revisión 18/12/2026, punto 7), sin tocar nada real:
// un calendario simulado + el script google-calendar/Calendario.gs + la función «calendario» + la sincronización «gcal».
// Uso:  TZ=Europe/Madrid node tools/prueba_calendario.mjs
import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const logica = (f, nombres) => { const src = fs.readFileSync(path.join(RAIZ, f), 'utf8').split('// ===== Servidor')[0].replace(/^import .*$/m, '');
  return new Function(src + `\nreturn { ${nombres.join(', ')} };`)(); };
const { sincronizar } = logica('supabase/functions/gcal/index.ts', ['sincronizar']);
const { pendientes } = logica('supabase/functions/calendario/index.ts', ['pendientes']);

let fallos = 0; const ver = (c, t) => { console.log((c ? '  OK   ' : '  FALLO ') + t); if (!c) fallos++; };
const HOY = '2027-01-10'; let reloj = Date.UTC(2027, 0, 10, 9, 0, 0);
const tic = () => (reloj += 61000);

// ---- calendario de Google simulado ----
const eventos = []; let nEv = 0;
class Ev { constructor(t, ini, fin, todo, o) { this.id = 'ev' + (++nEv) + '@google.com'; this.t = t; this.ini = ini; this.fin = fin; this.todo = todo; this.loc = o.location || ''; this.desc = o.description || ''; this.toca(); }
  toca() { this.upd = new Date(Math.floor(tic() / 1000) * 1000); }
  getId() { return this.id; } getTitle() { return this.t; } setTitle(t) { this.t = t; this.toca(); }
  isAllDayEvent() { return this.todo; } getStartTime() { return this.ini; } getEndTime() { return this.fin; }
  setTime(a, b) { this.ini = a; this.fin = b; this.toca(); } setAllDayDate(d) { this.ini = d; this.toca(); }
  setLocation(l) { this.loc = l; this.toca(); } getDescription() { return this.desc; } getLastUpdated() { return this.upd; } }
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const hm = (d) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
const cal = {
  createEvent(t, a, b, o) { const e = new Ev(t, a, b, false, o); eventos.push(e); return e; },
  createAllDayEvent(t, d, o) { const e = new Ev(t, d, d, true, o); eventos.push(e); return e; },
  getEventById(id) { return eventos.find((e) => e.id === id) || null; },
  getEventsForDay(d) { return eventos.filter((e) => ymd(e.ini) === ymd(d)); },
};
// la forma en que la app lee el calendario (lo que daría el .ics)
const feed = () => eventos.map((e) => ({ id: e.id.replace(/@google\.com$/, ''), summary: e.t, description: e.desc, location: e.loc,
  start: e.todo ? { date: ymd(e.ini) } : { dateTime: `${ymd(e.ini)}T${hm(e.ini)}:00` }, updated: e.upd.toISOString(), status: 'confirmed' }));

// ---- la base de datos de la app ----
let actos = []; let calsync = { cancelar: [] }; const cfgGcal = { ignore: [] };
const acto = (id) => actos.find((a) => a.id === id);
const guardaApp = (id, cambios) => { const ts = tic(); Object.assign(acto(id), cambios, { updPor: 'Vicente', updT: ts, upd: ts }); }; // como «Guardar» en la ficha
const horaria = () => { const r = sincronizar(feed(), actos, cfgGcal, HOY, tic()); for (const [id, d] of r.writes) { const i = actos.findIndex((a) => a.id === id); if (i >= 0) actos[i] = { ...d, id }; else actos.push({ ...d, id }); } return r; };
const servidor = (body) => {
  if (body.accion === 'pendientes') return pendientes(actos, calsync, HOY);
  for (const h of body.hechos || []) { const a = acto(h.id); if (a) Object.assign(a, { gcal: h.gcal, gupd: h.gupd, gcalH: h.gcalH }); }
  const c = new Set(body.cancelados || []); calsync.cancelar = calsync.cancelar.filter((x) => !c.has(x)); return { ok: true };
};

// ---- el script de Google, tal cual, con los servicios de Google simulados ----
const ctx = vm.createContext({
  CalendarApp: { getCalendarById: () => cal, getDefaultCalendar: () => cal },
  PropertiesService: { getScriptProperties: () => ({ getProperty: () => 'secreto' }) },
  UrlFetchApp: { fetch: (u, o) => { if (o.headers['x-cal'] !== 'secreto') throw new Error('sin secreto'); const r = JSON.stringify(servidor(JSON.parse(o.payload))); return { getResponseCode: () => 200, getContentText: () => r }; } },
  Utilities: {
    parseDate: (s) => { const [f, h] = s.split(' '); const [y, m, d] = f.split('-').map(Number); const [H, M] = h.split(':').map(Number); return new Date(y, m - 1, d, H, M); },
    formatDate: (d, tz, fmt) => (fmt === 'HH:mm' ? hm(d) : d.toISOString().replace(/\.\d{3}Z$/, '.000Z')),
  },
  ScriptApp: { getProjectTriggers: () => [], newTrigger: () => ({ timeBased: () => ({ everyMinutes: () => ({ create() {} }) }) }) },
});
vm.runInContext(fs.readFileSync(path.join(RAIZ, 'google-calendar/Calendario.gs'), 'utf8'), ctx);
const pasar = () => vm.runInContext('pasarAlCalendario()', ctx);
const ev = (id) => cal.getEventById(acto(id).gcal + '@google.com');

console.log('Actos nuevos de la app → calendario');
actos.push({ id: 'n1', titulo: 'Fiesta de Reyes', fecha: '2027-01-20', hora: '18:00', estado: 'Confirmado', pueblo: 'Agost', lugar: 'Plaza', creado: tic(), upd: reloj, updT: reloj });
actos.push({ id: 'n2', titulo: 'Boda Ana', fecha: '2027-02-14', hora: '', estado: 'Pendiente', pueblo: 'Novelda', creado: tic(), upd: reloj, updT: reloj });
actos.push({ id: 'viejo', titulo: 'Importado sin calendario', fecha: '2027-03-01', estado: 'Confirmado' });
let r = pasar();
ver(eventos.length === 2, 'se crean 2 eventos (el acto antiguo importado no se toca)');
let e1 = ev('n1'); ver(e1 && e1.t === 'Fiesta de Reyes' && hm(e1.ini) === '18:00' && hm(e1.fin) === '20:00' && e1.loc === 'Agost', 'el acto con hora va de 18:00 a 20:00, con el pueblo como ubicación');
let e2 = ev('n2'); ver(e2 && e2.todo && e2.t === 'Posible Boda Ana', 'el pendiente sin hora va todo el día y con «Posible» delante');
ver(pendientes(actos, calsync, HOY).crear.length === 0, 'la siguiente vez ya no hay nada que crear');
pasar(); ver(eventos.length === 2, 'no se duplica aunque el script pase otra vez');

console.log('La sincronización de cada hora lo lee igual');
r = horaria();
ver(actos.length === 3, 'no aparece ningún acto duplicado desde Google');
ver(acto('n1').titulo === 'Fiesta de Reyes' && acto('n1').hora === '18:00' && acto('n1').fecha === '2027-01-20', 'el acto sigue igual en la app');
ver(acto('n2').estado === 'Pendiente' && acto('n2').titulo === 'Boda Ana', '«Posible» se lee como Pendiente');
ver(pendientes(actos, calsync, HOY).cambiar.length === 0, 'y no hay nada que devolver al calendario');

console.log('Cambios hechos en la app → calendario');
guardaApp('n1', { fecha: '2027-01-21' }); guardaApp('n2', { estado: 'Confirmado', titulo: 'Boda de Ana' });
pasar(); e1 = ev('n1'); e2 = ev('n2');
ver(ymd(e1.ini) === '2027-01-21' && hm(e1.ini) === '18:00', 'cambia la fecha y se mantiene la hora');
ver(e2.t === 'Boda de Ana', 'al confirmar se quita «Posible» y cambia el nombre');
horaria(); ver(acto('n1').fecha === '2027-01-21' && acto('n2').estado === 'Confirmado', 'la sincronización no deshace los cambios');

console.log('Eventos que ya estaban en el calendario');
const pr = cal.createAllDayEvent('Procesión San Pascual 12-13:30h', new Date(2027, 0, 25, 12), { location: 'Monforte del Cid' });
const de = cal.createAllDayEvent('Desfile 11h', new Date(2027, 0, 26, 12), { location: 'Agost' });
horaria();
const pa = actos.find((a) => a.gcal === pr.id.replace('@google.com', '')), da = actos.find((a) => a.gcal === de.id.replace('@google.com', ''));
ver(pa && pa.gcalH && pa.hora === '12:00', 'el evento del calendario entra en la app con su huella');
guardaApp(pa.id, { estado: 'Cancelado' }); guardaApp(da.id, { hora: '13:00' }); pasar();
ver(pr.t === 'CANCELADO Procesión San Pascual 12-13:30h', 'cancelado en la app → «CANCELADO» delante, sin tocar el resto del título');
ver(de.t === 'Desfile 13h' && de.todo, 'nueva hora en un evento de todo el día → se cambia en el título');
horaria();
ver(acto(pa.id).estado === 'Cancelado' && acto(pa.id).titulo === 'Procesión San Pascual', 'la app lee «CANCELADO» como Cancelado');
ver(acto(da.id).hora === '13:00', 'y la nueva hora');

console.log('Borrar en la app');
calsync.cancelar.push(acto('n1').gcal); actos = actos.filter((a) => a.id !== 'n1'); // lo que hace el botón Borrar
pasar(); ver(e1.t === 'CANCELADO Fiesta de Reyes' && calsync.cancelar.length === 0, 'borrado en la app → «CANCELADO» en el calendario');

console.log('Si cambian en Google Calendar, manda Google');
de.setAllDayDate(new Date(2027, 0, 27, 12)); horaria();
ver(acto(da.id).fecha === '2027-01-27' && pendientes(actos, calsync, HOY).cambiar.length === 0, 'el cambio del calendario llega a la app y no rebota');

console.log('Rellenar la huella de los actos ya unidos');
const vj = cal.createAllDayEvent('Tardeo 19h', new Date(2027, 1, 1, 12), {});
actos.push({ id: 'unido', titulo: 'Tardeo', fecha: '2027-02-01', hora: '19:00', estado: 'Confirmado', gcal: vj.id.replace('@google.com', ''), gupd: vj.upd.toISOString() });
horaria(); ver(!!acto('unido').gcalH, 'los actos que ya estaban unidos reciben su huella en la siguiente hora');

console.log('Hora escrita a mano en la app («11:30, después de la misa»)');
actos.push({ id: 'libre', titulo: 'Procesión', fecha: '2027-04-02', hora: '11:30, después de la misa', estado: 'Confirmado', pueblo: 'Elda', creado: tic(), upd: reloj, updT: reloj });
actos.push({ id: 'sinh', titulo: 'Pasacalles', fecha: '2027-04-03', hora: 'por la tarde', estado: 'Confirmado', pueblo: 'Elda', creado: tic(), upd: reloj, updT: reloj });
pasar();
let el = ev('libre'), es = ev('sinh');
ver(el && !el.todo && hm(el.ini) === '11:30', 'al calendario va solo la hora (11:30)');
ver(es && es.todo, 'sin una hora clara, va como evento de todo el día');
horaria(); ver(acto('libre').hora === '11:30, después de la misa' && acto('sinh').hora === 'por la tarde', 'la sincronización de cada hora no borra lo escrito en la app');
guardaApp('libre', { hora: '11:30, después de misa mayor' }); pasar(); horaria();
ver(hm(ev('libre').ini) === '11:30' && acto('libre').hora === '11:30, después de misa mayor', 'cambiar solo el texto no mueve el evento ni se pierde');
guardaApp('libre', { hora: '12:00 (misa)' }); pasar(); horaria();
ver(hm(ev('libre').ini) === '12:00' && acto('libre').hora === '12:00 (misa)', 'cambiar la hora sí mueve el evento');

console.log(fallos ? `${fallos} FALLO(S)` : 'TODO OK'); process.exit(fallos ? 1 : 0);
