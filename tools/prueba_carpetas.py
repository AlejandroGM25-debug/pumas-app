"""Prueba de las carpetas por municipio en Cuadrantes (pedido por Alejandro el 28/12/2026).
Uso:  python3 tools/prueba_carpetas.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
NOM = {'m1': 'Ana'}
def A(i, f, t, p): return {'id': i, 'titulo': t, 'fecha': f, 'pueblo': p, 'estado': 'Confirmado', 'importe': 500, 'musicos': ['m1'], 'pagos': {'m1': 40}}
SEED = {
  'musicos': [{'id': 'm1', 'nombre': 'Ana', 'instrumento': 'Trompeta', 'activo': 'Activo'}],
  'actos': [A('a1', '2027-01-10', 'Desfile', 'Elda'), A('a2', '2027-06-10', 'Ofrenda', 'Elda'), A('a3', '2027-02-01', 'Pasacalles', 'Agost'),
            A('a4', '2027-03-01', 'Procesión', 'Novelda'), A('a5', '2027-08-01', 'Tardeo', 'elda ')],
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
acto = lambda p: p.evaluate("window.__DB.actos.find(r=>r.id==='a1').data")

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL[:-1])
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["cuadrantes"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#cuadrantes'); p.wait_for_selector('#cuList .cqc')

    print('Por fecha (como siempre)')
    ver(p.locator('#cuList .fold').count() == 0, 'por fecha, los actos de Elda separados por meses no van juntos')
    print('Por municipio')
    p.select_option('#cuV', 'pueblo'); p.wait_for_timeout(200)
    nombres = p.locator('#cuList .fold .fbtn .t').all_inner_texts()
    ver(nombres == ['Agost', 'Elda', 'Novelda'], 'una carpeta por municipio, en orden alfabético: ' + str(nombres))
    ver('3 actos' in p.inner_text('[data-fid="P|elda"]'), 'Elda junta sus 3 actos (también el escrito «elda »)')
    ver('Municipios:' in p.inner_text('#cuFolds'), 'arriba salen los municipios para saltar a cada uno')
    ver('en 3 municipios' in p.inner_text('#cuInfo'), 'dice cuántos municipios hay')
    p.click('[data-fold="P|elda"]'); p.wait_for_timeout(200)
    ver(p.locator('[data-fid="P|elda"] .cqc').count() == 3, 'al tocar la carpeta se ven los 3 actos de Elda')
    ver(p.evaluate("localStorage.getItem('cuVista')") == 'pueblo', 'la app recuerda que quieres verlo por municipio')
    print('Nuestras carpetas (a mano)')
    p.select_option('#cuV', 'manual'); p.wait_for_timeout(200)
    ver('Todavía no hay carpetas' in p.inner_text('#cuInfo') and p.is_visible('#carpNew'), 'sin carpetas todavía, con el botón «+ Carpeta»')
    ver('Sin carpeta · 5' in p.inner_text('#cuList'), 'los actos sin carpeta salen debajo')
    p.click('#carpNew'); p.wait_for_selector('#dlgCarp[open]')
    p.click('[data-cpsave]'); p.wait_for_timeout(200)
    ver('Ponle un nombre' in p.inner_text('#note') and p.is_visible('#dlgCarp'), 'pide el nombre')
    p.fill('#cpNom', 'Fiestas Elda y Agost')
    p.check('[data-cpa="a1"]'); p.check('[data-cpa="a3"]')
    ver('2 elegidos' in p.inner_text('#cpN'), 'cuenta los actos elegidos')
    p.click('[data-cpsave]'); p.wait_for_selector('#dlgCarp', state='hidden'); p.wait_for_timeout(300)
    c = p.evaluate("window.__DB.config.find(r=>r.id==='carpetas').data.lista")
    ver(len(c) == 1 and c[0]['nombre'] == 'Fiestas Elda y Agost' and sorted(c[0]['actos']) == ['a1', 'a3'], 'se guarda la carpeta con sus 2 actos')
    t = p.inner_text('#cuList')
    ver('Fiestas Elda y Agost' in t and 'Sin carpeta · 3' in t, 'sale la carpeta y quedan 3 actos sin carpeta')
    ver(p.locator('[data-fid^="C|"] .cqc').count() == 2, 'la carpeta se abre sola con sus 2 actos')
    print('Editar y mover')
    p.click('#carpNew'); p.wait_for_selector('#dlgCarp[open]'); p.fill('#cpNom', 'Novelda')
    p.check('[data-cpa="a4"]')
    ver('en «Fiestas Elda y Agost»' in p.inner_text('#cpL'), 'avisa de los actos que ya están en otra carpeta')
    p.check('[data-cpa="a3"]'); p.click('[data-cpsave]'); p.wait_for_selector('#dlgCarp', state='hidden'); p.wait_for_timeout(300)
    c = {x['nombre']: sorted(x['actos']) for x in p.evaluate("window.__DB.config.find(r=>r.id==='carpetas').data.lista")}
    ver(c == {'Fiestas Elda y Agost': ['a1'], 'Novelda': ['a3', 'a4']}, 'un acto solo puede estar en una carpeta: al elegirlo en otra, se mueve: ' + str(c))
    cid = p.evaluate("window.__DB.config.find(r=>r.id==='carpetas').data.lista.find(x=>x.nombre==='Novelda').id")
    p.click(f'[data-cpedit="{cid}"]'); p.wait_for_selector('#dlgCarp[open]')
    p.click('[data-cpdel]'); p.click('[data-cpdel]'); p.wait_for_selector('#dlgCarp', state='hidden'); p.wait_for_timeout(300)
    ver([x['nombre'] for x in p.evaluate("window.__DB.config.find(r=>r.id==='carpetas').data.lista")] == ['Fiestas Elda y Agost'] and p.evaluate("window.__DB.actos.length") == 5, 'borrar una carpeta no borra sus actos')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
