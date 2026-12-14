# Puma's Band · Gestión (app.pumasband.com)

App de gestión de la charanga PUMA'S BAND: Calendario, Cuadrantes, Tesorería e Inventario.

- **`web/`**: la app completa, lo que publica Netlify (`index.html`, logo, icono y fuente).
- **`supabase/`**: lo que hay montado en Supabase.
  - `01-base-de-datos.sql`: tablas, equipo y permisos por zona.
  - `02-correo-acceso.html`: plantilla del correo de acceso.
  - `03-permisos-funcion.sql`: permisos de la función interna.
  - `04-reloj-gcal.sql`: copia de Google Calendar cada hora.
  - `05-documentos.sql`: numeración de presupuestos y contratos y carpeta privada de PDFs.
  - `functions/gcal/index.ts`: la función que lee Google Calendar.
- **`netlify.toml`**: le dice a Netlify que publique la carpeta `web`.

Los **datos** del grupo no están aquí: viven en Supabase. Nunca subir archivos de datos (.json) a este repositorio.

Cada cambio que se sube a la rama `main` lo publica Netlify solo en uno o dos minutos.
Las funciones y el SQL de Supabase no se publican solos: se pegan a mano en el panel de Supabase.
