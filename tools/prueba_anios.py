"""Prueba del filtro por año en Cuadrantes y Presupuestos, y de los rótulos de año.
Uso:  python3 tools/prueba_anios.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
SEED = {
  'actos': [
    {'id': 'a26', 'titulo': 'Navidad 26', 'fecha': '2099-12-28', 'pueblo': 'Agost', 'estado': 'Confirmado'},
    {'id': 'a27', 'titulo': 'Reyes 27', 'fecha': '2100-01-05', 'pueblo': 'Novelda', 'estado': 'Confirmado'},
    {'id': 'a27b', 'titulo': 'Fiestas 27', 'fecha': '2100-08-15', 'pueblo': 'Elda', 'estado': 'Confirmado'},
  ],
  'presupuestos': [
    {'id': 'p1', 'titulo': 'Ppto del 2100', 'pueblo': 'Agost', 'estado': 'Borrador', 'docs': [{'id': 'd1', 'tipo': 'presupuesto', 'num': '1/2100', 'datos': {'filas': [{'fecha': '2100-03-01'}], 'total': 100}}]},
    {'id': 'p2', 'titulo': 'Ppto del 2099', 'pueblo': 'Elda', 'estado': 'Borrador', 'docs': [{'id': 'd2', 'tipo': 'presupuesto', 'num': '9/2099', 'datos': {'filas': [{'fecha': '2099-11-01'}], 'total': 100}}]},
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

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["cuadrantes"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#cuadrantes'); p.wait_for_selector('#cuList .cqc')
    ops = p.eval_on_selector_all('#cuY option', 'os=>os.map(o=>o.value)')
    ver(ops[0] == '' and '2100' in ops and '2099' in ops, 'Cuadrantes tiene el desplegable de años, con «Todos los años»')
    ver(p.input_value('#cuY') == '', 'por defecto se ven todos los años')
    ver(p.eval_on_selector_all('#cuList .yrh', 'hs=>hs.map(h=>h.textContent)') == ['2099', '2100'], 'con todos los años, un rótulo separa cada año')
    p.select_option('#cuY', '2100')
    t = p.inner_text('#cuList')
    ver('Reyes 27' in t and 'Fiestas 27' in t and 'Navidad 26' not in t, 'al elegir un año, solo salen sus actos')
    ver(p.locator('#cuList .yrh').count() == 0, 'con un año elegido no hace falta rótulo')
    p.select_option('#cuF', 'all'); ver(p.input_value('#cuY') == '2100', 'el año elegido se mantiene al cambiar el otro filtro')
    p.evaluate("location.hash='#presupuestos'"); p.wait_for_selector('#pList .pcard')
    p.select_option('#pE', ''); p.select_option('#pY', '2100')
    t = p.inner_text('#pList')
    ver('Ppto del 2100' in t and 'Ppto del 2099' not in t, 'Presupuestos también se filtran por año (el de la actuación)')
    p.select_option('#pY', ''); ver('Ppto del 2099' in p.inner_text('#pList'), '«Todos los años» vuelve a enseñarlos todos')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
