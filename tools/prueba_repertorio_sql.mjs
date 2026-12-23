// Prueba de supabase/12-repertorio.sql en un Postgres de prueba (PGlite): quien lleva «repertorio» solo cambia el repertorio.
// Uso:  NODE_PATH=<carpeta con node_modules/@electric-sql/pglite> node tools/prueba_repertorio_sql.mjs
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(path.join(process.env.NODE_PATH || RAIZ, 'x.js'));
const { PGlite } = await import(req.resolve('@electric-sql/pglite'));
let fallos = 0; const ver = (c, t) => { console.log((c ? '  OK   ' : '  FALLO ') + t); if (!c) fallos++; };
const db = new PGlite();
await db.exec(`
  create schema auth; create table sesion (rol text, zonas text[]); insert into sesion values ('authenticated', array['inventario','repertorio']);
  create function auth.role() returns text language sql as $$ select rol from sesion $$;
  create table public.equipo (nombre text primary key, email text unique, zonas text[] not null default '{}');
  create function public.mis_zonas() returns text[] language sql as $$ select zonas from sesion $$;
  create function public.tengo(z text) returns boolean language sql as $$ select z = any(public.mis_zonas()) or 'admin' = any(public.mis_zonas()) $$;
  create table public.actos (id text primary key, data jsonb, upd timestamptz);
  insert into public.actos values ('a1', '{"titulo":"Fiesta","importe":500,"repertorio":""}', now());
  create role authenticated;
`);
await db.exec(fs.readFileSync(path.join(RAIZ, 'supabase/12-repertorio.sql'), 'utf8'));
const cambia = async (data) => { try { await db.query('update public.actos set data=$1, upd=now() where id=$2', [data, 'a1']); return true; } catch (e) { return e.message; } };
const como = (zonas) => db.query('update sesion set zonas=$1', [zonas]);
ver((await db.query("select zonas from public.equipo where nombre='Alejandro Abellán'")).rows[0].zonas.join(',') === 'inventario,repertorio', 'Alejandro Abellán dado de alta con Inventario y Repertorio');
ver(await cambia({ titulo: 'Fiesta', importe: 500, repertorio: 'Paquito', updPor: 'Alejandro Abellán', upd: 1, updT: 1 }) === true, 'el encargado del repertorio puede cambiar el repertorio');
ver(typeof await cambia({ titulo: 'Fiesta', importe: 900, repertorio: 'Paquito' }) === 'string', 'pero no el importe ni nada más');
await como(['cuadrantes']);
ver(await cambia({ titulo: 'Fiesta cambiada', importe: 500, repertorio: 'Paquito' }) === true, 'Cuadrantes sigue cambiando todo');
console.log(fallos ? `${fallos} FALLO(S)` : 'TODO OK'); process.exit(fallos ? 1 : 0);
