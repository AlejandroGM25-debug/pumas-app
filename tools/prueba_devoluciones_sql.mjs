// Prueba de la regla de la base de datos de supabase/09-devoluciones.sql en un Postgres de prueba (PGlite), sin tocar Supabase.
// Uso:  NODE_PATH=<carpeta con node_modules/@electric-sql/pglite> node tools/prueba_devoluciones_sql.mjs   (npm i @electric-sql/pglite@0.2)
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(path.join(process.env.NODE_PATH || RAIZ, 'x.js'));
const { PGlite } = await import(req.resolve('@electric-sql/pglite'));
let fallos = 0; const ver = (c, t) => { console.log((c ? '  OK   ' : '  FALLO ') + t); if (!c) fallos++; };
const db = new PGlite();
// lo mínimo de Supabase: auth.role(), la sesión y public.tengo() como en 01-base-de-datos.sql
await db.exec(`
  create schema auth;
  create table sesion (rol text, zonas text[]);
  insert into sesion values ('authenticated', array['tesoreria']);
  create function auth.role() returns text language sql as $$ select rol from sesion $$;
  create table public.equipo (nombre text primary key, email text unique, zonas text[] not null default '{}');
  insert into public.equipo values ('Roberto Sirvent','r@x',array['tesoreria','sanciones','cuadrantes']),('Vicente Calpena','v@x',array['cuadrantes','tesoreria']),('Antonio Asensi','a@x',array['cuadrantes','tesoreria']);
  create function public.mis_zonas() returns text[] language sql as $$ select zonas from sesion $$;
  create function public.tengo(z text) returns boolean language sql as $$ select z = any(public.mis_zonas()) or 'admin' = any(public.mis_zonas()) $$;
  create table public.movs (id text primary key, data jsonb, upd timestamptz);
`);
await db.exec(fs.readFileSync(path.join(RAIZ, 'supabase/09-devoluciones.sql'), 'utf8'));
const como = (zonas, rol = 'authenticated') => db.query('update sesion set rol=$1, zonas=$2', [rol, zonas]);
const guarda = async (id, data) => { try { await db.query('insert into public.movs (id,data,upd) values ($1,$2,now()) on conflict (id) do update set data=excluded.data, upd=excluded.upd', [id, data]); return true; } catch (e) { return e.message; } };
const borra = async (id) => { try { await db.query('delete from public.movs where id=$1', [id]); return true; } catch (e) { return e.message; } };
const zonas = async (n) => (await db.query('select zonas from public.equipo where nombre=$1', [n])).rows[0].zonas;
const g = { tipo: 'Gasto', concepto: 'Cuerdas', importe: 40, pagadoPor: 'Alejandro Gandía', devEstado: 'Pendiente', devCuenta: '', devFecha: '' };

ver((await zonas('Roberto Sirvent')).includes('devoluciones') && (await zonas('Vicente Calpena')).includes('devoluciones') && !(await zonas('Antonio Asensi')).includes('devoluciones'), 'Roberto y Vicente reciben la zona «devoluciones»; Antonio no');
await como(['tesoreria']);
ver(await guarda('g1', g) === true, 'Tesorería apunta una compra adelantada (pendiente)');
ver(await guarda('g1', { ...g, notas: 'con ticket' }) === true, 'Tesorería puede cambiar otras cosas mientras está pendiente');
ver(typeof await guarda('g1', { ...g, devEstado: 'Devuelto', devCuenta: 'Efectivo', devFecha: '2026-12-21' }) === 'string', 'Tesorería NO puede marcarla como devuelta');
ver(typeof await guarda('g2', { ...g, devEstado: 'Devuelto', devCuenta: 'Efectivo' }) === 'string', 'ni crearla ya devuelta');
await como(['tesoreria', 'devoluciones']);
ver(await guarda('g1', { ...g, devEstado: 'Devuelto', devCuenta: 'Efectivo', devFecha: '2026-12-21' }) === true, 'quien lleva Devoluciones sí la marca como devuelta');
await como(['tesoreria']);
const dev = { ...g, devEstado: 'Devuelto', devCuenta: 'Efectivo', devFecha: '2026-12-21' };
ver(await guarda('g1', { ...dev, notas: 'otra nota' }) === true, 'Tesorería puede seguir editando la nota de una compra devuelta');
ver(typeof await guarda('g1', { ...dev, devEstado: 'Pendiente' }) === 'string', 'pero no devolverla a pendiente');
ver(typeof await guarda('g1', { ...dev, devCuenta: 'Cajamar' }) === 'string', 'ni cambiar la cuenta de la devolución');
ver(typeof await guarda('g1', { ...dev, importe: 50 }) === 'string', 'ni el importe');
ver(typeof await borra('g1') === 'string', 'ni borrarla');
await como(['admin']);
ver(await guarda('g1', { ...dev, devEstado: 'Pendiente', devCuenta: '', devFecha: '' }) === true, 'el admin sí puede cambiarla');
await como([], 'service_role');
ver(await guarda('g3', dev) === true, 'las funciones del servidor no se ven afectadas');
await como(['tesoreria']);
ver(await guarda('g4', { tipo: 'Gasto', concepto: 'Cinta', importe: 10, cuenta: 'Cajamar' }) === true && await borra('g4') === true, 'las compras normales siguen igual');
console.log(fallos ? `${fallos} FALLO(S)` : 'TODO OK'); process.exit(fallos ? 1 : 0);
