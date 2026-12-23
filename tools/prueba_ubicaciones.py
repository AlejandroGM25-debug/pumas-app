"""Prueba de «Más ubicaciones» del acto: quedada, aparcamiento y comienzo (pedido por Alejandro el 21/12/2026).
Uso:  python3 tools/prueba_ubicaciones.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
NOM = {'m1': 'Ana', 'm2': 'Berto', 'm3': 'Carla', 'm4': 'Dani', 'm5': 'Eva'}
SEED = {
  'musicos': [{'id': k, 'nombre': v, 'instrumento': 'Trompeta', 'activo': 'Activo'} for k, v in NOM.items()],
  'actos': [{'id': 'a1', 'titulo': 'Fiesta', 'fecha': '2027-05-01', 'pueblo': 'Agost', 'estado': 'Confirmado', 'importe': 1000,
             'musicos': list(NOM), 'pagos': {k: 50 for k in NOM}, 'conv': {k: {'est': 'Confirmado', 'hist': []} for k in NOM}}],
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

    G = 'https://maps.app.goo.gl/'
    print('Más ubicaciones en la ficha del acto')
    p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]'); p.click('#fb [data-tab="datos"]')
    ver(p.locator('#fb details.ubic').count() == 1 and p.locator('#fb details.ubic[open]').count() == 0, 'sale «Más ubicaciones», cerrado si no hay nada')
    p.click('#fb details.ubic summary')
    ver(p.locator('#fb input[name=ub_quedada]').is_visible() and p.locator('#fb input[name=ub_aparcamiento]').is_visible() and p.locator('#fb input[name=ub_comienzo]').is_visible(), 'al abrirlo: quedada, aparcamiento y comienzo')
    p.click('#fb [data-ubdef]')
    ver(p.input_value('#fb input[name=ub_quedada]') == 'Casa de la Música' and 'Ubicación marcada' in p.inner_text('#mapSel_quedada') and p.input_value('#fb input[name=mapa_quedada]') == 'https://maps.app.goo.gl/fnvY4zAWFMoQxQjp9', '«⭐ Casa de la Música» pone el sitio de siempre con su mapa')
    p.fill('#fb input[name=ub_quedada]', 'Bar La Plaza')
    p.fill('#mapQ_quedada', G + 'quedada'); p.press('#mapQ_quedada', 'Enter')
    ver('Ubicación marcada' in p.inner_text('#mapSel_quedada') and 'Ubicación marcada' not in p.inner_text('#mapSel'), 'el enlace de la quedada va solo a la quedada')
    p.fill('#mapQ_aparcamiento', G + 'parking'); p.click('#mapBtn_aparcamiento')
    p.fill('#mapQ', G + 'acto'); p.click('#mapBtn')
    p.click('#fb [data-mapdel="aparcamiento"]')
    ver('Sin ubicación' in p.inner_text('#mapSel_aparcamiento') and 'Ubicación marcada' in p.inner_text('#mapSel'), '«Quitar» del aparcamiento no toca el mapa del acto')
    p.fill('#mapQ_aparcamiento', G + 'parking2'); p.press('#mapQ_aparcamiento', 'Enter')
    p.fill('#fb textarea[name=repertorio]', 'Paquito el chocolatero, Amparito Roca');
    p.fill('#fb input[name=hora]', '11:30'); p.fill('#fb input[name=horaNota]', 'después de la misa'); p.fill('#fb input[name=llegada]', '10:45')
    p.click('#wa'); txt = p.evaluate('navigator.clipboard.readText()')
    ver('🎼 Repertorio: Paquito el chocolatero, Amparito Roca' in txt, 'el repertorio sale en el WhatsApp')
    ver('🕒 Hora de quedada: *10:45* (empieza a las 11:30, después de la misa)' in txt, 'las especificaciones de la hora salen junto a la hora en el WhatsApp')
    ver(f'Punto de quedada: Bar La Plaza 📍 {G}quedada' in txt and f'Aparcamiento: ver mapa 📍 {G}parking2' in txt and 'Comienzo del acto' not in txt, 'el mensaje de WhatsApp lleva quedada y aparcamiento, y no el comienzo vacío')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(200)
    a = acto(p)
    ver(a.get('repertorio') == 'Paquito el chocolatero, Amparito Roca', 'se guarda el repertorio del acto')
    ver(a.get('horaNota') == 'después de la misa' and a.get('hora') == '11:30', 'se guardan la hora y sus especificaciones')
    ver(a.get('ubic') == {'quedada': {'lugar': 'Bar La Plaza', 'mapa': G + 'quedada'}, 'aparcamiento': {'lugar': '', 'mapa': G + 'parking2'}} and a.get('mapa') == G + 'acto', 'se guarda cada ubicación en su sitio')
    p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]'); p.click('#fb [data-tab="datos"]')
    ver(p.locator('#fb details.ubic[open]').count() == 1 and p.input_value('#fb input[name=ub_quedada]') == 'Bar La Plaza', 'al volver a abrir, sale abierto y relleno')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()

    print('Quien no lleva Cuadrantes')
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    seed = json.loads(json.dumps(SEED)); seed['actos'][0]['ubic'] = {'quedada': {'lugar': 'Bar La Plaza', 'mapa': G + 'q'}}
    ctx.add_init_script(f'window.__SEED={json.dumps(seed)};window.__ZONAS=["inventario"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#cuadrantes'); p.wait_for_selector('#cuList .cqc')
    p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]'); p.click('#fb [data-tab="datos"]')
    ver(p.locator('#fb input[name=ub_quedada]').count() == 1 and p.locator('#fb input[name=ub_aparcamiento]').count() == 0 and p.locator('#mapQ_quedada').count() == 0, 've la quedada, sin huecos vacíos ni buscador')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
    print('Encargado del repertorio (Inventario + Repertorio)')
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["inventario","repertorio"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#cuadrantes'); p.wait_for_selector('#cuList .cqc')
    p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]'); p.click('#fb [data-tab="datos"]')
    ver(p.is_editable('#fb textarea[name=repertorio]') and not p.is_editable('#fb input[name=titulo]') and p.locator('#save').count() == 0, 'solo puede escribir en «Repertorio»')
    antes = acto(p)
    p.fill('#fb textarea[name=repertorio]', 'Amparito Roca'); p.click('#saveRep'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(200)
    a = acto(p)
    ver(a['repertorio'] == 'Amparito Roca' and {k: v for k, v in a.items() if k not in ('repertorio', 'upd', 'updT', 'updPor')} == {k: v for k, v in antes.items() if k not in ('repertorio', 'upd', 'updT', 'updPor')}, '«Guardar repertorio» cambia solo el repertorio')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
