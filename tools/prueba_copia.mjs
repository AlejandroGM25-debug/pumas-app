// Prueba de la función «copia» (Drive) con datos inventados, sin Supabase: comprueba las hojas nuevas y los cálculos.
// Uso:  node tools/prueba_copia.mjs
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
let fallos = 0; const ver = (c, t) => { console.log((c ? '  OK   ' : '  FALLO ') + t); if (!c) fallos++; };
const DB = {
  actos: [{ id: 'a1', fecha: '2026-12-01', titulo: 'Fiesta', pueblo: 'Agost', hora: '11:00', horaNota: 'tras la misa', llegada: '10:30', lugar: 'Plaza', mapa: 'https://maps/x', estado: 'Confirmado', importe: 500, musicos: ['m1', 'm2'], pagos: { m1: 50, m2: 40 }, estPago: { m1: 'Pagado', m2: 'Sobre hecho' },
    coches: [{ cmid: 'm1', importe: 10, salida: 'Monforte', hora: '09:00', horaNota: 'puntuales', pax: [] }], gasolina: 10, ubic: { quedada: { lugar: 'Casa de la Música', mapa: 'https://maps/q' } } },
    { id: 'a2', fecha: '2026-12-02', titulo: 'Ensayo', tipo: 'Ensayo', estado: 'Confirmado', importe: 999, musicos: [] }],
  musicos: [{ id: 'm1', nombre: 'Ana', activo: 'Activo' }, { id: 'm2', nombre: 'Berto', activo: 'Activo' }, { id: 'm3', nombre: 'Carla', activo: 'Activo' }],
  movs: [], inv: [],
  config: [{ id: 'saldos', fecha: '2026-11-30', Efectivo: 100, Cajamar: 0, Cooperativa: 0 }, { id: 'tipos', lista: [{ nombre: 'Ensayo', actuacion: false }] }],
  reuniones: [{ id: 'r1', fecha: '2026-12-20', tipo: 'Ordinaria', estado: 'Cerrada', asistentes: ['m1', 'm2'], puntos: [{ titulo: 'Bombo', acuerdo: 'Se compra', voto: { si: 7, no: 1, abs: 0 } }], acciones: [{ texto: 'Pedir presupuesto', resp: 'Berto', fecha: '2027-01-10', estado: 'Pendiente', por: 'Ana' }] },
    { id: 'tareas', suelta: true, acciones: [{ texto: 'Llamar a Elda', resp: 'Ana', estado: 'Hecho' }] }],
};
let src = fs.readFileSync(path.join(RAIZ, 'supabase/functions/copia/index.ts'), 'utf8').replace(/^import .*$/m, '');
let handler; const Deno = { env: { get: (k) => ({ COPIA_SECRET: 's' })[k] }, serve: (h) => { handler = h; } };
const createClient = () => ({ from: (t) => ({ select: () => ({ range: async (a) => a ? { data: [], error: null } : (DB[t] ? { data: DB[t].map(({ id, ...data }) => ({ id, data })), error: null } : { data: null, error: { message: 'no existe' } }) }) }),
  storage: { from: () => ({ createSignedUrls: async (L) => ({ data: L.map(() => ({ signedUrl: 'u' })), error: null }) }) } });
new Function('Deno', 'createClient', src)(Deno, createClient);
const res = await handler({ headers: { get: () => 's' } }); const j = await res.json();
if (j.error) { console.log('ERROR', j.error); process.exit(1); }
const L = j.libros, A = L['1 Actos y cuadrantes'].Actos, fila = (h, n) => Object.fromEntries(h[0].map((k, i) => [k, h[n][i]]));
const f1 = fila(A, A.findIndex((r) => r.includes('Fiesta')));
ver(f1['Hora de quedada'] === '10:30' && f1['Especificaciones de la hora'] === 'tras la misa' && f1['Lugar del acto'] === 'Plaza', 'Actos: «Hora de quedada», especificaciones de la hora y «Lugar del acto»');
ver(f1['Más ubicaciones'] === 'Quedada: Casa de la Música https://maps/q' && /puntuales/.test(f1['Coches']), 'Actos: más ubicaciones y especificaciones de la hora del coche');
const Mu = L['1 Actos y cuadrantes']['Músicos por acto'], ana = fila(Mu, Mu.findIndex((r) => r.includes('Ana')));
ver(ana['Gasolina (€)'] === 10 && ana['Sobre (€)'] === 60, 'el sobre de quien conduce lleva su gasolina (50 + 10)');
const sal = Object.fromEntries(L['2 Contabilidad'].Saldos.slice(1));
ver(sal['Efectivo'] === 40 && sal['(en sobres hechos sin entregar)'] === 40, 'saldo como en la app: 100 − 60 del sobre pagado; el ensayo (no es actuación) no cuenta');
ver(!L['2 Contabilidad']['Pendiente de cobrar'].some((r) => r.includes('Ensayo')), 'lo que no es actuación no sale en «pendiente de cobrar»');
const R = L['5 Reuniones'];
ver(R && R.Actas.length === 2 && fila(R.Actas, 1)['Asistentes'] === 'Ana, Berto' && fila(R.Actas, 1)['No asistieron'] === 'Carla', 'libro «5 Reuniones»: actas con quién vino y quién no (las tareas sueltas no son un acta)');
ver(R['Puntos y acuerdos'][1].join('|') === '2026-12-20|1|Bombo||Se compra|7|1|0', 'puntos con su acuerdo y votación');
ver(R.Tareas.length === 3 && R.Tareas[1][0] === 'Pedir presupuesto' && R.Tareas[2][4] === 'Tarea suelta', 'tareas de las actas y sueltas, primero las pendientes');
ver(j.leeme.some((t) => t.startsWith('5 Reuniones')) && j.leeme.some((t) => t.startsWith('2 Contabilidad')), 'manda el texto del LÉEME con los nombres nuevos');
DB.reuniones = undefined;
const j2 = await (await handler({ headers: { get: () => 's' } })).json();
ver(!j2.error && j2.libros['5 Reuniones'].Actas.length === 1, 'si la tabla de reuniones no existe, la copia sigue funcionando');
console.log(fallos ? `${fallos} FALLO(S)` : 'TODO OK'); process.exit(fallos ? 1 : 0);
