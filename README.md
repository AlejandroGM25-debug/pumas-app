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

## Facturas (desde el 18 de diciembre de 2026)
- Están en Tesorería › Facturas. También se crean con «+ Factura» en la ficha del acto (pestaña Documentos) y con «Hacer factura» en la tarjeta de un presupuesto aceptado. Las puede hacer cualquiera del equipo (Cuadrantes o Tesorería).
- Tabla `facturas` (`supabase/07-facturas.sql`). Numeración FAC n/año, que vuelve a 1 cada año; la última hecha a mano en 2026 fue la 22.
- El PDF sigue el modelo de la Nº 22: datos de la agrupación, cliente, conceptos con IVA 0 %, totales, observaciones, IBAN y nota de exención.
- El IBAN, el CIF y los datos fijos se guardan en `config/agrupacion` (base de datos privada), nunca en el código.
- La factura queda «Pendiente de cobro». «Cobrada ✓» pasa sus actos a Cobrado en Cajamar. Mientras no estén cobradas, se pueden editar (conservan el número) o borrar. Borrar es para las de prueba y su número no se reutiliza; lo decidió Alejandro el 22/12/2026. Las cobradas no se borran.

## Alojamiento: Cloudflare Pages (desde el 18 de diciembre de 2026)
- El proyecto de Cloudflare Pages está conectado al repositorio de GitHub: rama `main`, sin comando de compilación y carpeta de salida `web`. La regla de caché del service worker va en `web/_headers`.
- Se dejó Netlify porque en su plan gratis cada publicación cuesta 15 de los 300 créditos del mes, y al gastarlos pausa la web.

## Reuniones (desde el 22 de diciembre de 2026)
- **Dónde y quién:** pestaña «Reuniones», con las actas ordenadas por fecha, filtro por año y buscador. Las actas las crean y editan quienes llevan Cuadrantes, Contabilidad o Sanciones, y también el admin. Quien solo lleva Inventario (Pablo García y Alejandro Maestre) las ve. Las tareas, en cambio, las crea, cambia y marca todo el equipo (decidido por Alejandro el 22/12/2026). Borrar un acta solo lo puede hacer el admin.
- **Datos:** tabla `reuniones` (`supabase/10-reuniones.sql`).
- **Contenido del acta:**
  - Fecha, hora, tipo y lugar.
  - Asistentes, marcados de los músicos activos, e invitados.
  - Orden del día: por cada punto, lo que se habló, lo que se acordó y la votación.
  - Plan de acción: acción, responsable, fecha límite y estado.
  - Próxima reunión.
- **Estado:** Borrador o Cerrada; un acta cerrada se puede reabrir.
- **Otras funciones:**
  - «Copiar orden del día» para WhatsApp.
  - PDF del acta.
  - Tarjeta de tareas pendientes de todas las actas.
- **Avisos:** el responsable de una tarea recibe aviso en la campanita y en el móvil (función `avisos`). Se le reconoce porque su nombre coincide con el que está escrito como responsable.

## Repertorio (desde el 23 de diciembre de 2026)
- **Campo:** cada acto tiene un campo «Repertorio» que sale en el WhatsApp.
- **Zona «repertorio»:** es para el encargado del repertorio, Alejandro Abellán, que además lleva Inventario.
  - Puede cambiar solo el repertorio de los actos, con el botón «Guardar repertorio». La base de datos lo vigila con `supabase/12-repertorio.sql`.
  - También edita actas y maneja tareas, y recibe los avisos.

## Zona «reuniones» (desde el 24 de diciembre de 2026)
- **Para quién:** Rubén Gandía (decidido por Alejandro), que además lleva Inventario. Correo byneux@gmail.com; alta en `supabase/13-alta-ruben.sql`.
- **Qué puede hacer:** crear y editar actas. Borrarlas sigue siendo solo del admin. Las tareas las maneja todo el equipo, y recibe los avisos de las suyas.

