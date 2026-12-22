/**
 * PUMA'S BAND · Copia de la app en Google Drive
 *
 * Este script vive en la cuenta de Google de pumasbandinfo. Cada hora pide a la app
 * (app.pumasband.com) todos sus datos y los copia en la carpeta
 * «PUMA'S BAND · Copia de la app» de Google Drive:
 *   - 1 Actos y cuadrantes, 2 Contabilidad, 3 Inventario, 4 Músicos y 5 Reuniones (hojas de cálculo)
 *   - Documentos de los actos (presupuestos, contratos y firmas de los sobres, por acto)
 *   - Tickets de Contabilidad
 *   - LÉEME (cuándo usar la copia y a qué hora se actualizó)
 *
 * La copia va en un solo sentido: de la app al Drive. Lo que se cambie en el Drive
 * se pierde en la siguiente actualización.
 *
 * Para instalarlo: guarda el secreto en «Propiedades del script» con el nombre
 * COPIA_SECRET y ejecuta una vez la función «instalar».
 */

const URL_COPIA = 'https://divfflrxfqahttemfsfp.supabase.co/functions/v1/smooth-handler'; // en Supabase la función se llama «copia», pero su dirección es smooth-handler;
const CLAVE_PUBLICA = 'sb_publishable_sB8ZagqKo4UePZRxpiLYzQ_ZwDoOjen';
const NOMBRE_CARPETA = "PUMA'S BAND · Copia de la app";
const GRANATE = '#4a1518';
const MAX_MINUTOS = 4.5; // los archivos que no dé tiempo a copiar se copian en la siguiente hora

/** Ejecuta esto UNA vez: deja la copia programada cada hora y hace la primera copia. */
function instalar() {
  for (const t of ScriptApp.getProjectTriggers()) {
    if (t.getHandlerFunction() === 'actualizarCopia') ScriptApp.deleteTrigger(t);
  }
  ScriptApp.newTrigger('actualizarCopia').timeBased().everyHours(1).create();
  actualizarCopia();
}

/** Lo que se ejecuta cada hora. */
function actualizarCopia() {
  const inicio = Date.now();
  const props = PropertiesService.getScriptProperties();
  const secreto = props.getProperty('COPIA_SECRET');
  if (!secreto) throw new Error('Falta el secreto: añade COPIA_SECRET en Configuración del proyecto › Propiedades del script.');

  const raiz = carpetaRaiz_(props);
  const res = UrlFetchApp.fetch(URL_COPIA, {
    method: 'post', muteHttpExceptions: true,
    headers: { 'x-copia': secreto, apikey: CLAVE_PUBLICA }, payload: '{}', contentType: 'application/json',
  });
  if (res.getResponseCode() !== 200) {
    leeme_(raiz, props, null, 'La última actualización falló (' + res.getResponseCode() + '): ' + res.getContentText().slice(0, 200));
    throw new Error('La app no ha devuelto los datos (' + res.getResponseCode() + '): ' + res.getContentText().slice(0, 300));
  }
  const datos = JSON.parse(res.getContentText());

  // 1) Hojas de cálculo
  for (const nombreLibro of Object.keys(datos.libros)) escribirLibro_(raiz, props, nombreLibro, datos.libros[nombreLibro]);

  // 2) Archivos (presupuestos, contratos, firmas, tickets): solo los nuevos o cambiados
  const cache = {};
  let copiados = 0, pendientes = 0;
  for (const a of datos.archivos) {
    if ((Date.now() - inicio) / 60000 > MAX_MINUTOS) { pendientes++; continue; }
    const carpeta = subcarpeta_(raiz, a.carpeta, cache);
    const existentes = carpeta.getFilesByName(a.nombre);
    let yaEsta = false;
    while (existentes.hasNext()) {
      const f = existentes.next();
      if (f.getDescription() === a.clave) yaEsta = true; else f.setTrashed(true); // versión antigua
    }
    if (yaEsta) continue;
    const r = UrlFetchApp.fetch(a.url, { muteHttpExceptions: true });
    if (r.getResponseCode() !== 200) continue;
    carpeta.createFile(r.getBlob().setName(a.nombre)).setDescription(a.clave);
    copiados++;
  }

  leeme_(raiz, props, datos.generado, pendientes ? 'Quedan ' + pendientes + ' archivos por copiar: se copiarán en la próxima hora.' : '', datos.leeme);
  console.log('Copia hecha. Archivos nuevos: ' + copiados + (pendientes ? ' · pendientes: ' + pendientes : ''));
}

// ---------- ayudantes ----------

function carpetaRaiz_(props) {
  const id = props.getProperty('CARPETA_ID');
  if (id) { try { const f = DriveApp.getFolderById(id); if (!f.isTrashed()) return f; } catch (e) { /* se volvió a crear */ } }
  const f = DriveApp.createFolder(NOMBRE_CARPETA);
  props.setProperty('CARPETA_ID', f.getId());
  return f;
}

