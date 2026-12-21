"""Prueba de borrar presupuestos (también aceptados), contratos y facturas sin cobrar (pedido por Alejandro el 21/12/2026).
Uso:  python3 tools/prueba_borrar_presupuestos.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
PD = lambda i, t, n, path: {'id': i, 'tipo': t, 'num': n, 'path': path, 'datos': {'filas': [{'fecha': '2099-05-01'}], 'total': 300}}
SEED = {
  'actos': [
    {'id': 'a1', 'titulo': 'Prueba aceptada', 'fecha': '2099-05-01', 'pueblo': 'Agost', 'estado': 'Confirmado',
     'docs': [PD('d1', 'presupuesto', '1/2099', 'pp1.pdf'), PD('c1', 'contrato', '1/2099', 'ct1.pdf'), {'id': 'f1', 'tipo': 'firmado', 'path': 'fir1.pdf'}]},
    {'id': 'a2', 'titulo': 'Otra prueba', 'fecha': '2099-06-01', 'pueblo': 'Elda', 'estado': 'Confirmado',
     'docs': [PD('d2', 'presupuesto', '2/2099', 'pp2.pdf')]},
    {'id': 'a3', 'titulo': 'Acto con contrato suelto', 'fecha': '2099-07-01', 'pueblo': 'Petrer', 'estado': 'Confirmado',
     'docs': [PD('c3', 'contrato', '3/2099', 'ct3.pdf'), {'id': 'f3', 'tipo': 'firmado', 'path': 'fir3.pdf'}, {'id': 'x3', 'tipo': 'otro', 'path': 'otro3.pdf'}, {'id': 'fp', 'tipo': 'factura', 'num': '23/2026', 'path': 'fac23.pdf'}]},
  ],
  'facturas': [
    {'id': 'fp', 'num': '23/2026', 'n': 23, 'anio': 2026, 'fecha': '2026-12-20', 'estado': 'Pendiente', 'total': 100, 'path': 'fac23.pdf', 'actos': ['a3'], 'lineas': [{'desc': 'Prueba', 'aid': 'a3'}], 'cli': {'nombre': 'PRUEBA'}},
    {'id': 'fc', 'num': '22/2026', 'n': 22, 'anio': 2026, 'fecha': '2026-12-01', 'estado': 'Cobrada', 'total': 200, 'lineas': [{'desc': 'Buena'}], 'cli': {'nombre': 'AYTO'}},
  ],
  'presupuestos': [
    {'id': 'p1', 'titulo': 'Prueba aceptada', 'pueblo': 'Agost', 'estado': 'Aceptado', 'actos': ['a1'], 'docs': [PD('d1', 'presupuesto', '1/2099', 'pp1.pdf')]},
    {'id': 'p2', 'titulo': 'Otra prueba', 'pueblo': 'Elda', 'estado': 'Aceptado', 'actos': ['a2'], 'docs': [PD('d2', 'presupuesto', '2/2099', 'pp2.pdf')]},
    {'id': 'p3', 'titulo': 'Enviado', 'pueblo': 'Novelda', 'estado': 'Enviado', 'docs': [PD('d3', 'presupuesto', '4/2099', 'pp3.pdf')]},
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
    p.goto(URL + '#presupuestos'); p.wait_for_selector('#pList .pcard'); p.select_option('#pE', '')
    ids = lambda col: p.evaluate(f"(window.__DB['{col}']||[]).map(r=>r.id)")
    acto = lambda i: p.evaluate(f"(window.__DB.actos.find(r=>r.id==='{i}')||{{}}).data")
    ver(p.locator('#pList [data-pdel="p1"]').count() == 1 and p.locator('#pList [data-pdel="p3"]').count() == 1, 'los aceptados y enviados también tienen «Borrar»')
    print('Aceptado, quedándose el acto')
    p.once('dialog', lambda d: d.dismiss())
    p.click('#pList [data-pdel="p1"]'); p.click('#pList [data-pdel="p1"]'); p.wait_for_timeout(400)
    a = acto('a1')
    ver('p1' not in ids('presupuestos'), 'el presupuesto desaparece')
    ver('a1' in ids('actos') and not a.get('docs'), 'el acto se queda, sin presupuesto, contrato ni firmado')
    print('Aceptado, borrando también el acto')
    msg = []
    p.once('dialog', lambda d: (msg.append(d.message), d.accept()))
    p.click('#pList [data-pdel="p2"]'); p.click('#pList [data-pdel="p2"]'); p.wait_for_timeout(400)
    ver('«Otra prueba»' in (msg or [''])[0], 'pregunta por el acto, con su nombre')
    ver('p2' not in ids('presupuestos') and 'a2' not in ids('actos'), 'se borran el presupuesto y el acto')
    p.click('#pList [data-pdel="p3"]'); p.click('#pList [data-pdel="p3"]'); p.wait_for_timeout(300)
    ver('p3' not in ids('presupuestos'), 'un enviado se borra sin preguntar por actos')
    print('Contrato desde «Comparar precios»')
    p.evaluate("location.hash='#documentos'"); p.wait_for_selector('#dList .drow')
    p.click('#dList [data-dalldel="a3|c3"]'); p.click('#dList [data-dalldel="a3|c3"]'); p.wait_for_timeout(300)
    ver([d['id'] for d in acto('a3').get('docs', [])] == ['x3', 'fp'], 'se borra el contrato con su copia firmada; lo demás se queda')
    print('Facturas')
    p.evaluate("location.hash='#tesoreria'"); p.click('[data-tseg="fac"]'); p.wait_for_selector('#fList table')
    ver(p.locator('#fList [data-fdel="fp"]').count() == 1 and p.locator('#fList [data-fdel="fc"]').count() == 0, 'la factura sin cobrar se puede borrar; la cobrada no')
    p.click('#fList [data-fdel="fp"]'); p.click('#fList [data-fdel="fp"]'); p.wait_for_timeout(300)
    ver('fp' not in ids('facturas') and 'fc' in ids('facturas'), 'se borra solo la de prueba')
    ver([d['id'] for d in acto('a3').get('docs', [])] == ['x3'], 'y desaparece también de los documentos de su acto')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