## Avisos de dinero e instrumentos (desde el 24 de diciembre de 2026, decididos por Alejandro)
- **Cobros atrasados:** quien lleva Contabilidad (o es admin) y tiene los avisos activados recibe un aviso en el móvil cuando un acto lleva 15 días o más hecho sin cobrar. Mientras siga sin cobrar, se le vuelve a avisar cada 7 días. Lo hace la función `avisos`.
- **Resumen del mes:** el día 1, a partir de las 9:00, toda la directiva con avisos recibe un resumen del mes anterior: actos, lo contratado, lo cobrado, lo que falta por cobrar, lo que ha quedado para el grupo y las compras.
- **Instrumentos imprescindibles:** clarinete, saxofón tenor, saxofón alto, trompeta, trombón y percusión (la percusión vale también si pone bombo, caja, batería o timbal). Si a un acto que todavía no se ha hecho le falta alguno, sale «Falta: …» en su tarjeta, en Inicio y debajo del cuadrante. Se mira el instrumento que tiene cada músico en ese acto, así que en las fichas hay que poner «Saxofón alto» o «Saxofón tenor», no solo «Saxofón».
- **Resumen del mes en la app (desde el 24 de diciembre de 2026):** está en Contabilidad › «Resumen del mes». Se elige el mes y salen:
  - Los actos, con su tipo y lo que dejó cada uno; también los otros eventos y los cancelados.
  - El dinero: contratado, cobrado, lo que falta por cobrar, lo pagado a músicos, la gasolina, lo que queda para el grupo, las compras por categoría, los ingresos extra y las sanciones.
  - La contratación: presupuestos nuevos, enviados, aceptados y rechazados; contratos; facturas hechas y cobradas.
  - Los músicos: cuántos distintos tocaron, las plazas cubiertas y los que más actos hicieron.
  - Las reuniones del mes, los actos ya apuntados para el mes siguiente y la comparación con el mismo mes del año anterior.
  - Hay un botón «Copiar para WhatsApp».
  - El aviso del día 1 trae un resumen corto; al tocarlo se abre esta página (`#resumen`) con el mes anterior.

## Cuadrantes por municipio (desde el 28 de diciembre de 2026, pedido por Alejandro)
- Junto al año hay un desplegable para elegir entre **«Por fecha»**, como siempre, y **«Por municipio»**.
- **Por municipio** hay una carpeta por pueblo, en orden alfabético, con todos sus actos; arriba sale la lista de municipios para saltar a cada uno.
- Las carpetas se forman solas según el campo «Pueblo» del acto, sin tener en cuenta mayúsculas, tildes ni espacios.
- Cada uno lo elige en su móvil y la app lo recuerda.
- **Nuestras carpetas (desde el 28 de diciembre de 2026, pedido por Vicente):** es la tercera opción del desplegable. Quien lleva Cuadrantes crea carpetas a mano con «+ Carpeta»: les pone un nombre y marca los actos que van dentro, que pueden ser de cualquier pueblo o fecha.
  - Un acto solo puede estar en una carpeta. Si se marca en otra, se mueve.
  - Con «Editar carpeta» se cambia el nombre o los actos, o se borra la carpeta; al borrarla, los actos no se borran.
  - Debajo de las carpetas salen los actos que no están en ninguna.
  - Se guardan en `config/carpetas`.

## «Margen del grupo» (corregido el 28 de diciembre de 2026)
- **Cálculo:** lo que deja cada acto (contrato − músicos con sus multas restadas − gasolina, igual que en su ficha) + ingresos extra − gastos − pagos a músicos apuntados aparte.
- **Actos sin músicos apuntados** (los importados de 2024 y 2025): cuentan con su «bote» guardado.
- **Antes** se contaba dos veces lo que dejaba cada acto.
- **Por qué no hubo que aclararlo:** Alejandro decidió dejar de lado el «bote» del Excel antiguo, porque desde el 1 de enero de 2027 todo va en la app.