function subcarpeta_(raiz, ruta, cache) {
  if (cache[ruta]) return cache[ruta];
  let actual = raiz;
  for (const parte of ruta.split('/')) {
    const it = actual.getFoldersByName(parte);
    actual = it.hasNext() ? it.next() : actual.createFolder(parte);
  }
  cache[ruta] = actual;
  return actual;
}

function archivoEnCarpeta_(raiz, props, clave, crear) {
  const id = props.getProperty(clave);
  if (id) { try { const f = DriveApp.getFileById(id); if (!f.isTrashed()) return f.getId(); } catch (e) { /* se volvió a crear */ } }
  const nuevoId = crear();
  DriveApp.getFileById(nuevoId).moveTo(raiz);
  props.setProperty(clave, nuevoId);
  return nuevoId;
}

function escribirLibro_(raiz, props, nombreLibro, hojas) {
  const id = archivoEnCarpeta_(raiz, props, 'LIBRO_' + nombreLibro, function () { return SpreadsheetApp.create(nombreLibro).getId(); });
  const ss = SpreadsheetApp.openById(id);
  const nombres = Object.keys(hojas);
  nombres.forEach(function (nombre, i) {
    const filas = hojas[nombre];
    let sh = ss.getSheetByName(nombre);
    if (!sh) sh = ss.insertSheet(nombre, i);
    sh.clear();
    const ancho = Math.max.apply(null, filas.map(function (f) { return f.length; }));
    const valores = filas.map(function (f) {
      const r = f.map(function (v) { return typeof v === 'string' && /^[=+@]/.test(v) ? "'" + v : v; }); // nunca fórmulas
      while (r.length < ancho) r.push('');
      return r;
    });
    if (sh.getMaxRows() < valores.length) sh.insertRowsAfter(sh.getMaxRows(), valores.length - sh.getMaxRows());
    if (sh.getMaxColumns() < ancho) sh.insertColumnsAfter(sh.getMaxColumns(), ancho - sh.getMaxColumns());
    sh.getRange(1, 1, valores.length, ancho).setValues(valores);
    sh.getRange(1, 1, 1, ancho).setFontWeight('bold').setBackground(GRANATE).setFontColor('#ffffff');
    sh.setFrozenRows(1);
    if (sh.getMaxColumns() > ancho) sh.deleteColumns(ancho + 1, sh.getMaxColumns() - ancho);
    sh.autoResizeColumns(1, ancho);
  });
  for (const sh of ss.getSheets()) if (nombres.indexOf(sh.getName()) < 0 && ss.getSheets().length > 1) ss.deleteSheet(sh);
}

function leeme_(raiz, props, generado, aviso, lista) {
  const id = archivoEnCarpeta_(raiz, props, 'LEEME', function () { return DocumentApp.create('LÉEME').getId(); });
  const doc = DocumentApp.openById(id), b = doc.getBody();
  const cuando = generado ? Utilities.formatDate(new Date(generado), 'Europe/Madrid', "EEEE d 'de' MMMM 'a las' HH:mm") : '';
  b.clear();
  b.appendParagraph("Copia de la app de Puma's Band").setHeading(DocumentApp.ParagraphHeading.HEADING1);
  if (cuando) b.appendParagraph('Última actualización: ' + cuando + '.').setBold(true);
  if (aviso) b.appendParagraph(aviso).setForegroundColor('#c0392b');
  b.appendParagraph('Qué es').setHeading(DocumentApp.ParagraphHeading.HEADING2);
  b.appendParagraph('Es una copia de todo lo que hay en app.pumasband.com. Se actualiza sola cada hora. Úsala solo si la app no funciona o no consigues entrar.');
  b.appendParagraph('Qué hay en cada sitio').setHeading(DocumentApp.ParagraphHeading.HEADING2);
  (lista && lista.length ? lista : [
    '1 Actos y cuadrantes: todos los actos y, en la otra pestaña, los músicos de cada acto con lo que cobran y si están pagados.',
    '2 Contabilidad: saldos, lo pendiente de cobrar y de pagar, los movimientos y las entregas de sobres.',
    '3 Inventario: todo el material y su estado.',
    '4 Músicos: la bolsa de músicos con sus teléfonos.',
    'Documentos de los actos: una carpeta por año y otra por acto, con presupuestos, contratos y firmas de los sobres.',
    'Tickets de Contabilidad: las fotos de los tickets, por año.',
  ]).forEach(function (t) { b.appendListItem(t).setGlyphType(DocumentApp.GlyphType.BULLET); });
  b.appendParagraph('Importante').setHeading(DocumentApp.ParagraphHeading.HEADING2);
  b.appendParagraph('No cambies nada aquí: la copia se sobrescribe cada hora y lo que cambies se pierde. Si hay que apuntar algo mientras la app no funciona, apúntalo aparte (en papel o en WhatsApp) y pásalo a la app cuando vuelva.');
  doc.saveAndClose();
}
