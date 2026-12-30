"""Prueba del mensaje para preguntar a un músico si puede venir (pedido por Vicente el 23/12/2026).
Uso:  python3 tools/prueba_mensaje_preguntar.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
NOM = {'m1': 'Ana', 'm2': 'Berto', 'm3': 'Carla', 'm4': 'Dani', 'm5': 'Eva'}
SEED = {
  'musicos': [{'id': k, 'nombre': v, 'instrumento': 'Trompeta', 'activo': 'Activo', 'telefono': '643 05 79 00' if k == 'm1' else ''} for k, v in NOM.items()],
  'actos': [{'id': 'a1', 'titulo': 'Mañana Navideña 🎄🎅🏽', 'fecha': '2027-12-24', 'hora': '11:30', 'horaNota': 'sobre las 11:30/12h', 'pueblo': 'Monforte del Cid', 'lugar': 'B. San Ramón', 'estado': 'Confirmado', 'importe': 1000,
             'musicos': ['m1', 'm2', 'm3'], 'pagos': {'m1': 45, 'm2': 45, 'm3': 50},
             'conv': {'m1': {'est': 'Pendiente', 'hist': []}, 'm2': {'est': 'Pendiente', 'hist': []}, 'm3': {'est': 'Confirmado', 'hist': []}}}],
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

    print('Mensaje para preguntar')
    p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]')
    p.click('#pregBox summary'); p.wait_for_timeout(200)
    ver(p.input_value('#pgEur') == '45', 'la paga sale sola con lo que cobran la mayoría (45 €)')
    p.fill('#pgDet', 'Parado con Batería 🥁'); p.fill('#pgDur', '1:30h')
    t = p.input_value('#pgTxt')
    esperado = 'Buenas!🙋🏻‍♂️\n\nActo con 🐆:\n\n*24/12 Viernes Mediodía*\nMañana Navideña 🎄🎅🏽\nParado con Batería 🥁\n\n📍Monforte del Cid\n1:30h (11:30h Aprox)\n\n45€.\n\nPuedes?🫡'
    ver('B. San Ramón' not in t and 'sobre las' not in t, 'sin la dirección ni más datos')
    ver(t == esperado, 'el mensaje sale como el de Vicente' + ('' if t == esperado else ':\n' + t))
    p.click('#pgCopy'); ver(p.evaluate('navigator.clipboard.readText()') == t, '«Copiar mensaje» lo copia')
    ver(p.locator('#pgMus [data-pgwa]').count() == 1 and 'Berto · sin teléfono' in p.inner_text('#pgMus') and 'Carla' not in p.inner_text('#pgMus'), 'salen los «Pendiente»: con teléfono se puede pulsar, sin teléfono se avisa; los confirmados no salen')
    abiertos = []
    p.evaluate("window.open=(u)=>{window.__ABIERTO=u}")
    p.click('#pgMus [data-pgwa]')
    u = p.evaluate('window.__ABIERTO')
    ver(u.startswith('https://wa.me/34643057900?text=Buenas'), 'abre el WhatsApp de Ana con el mensaje')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
