# Pruebas automáticas de la app

Ninguna toca datos reales: usan `mock-supabase.js` (un Supabase simulado) o un calendario simulado.
Tras cada cambio, todas deben acabar en «TODO OK».

| Prueba | Qué comprueba | Cómo se lanza |
| --- | --- | --- |
| `prueba_cobros.py` | Cobros con confirmación, repartidos, Deshacer, Cobrados; todas las pestañas abren | `python3 tools/prueba_cobros.py` |
| `prueba_listas.py` | Clientes e instrumentos (sugerencias y forma única) | `python3 tools/prueba_listas.py` |
| `prueba_coches.py` | Paradas de coches y «ya está en el pueblo» | `python3 tools/prueba_coches.py` |
| `prueba_tipos.py` | Tipos de acto propios, pueblo en el nombre de documentos, borrar → CANCELADO | `python3 tools/prueba_tipos.py` |
| `prueba_anios.py` | Filtro por año | `python3 tools/prueba_anios.py` |
| `prueba_adelantos.py` | Compras adelantadas por alguien: «Por devolver», devolución y saldo | `python3 tools/prueba_adelantos.py` |
| `prueba_ubicaciones.py` | «Más ubicaciones» del acto: quedada, aparcamiento y comienzo | `python3 tools/prueba_ubicaciones.py` |
| `prueba_repertorio_sql.mjs` | Regla de la base de datos: quien lleva «repertorio» solo cambia el repertorio | `NODE_PATH=<carpeta con @electric-sql/pglite> node tools/prueba_repertorio_sql.mjs` |
| `prueba_devoluciones_sql.mjs` | Regla de la base de datos: solo «devoluciones» marca una compra como devuelta | `NODE_PATH=<carpeta con @electric-sql/pglite> node tools/prueba_devoluciones_sql.mjs` (`npm i @electric-sql/pglite@0.2`) |
| `prueba_borrar_presupuestos.py` | Borrar presupuestos (también aceptados, con o sin su acto) y contratos | `python3 tools/prueba_borrar_presupuestos.py` |
| `prueba_sobres.py` | Tesorería › Sobres: importe de cada sobre, varios actos y desglose en billetes | `python3 tools/prueba_sobres.py` |
| `prueba_inicio.py` | Pestaña Inicio: mis tareas, tareas del grupo y sueltas, dinero, presupuestos esperando, actos con cosas por hacer | `python3 tools/prueba_inicio.py` |
| `prueba_reuniones.py` | Pestaña Reuniones: actas, asistentes, votaciones, plan de acción, PDF, campanita | `python3 tools/prueba_reuniones.py` |
| `prueba_presupuesto_precios.py` | Presupuesto: negrita en «Músicos» y precio por acto con varias actuaciones | `python3 tools/prueba_presupuesto_precios.py` |
| `prueba_mensaje_preguntar.py` | Ficha del acto: mensaje de WhatsApp para preguntar a un músico si puede venir | `python3 tools/prueba_mensaje_preguntar.py` |
| `prueba_analisis.py` | Contabilidad › Temporada: lo que deja cada acto y comparación con el año anterior; músicos sin contestar; nombres de facturas | `python3 tools/prueba_analisis.py` |
| `prueba_carpetas.py` | Cuadrantes: carpetas por municipio y carpetas hechas a mano | `python3 tools/prueba_carpetas.py` |
| `prueba_avisos.py` | Campanita, número en el icono y activar avisos en el móvil | `python3 tools/prueba_avisos.py` |
| `prueba_calendario.mjs` | Ida y vuelta con Google Calendar (script + función + sincronización) | `TZ=Europe/Madrid node tools/prueba_calendario.mjs` |
| `prueba_copia.mjs` | Función «copia» del Drive: hojas, sobres con gasolina, saldos como en la app y libro «5 Reuniones» | `node tools/prueba_copia.mjs` |
| `prueba_push.mjs` | Función «avisos»: cifrado, firma, a quién avisar; `web/sw.js` | `NODE_PATH=<carpeta con http_ece> node tools/prueba_push.mjs` (`npm i http_ece@1.2.0` en esa carpeta) |

Las `.py` necesitan Playwright (`pip install playwright`) y Chrome en `/usr/bin/google-chrome`.
