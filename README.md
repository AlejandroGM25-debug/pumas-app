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

## Plan B (desde el 14 de diciembre de 2026)
- **Sin conexión:** la app guarda en cada móvil la última copia de los datos (`localStorage`, clave `pumasCopia`) y `web/sw.js` guarda la página. Sin internet se abre en modo solo consulta, con una barra que dice de cuándo es la copia. Al pulsar «Salir» se borra la copia del móvil.
- **Copia en Google Drive (cuenta pumasbandinfo):**
  - La función `supabase/functions/copia` solo lee. Responde únicamente con la cabecera `x-copia` = secreto `COPIA_SECRET` y tiene verify JWT desactivado.
  - El script `google-drive/Copia.gs` (Apps Script) la llama cada hora y rellena la carpeta «PUMA'S BAND · Copia de la app»:
    - 4 hojas de cálculo;
    - PDFs y firmas por acto;
    - tickets;
    - un LÉEME.
  - La copia va en un solo sentido: de la app al Drive.

## Presupuestos (desde el 18 de diciembre de 2026, a propuesta de Vicente)
- Pestaña propia, «Presupuestos». Los presupuestos se crean sin acto y se guardan en la tabla `presupuestos` (`supabase/06-presupuestos.sql`). Estados: Borrador (sin enviar), Enviado, Aceptado y Rechazado, con historial de quién y cuándo.
- **Cambio de regla aprobado por Alejandro:** al marcar un presupuesto como «Aceptado», **la app crea el acto** (Confirmado, uno por fecha) con el presupuesto dentro. Esos actos no salen en Google Calendar. Si después se crean allí con el mismo día y un nombre parecido, la sincronización los une, porque nunca borra actos sin `gcal`.
- El contrato se hace desde la tarjeta del presupuesto aceptado y se guarda en el acto. «Comparar precios» (antes en Cuadrantes) está ahora dentro de Presupuestos.
