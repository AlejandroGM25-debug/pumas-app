"""Prueba de la pestaña Reuniones: actas, asistentes, votaciones, plan de acción, PDF, avisos (pedido por Alejandro el 22/12/2026).
Uso:  python3 tools/prueba_reuniones.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
NOM = {'m1': 'Alejandro Gandia', 'm2': 'Berto', 'm3': 'Roberto Sirvent'}  # Berto no es de la directiva; «Gandia» sin tilde a propósito
SEED = {
  'musicos': [{'id': k, 'nombre': v, 'instrumento': 'Trompeta', 'activo': 'Activo'} for k, v in NOM.items()] + [{'id': 'mb', 'nombre': 'Baja', 'activo': 'Baja'}],
  'config': [{'id': 'visto-prueba', 't': 5, 'a': {}, 'nombre': 'Prueba'}],
  'reuniones': [
    {'id': 'r25', 'fecha': '2025-12-28', 'tipo': 'Fin de año', 'estado': 'Cerrada', 'pendientes': ['Seguro de responsabilidad civil', 'Registrarnos en Novelda'], 'lugar': 'Casa de la Música', 'asistentes': ['m1', 'm2'],
     'puntos': [{'titulo': 'Estrategia 2026', 'notas': 'Crecer', 'acuerdo': 'Subir precios', 'voto': {'si': 8, 'no': 1, 'abs': 0}}],
     'acciones': [{'id': 'x1', 'texto': 'Registrarnos en el Ayto. de Novelda', 'resp': 'prueba', 'fecha': '2026-01-15', 'estado': 'Pendiente', 't': 99, 'por': 'Ana'},
                  {'id': 'x2', 'texto': 'Hecha', 'resp': 'Ana', 'estado': 'Hecho', 't': 99, 'por': 'Ana'}]},
  ],
}
fallos = []
def ver(cond, txt):
    print(('  OK   ' if cond else '  FALLO ') + txt)
    if not cond: fallos.append(txt)

class Silencio(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Silencio, directory=str(WEB)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'

def abrir(pw, zonas, seed=SEED):
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL[:-1])
    ctx.add_init_script(f'window.__SEED={json.dumps(seed)};window.__ZONAS={json.dumps(zonas)};try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    # generador de PDF simulado: guarda lo que se iba a imprimir
    ctx.route('**/pdfmake@*/**', lambda r: r.fulfill(body="window.pdfMake={createPdf:d=>{window.__pdf=d;return {getBlob:cb=>cb(new Blob(['x']))}}};", content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#reuniones'); p.wait_for_selector('#rList .rcard')
    return b, p, errores

with sync_playwright() as pw:
    b, p, errores = abrir(pw, ['cuadrantes'])
    rs = lambda: p.evaluate("window.__DB.reuniones.map(r=>({id:r.id,...r.data}))")
    print('Lista y tareas pendientes')
    ver(p.locator('nav a[href="#reuniones"]').count() == 1, 'hay una pestaña «Reuniones» en el menú')
    ver(p.is_visible('#rNew'), 'quien lleva Cuadrantes puede crear actas')
    t = p.inner_text('#rTareas')
    ver('Registrarnos en el Ayto. de Novelda' in t and 'Hecha' not in t, 'arriba salen las tareas sin terminar de todas las actas')
    p.click('#rTareas [data-rtest="r25|x1"]'); p.wait_for_timeout(300)
    ver([x['estado'] for x in rs()[0]['acciones'] if x['id'] == 'x1'] == ['En marcha'], 'tocando el estado de una tarea pasa a «En marcha»')
    nov = p.evaluate("novedades().map(x=>x.txt)")
    ver(any('Tarea para ti: Registrarnos' in x for x in nov), 'a «Prueba» le sale en la campanita la tarea que le pusieron')
    print('Nueva acta')
    p.click('#rNew'); p.wait_for_selector('#dlgReu[open]')
    p.fill('#dlgReu [data-rf="fecha"]', '2026-12-29'); p.fill('#dlgReu [data-rf="hora"]', '20:30')
    p.click('#dlgReu [data-rcasa]')
    ver(p.input_value('#dlgReu [data-rf="lugar"]') == 'Casa de la Música', '«⭐ Casa de la Música» pone el lugar')
    chips = p.eval_on_selector_all('#dlgReu [data-rasis]', 'b=>b.map(x=>[x.dataset.rasis,x.textContent])')
    ver(len(chips) == 9 and ['m1', 'Alejandro Gandia'] in chips and ['n:Pascual Sellés', 'Pascual Sellés'] in chips and not any(c[1] == 'Berto' for c in chips), 'en asistentes salen solo los 9 de la directiva (aunque no estén en músicos, y sin Berto)')
    p.click('#dlgReu [data-rasis="m1"]'); p.click('#dlgReu [data-rasis="n:Pascual Sellés"]')
    ver(p.inner_text('#ruAsN') == '2 de 9', 'cuenta quién ha venido')
    p.fill('#dlgReu [data-rf="p.0.titulo"]', 'Calendario de enero'); p.fill('#dlgReu [data-rf="p.0.notas"]', 'Se repasan las fechas')
    p.click('#dlgReu [data-rpadd]'); p.fill('#dlgReu [data-rf="p.1.titulo"]', 'Comprar bombo'); p.fill('#dlgReu [data-rf="p.1.acuerdo"]', 'Se compra')
    p.click('#dlgReu [data-rvoto="1"]'); p.fill('#dlgReu [data-rf="p.1.voto.si"]', '7'); p.fill('#dlgReu [data-rf="p.1.voto.no"]', '2')
    p.click('#dlgReu [data-rpmov="1|-1"]')
    ver(p.input_value('#dlgReu [data-rf="p.0.titulo"]') == 'Comprar bombo', 'los puntos se pueden reordenar')
    ver(p.locator('#dlgReu .rsec h3', has_text='Plan de acción').count() == 0 and p.locator('#dlgReu .rpunto [data-rxadd]').count() == 2, 'ya no hay plan de acción aparte: cada punto tiene «+ Añadir tarea»')
    p.locator('#dlgReu .rpunto').first.locator('[data-rxadd]').click()
    opts = p.eval_on_selector_all('#dlgReu [data-rxresp="0"]', 'o=>o.map(x=>x.dataset.n)')
    ver(len(opts) == 9 and 'Pascual Sellés' in opts and 'Berto' not in opts, 'la tarea se asigna tocando a los de la directiva')
    p.fill('#dlgReu [data-rf="x.0.texto"]', 'Pedir presupuesto del bombo'); p.click('#dlgReu [data-rxresp="0"][data-n="Roberto Sirvent"]'); p.click('#dlgReu [data-rxresp="0"][data-n="Pascual Sellés"]'); p.fill('#dlgReu [data-rf="x.0.fecha"]', '2027-01-10')
    rec = p.inner_text('#dlgReu .rrec')
    ver('Pendiente de la reunión del 28/12/2025' in rec and 'Seguro de responsabilidad civil' in rec and 'Registrarnos en Novelda' in rec, 'al hacer la siguiente acta, recuerda los puntos pendientes de la anterior')
    p.click('#dlgReu [data-rtraer="Seguro de responsabilidad civil"]')
    ver(p.input_value('#dlgReu [data-rf="p.2.titulo"]') == 'Seguro de responsabilidad civil' and 'Seguro' not in p.inner_text('#dlgReu .rrec'), '«Añadir al orden del día» lo pone como punto y deja de recordarlo')
    p.click('#dlgReu [data-rpdel="2"]')
    p.click('#dlgReu [data-rpenadd]'); p.fill('#dlgReu [data-rf="pendientes.0"]', 'Comprar papeles')
    p.click('#dlgReu [data-rpenpunto="1"]')
    ver(p.input_value('#dlgReu [data-rf="pendientes.1"]') == 'Calendario de enero', '«Dejar pendiente para la próxima reunión» copia el punto a pendientes')
    p.click('#dlgReu [data-rpendel="1"]')
    p.click('#dlgReu [data-rwa]'); txt = p.evaluate('navigator.clipboard.readText()')
    ver('*REUNIÓN PUMA\'S BAND*' in txt and '🕒 20:30' in txt and '📍 Casa de la Música https://maps.app.goo.gl/' in txt and '1. Comprar bombo\n2. Calendario de enero' in txt, 'copia el orden del día para WhatsApp, con el mapa de la Casa de la Música')
    p.click('#dlgReu [data-rsave]'); p.wait_for_selector('#dlgReu', state='hidden'); p.wait_for_timeout(200)
    n = [r for r in rs() if r['id'] != 'r25'][0]
    ver(n.get('pendientes') == ['Comprar papeles'], 'se guardan los puntos pendientes')
    ver(n['fecha'] == '2026-12-29' and n['asistentes'] == ['m1', 'n:Pascual Sellés'] and n['asistentesNom'] == ['Alejandro Gandia', 'Pascual Sellés'] and len(n['miembros']) == 9 and n['estado'] == 'Borrador' and n['creadoPor'] == 'Prueba', 'se guarda como borrador con fecha y asistentes')
    pid = n['puntos'][0].pop('id', None); n['puntos'][1].pop('id', None)
    ver(pid and n['acciones'][0]['pid'] == pid, 'la tarea queda dentro de su punto')
    ver(n['puntos'][0] == {'titulo': 'Comprar bombo', 'notas': '', 'acuerdo': 'Se compra', 'voto': {'si': 7, 'no': 2, 'abs': 0}}, 'el punto guarda el acuerdo y la votación')
    x = n['acciones'][0]
    ver(x['resps'] == ['Roberto Sirvent', 'Pascual Sellés'] and x['resp'] == 'Roberto Sirvent, Pascual Sellés', 'una tarea puede ser de varias personas')
    ver(x['texto'] == 'Pedir presupuesto del bombo' and x['resps'][0] == 'Roberto Sirvent' and x['estado'] == 'Pendiente' and x['por'] == 'Prueba' and x['t'] > 0, 'la tarea guarda responsable, quién la puso y cuándo (para avisar)')
    t = p.inner_text('#rList')
    ver(t.index('29') < t.index('28'), 'la lista va de la más reciente a la más antigua')
    print('Cerrar el acta, PDF y filtros')
    p.click(f'#rList [data-ropen="{n["id"]}"]'); p.wait_for_selector('#dlgReu[open]')
    p.click('#dlgReu [data-rcerrar]'); p.wait_for_timeout(300)
    ver([r for r in rs() if r['id'] == n['id']][0]['estado'] == 'Cerrada', '«Cerrar acta» la deja cerrada')
    ver('Reabrir' in p.inner_text('#dlgReu [data-rcerrar]'), 'y se puede reabrir')
    with p.expect_download() as dl: p.click('#dlgReu [data-rpdf]')
    ver(dl.value.suggested_filename == 'Acta de la reunión del 29-12-2026.pdf', 'el PDF se llama «Acta de la reunión del 29-12-2026.pdf»')
    p.wait_for_timeout(500)
    d = json.dumps(p.evaluate("window.__pdf.content"), ensure_ascii=False)
    if __import__('os').environ.get('PDF_OUT'): open(__import__('os').environ['PDF_OUT'], 'w').write(json.dumps(p.evaluate("({...window.__pdf,footer:null})"), ensure_ascii=False))
    ver('ACTA DE REUNIÓN' in d and 'Asistentes (2)' in d and 'No asistieron: ' in d and 'Roberto Sirvent' in d and 'Pascual Sellés' in d and 'Votación: 7 a favor · 2 en contra · 0 abstenciones' in d and 'Pedir presupuesto del bombo → Roberto Sirvent, Pascual Sellés' in d and 'Puntos pendientes para la próxima reunión' in d and 'Comprar papeles' in d and 'BORRADOR' not in d, 'el PDF lleva asistentes, quién faltó, votación y plan de acción')
    p.click('#dlgReu [data-ruclose]')
    ver('Para la próxima reunión' in p.inner_text('#rTareas') and 'Comprar papeles' in p.inner_text('#rTareas'), 'en Reuniones sale lo pendiente para la próxima')
    p.select_option('#rY', '2025'); ver(p.locator('#rList .rcard').count() == 1, 'filtro por año')
    p.select_option('#rY', ''); p.fill('#rq', 'bombo'); ver(p.locator('#rList .rcard').count() == 1, 'el buscador busca dentro de las actas')
    p.fill('#rq', '')
    print('Borrar')
    p.click(f'#rList [data-ropen="{n["id"]}"]'); p.wait_for_selector('#dlgReu[open]')
    ver(p.locator('#dlgReu [data-rdel]').count() == 0, 'quien lleva Cuadrantes no ve «Borrar»: solo el admin borra actas')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()

    print('Solo Inventario (Pablo y Alejandro Maestre)')
    seed = json.loads(json.dumps(SEED)); seed['reuniones'][0]['acciones'].append({'id': 'x3', 'texto': 'De otro', 'resp': 'Ana', 'estado': 'Pendiente'})
    b, p, errores = abrir(pw, ['inventario'], seed)
    ver(not p.is_visible('#rNew'), 'no puede crear actas')
    ver(p.is_enabled('#rTareas [data-rtest="r25|x1"]') and p.is_enabled('#rTareas [data-rtest="r25|x3"]'), 'puede cambiar el estado de cualquier tarea')
    p.click('#rTareas [data-rtest="r25|x1"]'); p.wait_for_timeout(300)
    ver(p.evaluate("window.__DB.reuniones[0].data.acciones.find(x=>x.id==='x1').estado") == 'En marcha', 'y se guarda')
    p.click('#rList [data-ropen="r25"]'); p.wait_for_selector('#dlgReu[open]')
    ver(p.locator('#dlgReu [data-rsave]').count() == 0 and p.is_disabled('#dlgReu [data-rf="fecha"]'), 'el acta la ve, pero sin poder cambiarla')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
    print('Inventario y Reuniones (Rubén Gandía)')
    b, p, errores = abrir(pw, ['inventario', 'reuniones'])
    ver(p.is_visible('#rNew'), 'puede crear actas')
    p.click('#rList [data-ropen="r25"]'); p.wait_for_selector('#dlgReu[open]')
    ver(p.locator('#dlgReu [data-rsave]').count() == 1 and p.is_enabled('#dlgReu [data-rf="fecha"]'), 'y editarlas')
    ver(p.locator('#dlgReu [data-rdel]').count() == 0, 'pero no borrarlas (solo el admin)')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
    print('Admin')
    b, p, errores = abrir(pw, ['tesoreria', 'admin'])
    p.click('#rList [data-ropen="r25"]'); p.wait_for_selector('#dlgReu[open]')
    p.click('#dlgReu [data-rdel]'); p.click('#dlgReu [data-rdel]'); p.wait_for_timeout(300)
    ver(p.evaluate("window.__DB.reuniones.map(r=>r.id)") == [], 'el admin sí puede borrar un acta (pulsando dos veces)')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
