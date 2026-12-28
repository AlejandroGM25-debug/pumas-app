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
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
