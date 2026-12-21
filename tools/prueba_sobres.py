"""Prueba de Tesorería › Sobres: cuánto va en cada sobre y en qué billetes (pedido por Alejandro el 22/12/2026).
Uso:  python3 tools/prueba_sobres.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
NOM = {'m1': 'Ana', 'm2': 'Berto', 'm3': 'Carla'}
SEED = {
  'musicos': [{'id': k, 'nombre': v, 'instrumento': 'Trompeta', 'activo': 'Activo'} for k, v in NOM.items()],
  'actos': [
    {'id': 'a1', 'titulo': 'Fiesta', 'fecha': '2026-12-01', 'pueblo': 'Agost', 'estado': 'Cobrado', 'importe': 600, 'musicos': ['m1', 'm2', 'm3'],
     'pagos': {'m1': 65, 'm2': 65, 'm3': 50}, 'estPago': {'m1': 'No pagado', 'm2': 'Sobre hecho', 'm3': 'Pagado'},
     'coches': [{'cmid': 'm1', 'importe': 7.5, 'pax': []}]},
    {'id': 'a2', 'titulo': 'Boda', 'fecha': '2026-12-10', 'pueblo': 'Elda', 'estado': 'Cobrado', 'importe': 400, 'musicos': ['m1', 'm3'],
     'pagos': {'m1': 40, 'm3': 40}, 'estPago': {'m1': 'No pagado', 'm3': 'No pagado'}},
    {'id': 'a3', 'titulo': 'Futuro', 'fecha': '2099-01-01', 'pueblo': 'Petrer', 'estado': 'Confirmado', 'importe': 300, 'musicos': ['m2'], 'pagos': {'m2': 30}},
  ],
  'movs': [{'id': 'mt1', 'tipo': 'Multa', 'fecha': '2026-12-10', 'importe': 5, 'musico': 'm3', 'acto': 'a2', 'concepto': 'Tarjeta'}],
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
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["tesoreria"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#tesoreria'); p.wait_for_selector('#tSeg'); p.click('[data-tseg="sob"]'); p.wait_for_selector('#sbActos .sbck')
    ver(p.locator('#sbActos .sbck').count() == 3, 'salen los actos con músicos sin pagar (también el futuro)')
    ver(p.is_checked('[data-sbck="a1"]') and p.is_checked('[data-sbck="a2"]') and not p.is_checked('[data-sbck="a3"]'), 'vienen marcados los pasados; el futuro no')
    t = p.inner_text('#sbRes')
    ver('212,5' in p.inner_text('#sbRes .kpi'), 'total: Ana 72,50 + 40 + Berto 65 + Carla 35 (40 − 5 de multa) = 212,50')
    filas = p.eval_on_selector_all('#sbRes tbody tr', 'rs=>rs.map(r=>r.innerText.replace(/\\s+/g," "))')
    print('     ', filas)
    ver(any(f.startswith('Ana') and '112,5 €' in f and '1 dic · Fiesta: 72,5 €' in f and '2 × 50 €' in f and '1 × 10 €' in f and '1 × moneda de 2 €' in f and '1 × 50 cts' in f for f in filas), 'Ana: 65 + 7,50 de gasolina + 40 = 112,50 → 2×50, 1×10, 1×2 €, 1×50 cts')
    ver(any(f.startswith('Carla') and '35' in f and '1 × 20 €' in f and '1 × 10 €' in f and '1 × 5 €' in f for f in filas), 'Carla: solo la boda (ya cobró la fiesta) menos la multa = 35')
    ver(not any(f.startswith('Berto') and '30' in f for f in filas), 'lo del acto futuro no cuenta si no se marca')
    ver('(3)' in p.inner_text('[data-sbhecho]'), 'el botón cuenta los sobres sin hacer: Ana ×2 y Carla en la boda = 3')
    p.click('[data-sbhecho]'); p.click('[data-sbhecho]'); p.wait_for_timeout(400)
    est = p.evaluate("Object.fromEntries(window.__DB.actos.map(r=>[r.id,r.data.estPago||{}]))")
    ver(est['a1'] == {'m1': 'Sobre hecho', 'm2': 'Sobre hecho', 'm3': 'Pagado'} and est['a2'] == {'m1': 'Sobre hecho', 'm3': 'Sobre hecho'} and est['a3'] == {}, '«Sobre hecho» solo en los actos marcados; el pagado sigue pagado')
    ver(p.locator('[data-sbhecho]').count() == 0 and '112,5' in p.inner_text('#sbRes'), 'los sobres siguen saliendo (todavía no están entregados) y el botón desaparece')
    p.click('[data-sbnone]'); p.check('[data-sbck="a2"]')
    filas = p.eval_on_selector_all('#sbRes tbody tr', 'rs=>rs.map(r=>r.innerText.replace(/\\s+/g," "))')
    ver(len(filas) == 2 and '75' in p.inner_text('#sbRes .kpi'), 'con un solo acto: un sobre por músico de ese acto (40 + 35 = 75)')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
