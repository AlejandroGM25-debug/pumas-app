"""Prueba de la pestaña Inicio: tareas (mías, del grupo y sueltas), dinero, presupuestos esperando y actos a los que les falta algo (pedido por Alejandro el 22/12/2026).
Uso:  python3 tools/prueba_inicio.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
import datetime
HOY = datetime.date.today()
F = lambda d: (HOY + datetime.timedelta(days=d)).isoformat()
NOM = {'m1': 'Ana', 'm2': 'Berto', 'm3': 'Prueba'}
SEED = {
  'musicos': [{'id': k, 'nombre': v, 'instrumento': 'Trompeta', 'activo': 'Activo'} for k, v in NOM.items()] + [{'id': k, 'nombre': k, 'instrumento': i, 'activo': 'Activo'} for k, i in [('m4', 'Trombón'), ('m5', 'Percusión')]],
  'config': [{'id': 'visto-prueba', 't': 5, 'a': {}, 'nombre': 'Prueba'}],
  'actos': [
    {'id': 'a1', 'titulo': 'Hecho', 'fecha': F(-5), 'pueblo': 'Agost', 'estado': 'Confirmado', 'importe': 500, 'musicos': ['m1', 'm2'], 'pagos': {'m1': 50, 'm2': 40}, 'estPago': {'m1': 'Sobre hecho', 'm2': 'No pagado'}},
    {'id': 'a2', 'titulo': 'Cobrado', 'fecha': F(-9), 'pueblo': 'Elda', 'estado': 'Cobrado', 'importe': 300, 'musicos': ['m1'], 'pagos': {'m1': 30}, 'estPago': {'m1': 'Pagado'}},
    {'id': 'a3', 'titulo': 'Boda sin nada', 'fecha': F(3), 'pueblo': 'Petrer', 'estado': 'Confirmado', 'importe': 400},
    {'id': 'a4', 'titulo': 'Completo', 'fecha': F(4), 'pueblo': 'Aspe', 'estado': 'Confirmado', 'musicos': ['m1', 'm2', 'm3', 'm4', 'm5', 'x6'], 'inst': {'m1': 'Clarinete', 'm2': 'Saxofón alto', 'm3': 'Saxofón tenor', 'x6': 'Trompeta'}, 'uniforme': 'Libre', 'coches': [{'cmid': 'm1', 'pax': ['m2', 'm3', 'm4', 'm5', 'x6']}]},
    {'id': 'a5', 'titulo': 'Lejano', 'fecha': F(40), 'pueblo': 'Aspe', 'estado': 'Confirmado'},
  ],
  'presupuestos': [
    {'id': 'p1', 'titulo': 'Fiestas de Orito', 'pueblo': 'Orito', 'estado': 'Enviado', 'hist': [{'est': 'Enviado', 'fecha': 1000, 'por': 'Ana'}]},
    {'id': 'p2', 'titulo': 'Reciente', 'pueblo': 'Elda', 'estado': 'Enviado', 'hist': [{'est': 'Enviado', 'fecha': 4102444800000, 'por': 'Ana'}]},
  ],
  'reuniones': [
    {'id': 'r1', 'fecha': '2026-12-20', 'estado': 'Cerrada', 'acciones': [
      {'id': 'x1', 'texto': 'Restaurar el bombo', 'resp': 'Prueba', 'fecha': F(-1), 'estado': 'Pendiente', 't': 99, 'por': 'Ana'},
      {'id': 'x2', 'texto': 'Hacer el reel', 'resp': 'Ana', 'estado': 'Pendiente', 't': 99, 'por': 'Prueba'}]},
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
    p.goto(URL + '#calendario'); p.wait_for_selector('#inicio .inigrid')
    return b, p, errores

with sync_playwright() as pw:
    b, p, errores = abrir(pw, ['inventario'])  # las tareas las maneja todo el equipo, también quien solo lleva Inventario
    rs = lambda: p.evaluate("window.__DB.reuniones.map(r=>({id:r.id,...r.data}))")
    ver(p.inner_text('nav a[href="#calendario"]') == 'Inicio', 'la primera pestaña se llama «Inicio»')
    ver(p.locator('#cal .day').count() >= 28, 'y debajo sigue el calendario del mes')
    t = p.inner_text('#inicio')
    print('Tareas')
    mis = p.inner_text('#inicio .card:nth-child(1)')
    ver('Restaurar el bombo' in mis and '¡se pasó!' in mis and 'Hacer el reel' not in mis, '«Mis tareas»: solo las mías, avisando si se pasó la fecha')
    ver('Tareas del grupo' in t and 'Hacer el reel' in t and 'Ana' in t, '«Tareas del grupo»: las de los demás, por persona')
    p.click('#inicio [data-tsnew]'); p.wait_for_selector('#dlgTarea[open]')
    ver(p.get_attribute('#dlgTarea [data-tsresp="Prueba"]', 'aria-pressed') == 'true', 'una tarea nueva viene a mi nombre')
    p.fill('#tsTxt', 'Llamar a la comparsa'); p.click('#dlgTarea [data-tsresp="Prueba"]'); p.click('#dlgTarea [data-tsresp="Pascual Sellés"]'); p.click('#dlgTarea [data-tsresp="Roberto Sirvent"]'); p.fill('#tsFecha', F(5)); p.click('#dlgTarea [data-tssave]'); p.wait_for_timeout(300)
    s = [r for r in rs() if r['id'] == 'tareas'][0]
    x = s['acciones'][0]
    ver(s.get('suelta') and x['texto'] == 'Llamar a la comparsa' and x['resps'] == ['Pascual Sellés', 'Roberto Sirvent'] and x['por'] == 'Prueba' and x['t'] > 0, 'la tarea suelta se guarda con quién la puso (para avisar a Berto)')
    ver('Llamar a la comparsa' in p.inner_text('#inicio') , 'sale en las tareas del grupo')
    p.click(f'#inicio [data-tsedit="{x["id"]}"]'); p.wait_for_selector('#dlgTarea[open]'); p.select_option('#tsEst', 'Hecho'); p.click('#dlgTarea [data-tssave]'); p.wait_for_timeout(300)
    ver('Llamar a la comparsa' not in p.inner_text('#inicio'), 'al marcarla hecha desaparece')
    p.click('#inicio [data-rtest="r1|x1"]'); p.wait_for_timeout(300)
    ver([y['estado'] for y in [r for r in rs() if r['id'] == 'r1'][0]['acciones'] if y['id'] == 'x1'] == ['En marcha'], 'el estado de una tarea de reunión se cambia desde Inicio')
    p.goto(URL + '#reuniones'); p.wait_for_selector('#rList .rcard')
    ver(p.locator('#rList .rcard').count() == 1, 'las tareas sueltas no salen como un acta en Reuniones')
    p.goto(URL + '#calendario'); p.wait_for_selector('#inicio .inigrid'); t = p.inner_text('#inicio')
    print('Dinero, presupuestos y actos')
    ver('Sobres por entregar' in t and '2 sobres · 1 ya preparado' in t and '90' in t, 'sobres por entregar: 2 (uno preparado), 90 €')
    ver('Por cobrar' in t and '1 acto ya hecho sin cobrar' in t and '500' in t, 'por cobrar: 1 acto, 500 €')
    ver('Fiestas de Orito' in t and 'Reciente' not in t, 'presupuestos esperando: solo los de hace más de una semana')
    ver('Boda sin nada' in t and 'Falta: músicos, uniforme, coches' in t and 'Completo' not in t and 'Lejano' not in t, 'actos de los próximos días a los que les falta algo')
    p.click('#inicio [data-irseg="sob"]'); p.wait_for_timeout(300)
    ver(p.evaluate("location.hash") == '#tesoreria' and p.get_attribute('[data-tseg="sob"]', 'aria-pressed') == 'true', 'tocar los sobres lleva a Tesorería › Sobres')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
