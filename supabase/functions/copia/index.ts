// @ts-nocheck
// PUMA'S BAND · Gestión — Edge Function «copia»: prepara la copia de seguridad para Google Drive.
// La llama cada hora el script de Google (Apps Script) de la cuenta pumasbandinfo.
// Solo responde si trae la cabecera x-copia con el secreto COPIA_SECRET. Solo lee: no cambia nada.
import { createClient } from 'npm:@supabase/supabase-js@2';

const CUENTAS = ['Efectivo', 'Cajamar', 'Cooperativa'];
const num = (v) => Number(v) || 0;
const limpio = (s) => String(s || '').replace(/[\\/:*?"<>|#%]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 90);

function claveSecreta() {
  try { const k = JSON.parse(Deno.env.get('SUPABASE_SECRET_KEYS') || '{}'); if (k.default) return k.default; } catch (_) { /* nada */ }
  return Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
}
async function todo(db, t) {
  const out = [];
  for (let f = 0; ; f += 1000) {
    const { data, error } = await db.from(t).select('id,data').range(f, f + 999);
    if (error) throw new Error(t + ': ' + error.message);
    out.push(...data.map((r) => ({ ...(r.data || {}), id: r.id })));
    if (data.length < 1000) break;
  }
  return out;
}

Deno.serve(async (req) => {
  try {
    const sec = Deno.env.get('COPIA_SECRET');
    if (!sec || req.headers.get('x-copia') !== sec) return new Response(JSON.stringify({ error: 'no autorizado' }), { status: 401 });
    const db = createClient(Deno.env.get('SUPABASE_URL'), claveSecreta(), { auth: { persistSession: false } });
    const [actos, musicos, movs, inv, config] = await Promise.all(['actos', 'musicos', 'movs', 'inv', 'config'].map((t) => todo(db, t)));
    const reuniones = await todo(db, 'reuniones').catch(() => []);

    const M = Object.fromEntries(musicos.map((m) => [m.id, m.nombre || m.id]));
    const I = Object.fromEntries(inv.map((i) => [i.id, i.nombre || i.id]));
    const quien = (x) => M[x] || x || '';
    const multaDe = (aid, mid) => movs.filter((m) => m.tipo === 'Multa' && num(m.importe) > 0 && m.acto === aid && m.musico === mid).reduce((s, m) => s + num(m.importe), 0);
    // igual que en la app: la gasolina de quien conduce va en su sobre; los tipos que «no son actuación» no cuentan en el dinero
    const gasDeA = (a, mid) => (a.coches || []).reduce((s, c) => s + (c.cmid === mid ? num(c.importe) : 0), 0);
    const gasRestoA = (a) => Math.max(0, num(a.gasolina) - (a.musicos || []).reduce((s, m) => s + gasDeA(a, m), 0));
    const sobreDe = (a, mid) => num(a.pagos?.[mid]) - multaDe(a.id, mid) + gasDeA(a, mid);
    const normTxt = (x) => String(x ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
    const tipos = config.find((x) => x.id === 'tipos')?.lista || [];
    const esActuacion = (a) => !tipos.some((t) => t.actuacion === false && normTxt(t.nombre) === normTxt(a?.tipo));
    const estDe = (a, mid) => a.estPago?.[mid] || (a.pagadoMus === 'Sí' ? 'Pagado' : 'No pagado');
    // cobro repartido entre cuentas (a.cobros); si no cuadra con el contrato, todo en «Cobrado en»
    const repCobro = (a) => { const t = num(a.importe), c = a.cobros; if (c && typeof c === 'object') { const e = Object.entries(c).filter(([k, v]) => CUENTAS.includes(k) && num(v) > 0); if (e.length > 1 && Math.abs(e.reduce((s, [, v]) => s + num(v), 0) - t) < 0.005) return Object.fromEntries(e.map(([k, v]) => [k, num(v)])); } return CUENTAS.includes(a.cobro) ? { [a.cobro]: t } : {}; };
    const hoy = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid' }).format(new Date());
    const ord = [...actos].sort((a, b) => String(b.fecha || '').localeCompare(a.fecha || '') || String(a.hora || '').localeCompare(b.hora || ''));
    const nombreActo = (a) => `${a.fecha || 'sin fecha'} · ${a.titulo || 'Acto'}${a.pueblo ? ' · ' + a.pueblo : ''}`;
    const carpetaActo = (a) => `${String(a.fecha || '').slice(0, 4) || 'Sin fecha'}/${limpio(`${a.fecha || ''} ${a.pueblo || ''} - ${a.titulo || 'Acto'}`)}`;

    // ---- 1 · Actos y cuadrantes
    const UBIC = [['quedada', 'Quedada'], ['aparcamiento', 'Aparcamiento'], ['comienzo', 'Comienzo']];
    const hActos = [['Fecha', 'Hora del acto', 'Especificaciones de la hora', 'Hora de quedada', 'Repertorio', 'Acto', 'Pueblo', 'Lugar del acto', 'Mapa', 'Más ubicaciones', 'Tipo', 'Estado', 'Cobrado en', 'Cliente', 'Contacto', 'Uniforme', 'Indicaciones de ropa', 'Nº músicos', 'Coches', 'Material', 'Notas']];
    const hMus = [['Fecha', 'Acto', 'Pueblo', 'Músico', 'Instrumento', 'Cobra (€)', 'Multa (€)', 'Gasolina (€)', 'Sobre (€)', 'Estado del pago', 'Firma']];
    for (const a of ord) {
      const coches = (a.coches || []).filter((c) => c.cmid || c.conductor || c.salida || c.lleva || (c.pax || []).length).map((c) => `${c.cmid ? quien(c.cmid) : quien(c.conductor) || '?'}${c.salida ? ' (sale de ' + c.salida + (c.hora ? ' a las ' + c.hora : '') + (c.horaNota ? ', ' + c.horaNota : '') + ')' : ''}${(c.pax || []).filter((m) => !(c.sube?.[m] > 0)).length ? ': ' + c.pax.filter((m) => !(c.sube?.[m] > 0)).map(quien).join(', ') : ''}${(c.paradas || []).map((x, j) => { const ps = (c.pax || []).filter((m) => c.sube?.[m] === j + 1).map(quien); return ` → parada en ${x.lugar || '?'}${x.hora ? ' a las ' + x.hora : ''}${ps.length ? ': ' + ps.join(', ') : ''}`; }).join('')}${c.lleva ? ' lleva a ' + c.lleva : ''}`).join(' | ') + ((a.yaAlli || []).length ? `${(a.coches || []).length ? ' | ' : ''}Ya en ${a.pueblo || 'el pueblo'}: ${a.yaAlli.map(quien).join(', ')}` : '');
      const mat = (a.material || []).map((m) => `${I[m.inv] || m.inv}${m.quien ? ' → ' + quien(m.quien) : ''}`).join(' | ');
      const ub = UBIC.filter(([k]) => a.ubic?.[k]?.lugar || a.ubic?.[k]?.mapa).map(([k, t]) => `${t}: ${a.ubic[k].lugar || ''}${a.ubic[k].mapa ? ' ' + a.ubic[k].mapa : ''}`).join(' | ');
      hActos.push([a.fecha || '', a.hora || '', a.horaNota || '', a.llegada || '', a.repertorio || '', a.titulo || '', a.pueblo || '', a.lugar || '', a.mapa || '', ub, a.tipo || '', a.estado || '', a.estado === 'Cobrado' ? Object.entries(repCobro(a)).map(([k, v]) => Object.keys(repCobro(a)).length > 1 ? `${k} ${v} €` : k).join(' + ') : '', a.cliente || '', a.contacto || '', a.uniforme || '', a.indicaciones || '', (a.musicos || []).length, coches, mat, a.notas || '']);
      for (const mid of a.musicos || []) {
        const cobra = num(a.pagos?.[mid]), mu = multaDe(a.id, mid), f = a.firmas?.[mid];
        const ga = gasDeA(a, mid);
        hMus.push([a.fecha || '', a.titulo || '', a.pueblo || '', quien(mid), a.inst?.[mid] || '', cobra, mu || '', ga || '', cobra - mu + ga, estDe(a, mid), f ? (f.sin ? 'Pagado sin firma' : 'Firmado') : '']);
      }
    }

    // ---- 2 · Contabilidad (antes Tesorería)
    const c = config.find((x) => x.id === 'saldos');
    const hSal = [['Cuenta', 'Saldo (€)']];
    if (c) {
      const F = c.fecha || '', b = {}; for (const k of CUENTAS) b[k] = num(c[k]); let sobres = 0;
      for (const a of actos) {
        if (!a.fecha || a.fecha < F || a.estado === 'Cancelado' || !esActuacion(a)) continue;
        if (a.estado === 'Cobrado') for (const [k, v] of Object.entries(repCobro(a))) b[k] += v;
        if (a.estPago) {
          for (const mid of a.musicos || []) { const neto = sobreDe(a, mid), e = a.estPago[mid]; if (e === 'Pagado') b.Efectivo -= neto; else if (e === 'Sobre hecho') sobres += neto; }
          if ((a.musicos || []).length && (a.musicos || []).every((mid) => a.estPago[mid] === 'Pagado')) b.Efectivo -= gasRestoA(a);
        }
      }
      for (const m of movs) {
        // compras que alguien adelantó de su bolsillo: solo restan cuando se le devuelve, de la cuenta de la devolución
        if (m.tipo === 'Gasto' && String(m.pagadoPor || '').trim()) { if (m.devEstado === 'Devuelto' && b[m.devCuenta] !== undefined && (m.devFecha || m.fecha || '') >= F) b[m.devCuenta] -= num(m.importe); continue; }
        if (!m.fecha || m.fecha < F) continue; const cu = b[m.cuenta] !== undefined ? m.cuenta : 'Efectivo', v = num(m.importe);
        if (m.tipo === 'Gasto' || m.tipo === 'Pago a músico') b[cu] -= v; else if (m.tipo === 'Ingreso extra') b[cu] += v; else if (m.tipo === 'Traspaso' && b[m.destino] !== undefined) { b[cu] -= v; b[m.destino] += v; }
      }
      for (const k of CUENTAS) hSal.push([k === 'Efectivo' ? 'Efectivo' : 'Cuenta ' + k, Math.round(b[k] * 100) / 100]);
      hSal.push(['Total', Math.round(CUENTAS.reduce((s, k) => s + b[k], 0) * 100) / 100]);
      if (sobres) hSal.push(['(en sobres hechos sin entregar)', Math.round(sobres * 100) / 100]);
      hSal.push(['Calculado desde los saldos del', F]);
    } else hSal.push(['Todavía no se han puesto saldos en la app', '']);
    const hCob = [['Fecha', 'Acto', 'Pueblo', 'Cliente', 'Importe (€)']];
    const hPag = [['Fecha', 'Acto', 'Pueblo', 'Músico', 'Sobre (€)', 'Estado']];
    for (const a of ord) {
      if (!a.fecha || a.fecha > hoy || a.estado === 'Cancelado' || !esActuacion(a)) continue;
      if (a.estado !== 'Cobrado' && num(a.importe) > 0) hCob.push([a.fecha, a.titulo || '', a.pueblo || '', a.cliente || '', num(a.importe)]);
      for (const mid of a.musicos || []) { const e = estDe(a, mid); if (e !== 'Pagado') hPag.push([a.fecha, a.titulo || '', a.pueblo || '', quien(mid), sobreDe(a, mid), e]); }
    }
    const hMov = [['Fecha', 'Tipo', 'Concepto', 'Proveedor / músico', 'Cuenta', 'Importe (€)', 'Categoría', 'Acto', 'Notas']];
    const AI = Object.fromEntries(actos.map((a) => [a.id, nombreActo(a)]));
    for (const m of [...movs].sort((a, b) => String(b.fecha || '').localeCompare(a.fecha || ''))) {
      const neg = m.tipo === 'Gasto' || m.tipo === 'Pago a músico';
      hMov.push([m.fecha || '', m.tipo || '', m.concepto || '', (m.proveedor || quien(m.musico)) + (m.tipo === 'Gasto' && m.pagadoPor ? ` (lo pagó ${m.pagadoPor}: ${m.devEstado === 'Devuelto' ? 'devuelto desde ' + (m.devCuenta || '?') : 'pendiente de devolver'})` : ''), m.tipo === 'Traspaso' ? `${m.cuenta || ''} → ${m.destino || ''}` : m.tipo === 'Multa' ? '' : m.cuenta || '', (neg ? -1 : 1) * num(m.importe), m.categoria || '', AI[m.acto] || '', m.notas || '']);
    }
    const hFir = [['Fecha del acto', 'Acto', 'Músico', 'Sobre (€)', 'Entregado el', 'Entregado por', 'Firma']];
    for (const a of ord) for (const [mid, f] of Object.entries(a.firmas || {})) {
      hFir.push([a.fecha || '', a.titulo || '', quien(mid), num(f.importe), f.fecha ? new Date(f.fecha).toLocaleString('es-ES', { timeZone: 'Europe/Madrid' }) : '', f.por || '', f.sin ? 'Pagado sin firma' : 'Firmado (imagen en la carpeta del acto)']);
    }

    // ---- 3 · Inventario y 4 · Músicos
    const hInv = [['Artículo', 'Categoría', 'Cantidad', 'Estado', 'Prestado a', 'Hay que comprar', 'Notas']];
    for (const i of [...inv].sort((a, b) => String(a.categoria || '').localeCompare(b.categoria || '') || String(a.nombre || '').localeCompare(b.nombre || ''))) hInv.push([i.nombre || '', i.categoria || '', i.cantidad ?? '', i.estado || '', i.prestadoA || i.quien || '', i.comprar || '', i.notas || '']);
    const hMu = [['Nombre', 'Instrumento', 'Teléfono', 'Estado', 'Actos este año', 'Notas']];
    const anio = hoy.slice(0, 4);
    for (const m of [...musicos].sort((a, b) => String(a.nombre || '').localeCompare(b.nombre || ''))) hMu.push([m.nombre || '', m.instrumento || '', m.telefono || '', m.activo || '', actos.filter((a) => String(a.fecha || '').startsWith(anio) && a.estado !== 'Cancelado' && (a.musicos || []).includes(m.id)).length, m.notas || '']);

    // ---- 5 · Reuniones (actas y tareas)
    const actas = reuniones.filter((r) => r.id !== 'tareas').sort((a, b) => String(b.fecha || '').localeCompare(a.fecha || ''));
    const activos = musicos.filter((m) => m.activo !== 'Baja');
    const hAct = [['Fecha', 'Hora', 'Tipo', 'Lugar', 'Estado', 'Asistentes', 'No asistieron', 'Invitados', 'Próxima reunión', 'Puntos pendientes']];
    const hPun = [['Fecha de la reunión', 'Nº', 'Punto', 'Lo que se habló', 'Lo que se decidió', 'A favor', 'En contra', 'Abstenciones']];
    const hTar = [['Tarea', 'Responsable', 'Fecha límite', 'Estado', 'De dónde sale', 'Puesta por']];
    for (const r of actas) {
      const as = new Set(r.asistentes || []);
      hAct.push([r.fecha || '', r.hora || '', r.tipo || '', r.lugar || '', r.estado || 'Borrador', (r.asistentesNom || (r.asistentes || []).map(quien)).join(', '), (r.miembros ? r.miembros.filter((n) => !(r.asistentesNom || []).includes(n)) : activos.filter((m) => !as.has(m.id)).map((m) => m.nombre)).join(', '), r.invitados || '', r.proxima?.fecha ? r.proxima.fecha + (r.proxima.hora ? ' ' + r.proxima.hora : '') : '', (r.pendientes || []).join(' | ')]);
      (r.puntos || []).forEach((p, i) => hPun.push([r.fecha || '', i + 1, p.titulo || '', p.notas || '', p.acuerdo || '', p.voto ? num(p.voto.si) : '', p.voto ? num(p.voto.no) : '', p.voto ? num(p.voto.abs) : '']));
    }
    for (const r of reuniones) for (const x of r.acciones || []) hTar.push([x.texto || '', x.resp || '', x.fecha || '', x.estado || 'Pendiente', r.id === 'tareas' ? 'Tarea suelta' : 'Reunión del ' + (r.fecha || '') + ((r.puntos || []).find((p) => p.id && p.id === x.pid)?.titulo ? ' · ' + r.puntos.find((p) => p.id === x.pid).titulo : ''), x.por || '']);
    hTar.splice(1, hTar.length - 1, ...hTar.slice(1).sort((a, b) => (a[3] === 'Hecho') - (b[3] === 'Hecho') || String(a[2] || '9999').localeCompare(String(b[2] || '9999'))));

    // ---- Archivos: documentos de cada acto, firmas y tickets (con enlace temporal de 1 hora)
    const pedir = [];
    for (const a of actos) {
      for (const d of a.docs || []) if (d.path) pedir.push({ bucket: 'documentos', path: d.path, carpeta: 'Documentos de los actos/' + carpetaActo(a), nombre: limpio(d.nombre || d.path.split('/').pop()).replace(/(\.pdf)?$/i, '') + (/\.[a-z0-9]{2,4}$/i.test(d.path) ? d.path.slice(d.path.lastIndexOf('.')) : '.pdf'), version: d.fecha || '' });
      for (const [mid, f] of Object.entries(a.firmas || {})) if (f.path) pedir.push({ bucket: 'documentos', path: f.path, carpeta: 'Documentos de los actos/' + carpetaActo(a) + '/Firmas de los sobres', nombre: limpio(`Firma ${quien(mid)} - ${num(f.importe)} euros`) + '.png', version: f.fecha || '' });
    }
    for (const m of movs) if (String(m.ticket || '').startsWith('tk/')) pedir.push({ bucket: 'tickets', path: m.ticket, carpeta: 'Tickets de Contabilidad/' + (String(m.fecha || '').slice(0, 4) || 'Sin fecha'), nombre: limpio(`${m.fecha || ''} ${m.concepto || 'ticket'} ${num(m.importe)} euros`) + m.ticket.slice(m.ticket.lastIndexOf('.')), version: '' });
    const archivos = [];
    for (const bucket of ['documentos', 'tickets']) {
      const lista = pedir.filter((p) => p.bucket === bucket); if (!lista.length) continue;
      const { data, error } = await db.storage.from(bucket).createSignedUrls(lista.map((p) => p.path), 3600);
      if (error) throw new Error('archivos: ' + error.message);
      data.forEach((r, i) => { if (r.signedUrl) archivos.push({ clave: bucket + '/' + lista[i].path + '@' + lista[i].version, carpeta: lista[i].carpeta, nombre: lista[i].nombre, url: r.signedUrl }); });
    }

    return new Response(JSON.stringify({
      generado: new Date().toISOString(),
      libros: {
        '1 Actos y cuadrantes': { 'Actos': hActos, 'Músicos por acto': hMus },
        '2 Contabilidad': { 'Saldos': hSal, 'Pendiente de cobrar': hCob, 'Pendiente de pagar': hPag, 'Movimientos': hMov, 'Entregas de sobres': hFir },
        '3 Inventario': { 'Inventario': hInv },
        '4 Músicos': { 'Músicos': hMu },
        '5 Reuniones': { 'Actas': hAct, 'Puntos y acuerdos': hPun, 'Tareas': hTar },
      },
      // texto del documento LÉEME del Drive (el script lo usa si viene; así no hay que tocar el script para cambiarlo)
      leeme: [
        '1 Actos y cuadrantes: todos los actos y, en la otra pestaña, los músicos de cada acto con lo que cobran y si están pagados.',
        '2 Contabilidad: saldos, lo pendiente de cobrar y de pagar, los movimientos y las entregas de sobres.',
        '3 Inventario: todo el material y su estado.',
        '4 Músicos: la bolsa de músicos con sus teléfonos.',
        '5 Reuniones: las actas (quién vino, los puntos, lo acordado y las votaciones) y todas las tareas.',
        'Documentos de los actos: una carpeta por año y otra por acto, con presupuestos, contratos y firmas de los sobres.',
        'Tickets de Contabilidad: las fotos de los tickets, por año.',
      ],
      archivos,
    }), { headers: { 'Content-Type': 'application/json' } });
  } catch (e) {
    return new Response(JSON.stringify({ error: String(e?.message || e) }), { status: 500, headers: { 'Content-Type': 'application/json' } });
  }
});
