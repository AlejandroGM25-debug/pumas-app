/**
 * PUMA'S BAND · De la app a Google Calendar
 *
 * Este script vive en la cuenta de Google pumasbandcalendar@gmail.com (la dueña del calendario del grupo).
 * Cada 10 minutos pregunta a la app (función «calendario» de Supabase) qué tiene que pasar al calendario:
 *   - Actos nuevos creados en la app → crea el evento.
 *   - Cambios hechos en la app (nombre, fecha, hora, estado o pueblo) → los aplica al evento, tocando solo eso.
 *   - Actos cancelados o borrados en la app → pone «CANCELADO» delante del título (el evento no se borra).
 * La copia contraria (del calendario a la app) la sigue haciendo la app cada hora.
 *
 * Para instalarlo: guarda el secreto en «Configuración del proyecto › Propiedades del script» con el nombre
 * CAL_SECRET y ejecuta una vez la función «instalar».
 */

const URL_CALENDARIO = 'https://divfflrxfqahttemfsfp.supabase.co/functions/v1/calendario';
const CLAVE_PUBLICA = 'sb_publishable_sB8ZagqKo4UePZRxpiLYzQ_ZwDoOjen';
const ID_CALENDARIO = 'pumasbandcalendar@gmail.com';
const ZONA = 'Europe/Madrid';
const DURACION_HORAS = 2; // los actos con hora se apuntan con esta duración

/** Ejecuta esto UNA vez: deja el paso al calendario programado cada 10 minutos y lo hace ya la primera vez. */
function instalar() {
  for (const t of ScriptApp.getProjectTriggers()) {
    if (t.getHandlerFunction() === 'pasarAlCalendario') ScriptApp.deleteTrigger(t);
  }
  ScriptApp.newTrigger('pasarAlCalendario').timeBased().everyMinutes(10).create();
  pasarAlCalendario();
}

function llamar(cuerpo) {
  const sec = PropertiesService.getScriptProperties().getProperty('CAL_SECRET');
  if (!sec) throw new Error('Falta CAL_SECRET en las propiedades del script.');
  const r = UrlFetchApp.fetch(URL_CALENDARIO, {
    method: 'post', contentType: 'application/json', payload: JSON.stringify(cuerpo), muteHttpExceptions: true,
    headers: { 'x-cal': sec, apikey: CLAVE_PUBLICA, Authorization: 'Bearer ' + CLAVE_PUBLICA },
  });
  const txt = r.getContentText();
  if (r.getResponseCode() !== 200) throw new Error('La app respondió ' + r.getResponseCode() + ': ' + txt);
  return JSON.parse(txt);
}

// ---- cómo se escribe un acto en el calendario (la app lo vuelve a leer igual) ----
const HORA_EN_TITULO = [/\(?\b(\d{1,2})(?:[:.](\d{2}))?\s*h?\s*(?:-|–|a)\s*\d{1,2}(?:[:.]\d{2})?\s*h\b\.?\)?/i, /\(?\b(\d{1,2})[:.](\d{2})\s*h\b[^)]*\)?/i, /\(?\b(\d{1,2})\s*h\b\.?\)?/i];
function prefijo(estado) { return estado === 'Cancelado' ? 'CANCELADO ' : estado === 'Pendiente' ? 'Posible ' : ''; }
function horaTexto(hora) { return hora ? hora.replace(/^0/, '').replace(/:00$/, '') + 'h' : ''; }
// las fechas se leen siempre en hora de Madrid, aunque el script tenga otra zona horaria
function dia(fecha) { return Utilities.parseDate(fecha + ' 12:00', ZONA, 'yyyy-MM-dd HH:mm'); }
function momento(fecha, hora) { return Utilities.parseDate(fecha + ' ' + hora, ZONA, 'yyyy-MM-dd HH:mm'); }
function marcaApp(id) { return 'Apuntado desde la app de gestión (id ' + id + ')'; }
function gupdDe(ev) { return Utilities.formatDate(ev.getLastUpdated(), 'UTC', "yyyy-MM-dd'T'HH:mm:ss'.000Z'"); }
function idDe(ev) { return ev.getId().replace(/@google\.com$/i, ''); }
function buscar(cal, gcal) { try { return cal.getEventById(gcal.indexOf('@') < 0 ? gcal + '@google.com' : gcal); } catch (e) { return null; } }

function crear(cal, a) {
  // por si una vez anterior se creó y la app no se enteró: se busca por la marca de la descripción
  const ya = cal.getEventsForDay(dia(a.fecha)).filter(function (ev) { return (ev.getDescription() || '').indexOf(marcaApp(a.id)) >= 0; })[0];
  if (ya) return ya;
  const titulo = prefijo(a.estado) + a.titulo;
  const opciones = { location: a.pueblo || '', description: [a.lugar ? 'Lugar: ' + a.lugar : '', marcaApp(a.id)].filter(String).join('\n') };
  if (a.hora) { const ini = momento(a.fecha, a.hora); return cal.createEvent(titulo, ini, new Date(ini.getTime() + DURACION_HORAS * 3600000), opciones); }
  return cal.createAllDayEvent(titulo, dia(a.fecha), opciones);
}

function cambiar(cal, a) {
  const ev = buscar(cal, a.gcal); if (!ev) return null;
  const c = a.cambios || {}, todoElDia = ev.isAllDayEvent();
  if (c.titulo || c.estado || (c.hora && todoElDia)) {
    // título nuevo; en los eventos de todo el día la hora va en el título: se conserva tal cual estaba si no ha cambiado
    let horaTxt = '';
    if (todoElDia) {
      if (c.hora) horaTxt = horaTexto(a.hora);
      else { const viejo = ev.getTitle(); for (const r of HORA_EN_TITULO) { const m = viejo.match(r); if (m) { horaTxt = m[0].trim(); break; } } }
    }
    ev.setTitle((prefijo(a.estado) + a.titulo + (horaTxt ? ' ' + horaTxt : '')).trim());
  }
  if (c.fecha || (c.hora && !todoElDia)) {
    if (todoElDia) ev.setAllDayDate(dia(a.fecha));
    else {
      const dur = ev.getEndTime().getTime() - ev.getStartTime().getTime(), hora = a.hora || Utilities.formatDate(ev.getStartTime(), ZONA, 'HH:mm');
      const ini = momento(a.fecha, hora); ev.setTime(ini, new Date(ini.getTime() + dur));
    }
  }
  if (c.pueblo) ev.setLocation(a.pueblo || '');
  return ev;
}

function cancelar(cal, gcal) {
  const ev = buscar(cal, gcal); if (!ev) return true; // ya no existe: nada que hacer
  const t = ev.getTitle();
  if (!/^\s*cancelad[oa]\b/i.test(t)) ev.setTitle('CANCELADO ' + t.replace(/^\s*posible\b[\s:.-]*/i, ''));
  return true;
}

/** Lo que se ejecuta cada 10 minutos. */
function pasarAlCalendario() {
  const cal = CalendarApp.getCalendarById(ID_CALENDARIO) || CalendarApp.getDefaultCalendar();
  const p = llamar({ accion: 'pendientes' }), hechos = [], cancelados = [], fallos = [];
  for (const a of p.crear || []) {
    try { const ev = crear(cal, a); hechos.push({ id: a.id, gcal: idDe(ev), gupd: gupdDe(ev), gcalH: a.h }); }
    catch (e) { fallos.push('crear ' + a.titulo + ': ' + e.message); }
  }
  for (const a of p.cambiar || []) {
    try { const ev = cambiar(cal, a); if (ev) hechos.push({ id: a.id, gcal: a.gcal, gupd: gupdDe(ev), gcalH: a.h }); else fallos.push('no encuentro en el calendario: ' + a.titulo); }
    catch (e) { fallos.push('cambiar ' + a.titulo + ': ' + e.message); }
  }
  for (const g of p.cancelar || []) {
    try { if (cancelar(cal, g)) cancelados.push(g); } catch (e) { fallos.push('cancelar ' + g + ': ' + e.message); }
  }
  if (hechos.length || cancelados.length) llamar({ accion: 'hecho', hechos: hechos, cancelados: cancelados });
  if (fallos.length) throw new Error('Algunos actos no se pudieron pasar al calendario: ' + fallos.join(' | '));
  return { creados: (p.crear || []).length, cambiados: (p.cambiar || []).length, cancelados: cancelados.length };
}
