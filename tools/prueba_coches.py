"""Prueba de los coches: paradas por el camino y músicos que ya están en el pueblo (revisión 18/12/2026, puntos 3 y 3.2).
Uso:  python3 tools/prueba_coches.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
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

    def abrir():
        p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]'); p.click('#fb [data-tab="coches"]')
    def toca(*ms):
        for m in ms: p.click(f'#fb [data-ccm="{m}"]')

    print('Paradas y «ya está allí»')
    abrir()
    p.click('#addCar'); p.select_option('#fb select[data-cc="0"][data-f=cmid]', 'm1')
    p.fill('#fb input[data-cc="0"][data-f=salida]', 'Monforte'); p.fill('#fb input[data-cc="0"][data-f=hora]', '09:00'); p.fill('#fb input[data-cc="0"][data-f=horaNota]', 'puntuales')
    toca('m2', 'm3'); p.click('#ccSin [data-ccin="0"]')
    p.click('#fb [data-ccpadd="0"]')
    ver(p.locator('#fb [data-ccp="0|0"][data-f=lugar]').count() == 1, '«+ Añadir parada» pone una parada en el coche')
    p.fill('#fb [data-ccp="0|0"][data-f=lugar]', 'Novelda'); p.fill('#fb [data-ccp="0|0"][data-f=hora]', '09:15')
    p.click('#fb [data-ccpadd="0"]'); p.click('#fb [data-ccpadd="0"]')  # dos más: una se borra y otra se queda vacía
    p.click('#fb [data-ccpdel="0|1"]')
    ver(p.locator('#fb .ccpar').count() == 2, 'una parada se puede quitar')
    ver(p.locator('#fb select[data-ccsube]').count() == 2, 'con paradas, cada pasajero elige dónde sube')
    p.select_option('#fb select[data-ccsube="0|m3"]', '1')
    toca('m4')
    ver('Ya está en Agost' in p.inner_text('#ccSin'), 'el botón dice el pueblo del acto: «Ya está en Agost»')
    p.click('#ccSin [data-ccalli]')
    ver('Dani' in p.inner_text('#ccSin') and 'Ya en Agost · 1' in p.inner_text('#ccSin'), 'Dani pasa a «Ya en Agost»')
    s = p.inner_text('#ccSum'); ver('1 ya en Agost' in s and '1 sin coche' in s, 'el resumen cuenta 1 ya allí y 1 sin coche (Eva)')
    p.click('#wa'); txt = p.evaluate('navigator.clipboard.readText()')
    ver('🚗 *Ana* · sale de Monforte a las 09:00 (puntuales) · Berto → Novelda a las 09:15: Carla' in txt, 'WhatsApp: el coche con su parada → ' + txt.split('*Coches')[-1].split('\n')[1] if '*Coches' in txt else 'WhatsApp: sin coches')
    ver('📍 Ya en Agost: Dani' in txt and 'Sin coche todavía: Eva' in txt, 'WhatsApp: quién ya está allí y quién sigue sin coche')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    c = acto(p)['coches'][0]
    ver(c.get('horaNota') == 'puntuales', 'se guardan las especificaciones de la hora del coche')
    ver(c['paradas'] == [{'lugar': 'Novelda', 'hora': '09:15'}], 'se guarda la parada (la vacía no)')
    ver(c['sube'] == {'m3': 1} and c['pax'] == ['m2', 'm3'], 'se guarda quién sube en cada sitio')
    ver(acto(p)['yaAlli'] == ['m4'], 'se guarda quién ya está allí')
    ver('1 sin coche' in p.inner_text('#cuList .cqc'), 'la tarjeta del acto avisa solo de Eva sin coche')

    print('Cambiar de idea')
    abrir()
    ver(p.locator('#fb select[data-ccsube="0|m3"]').input_value() == '1', 'al volver a abrir, Carla sigue subiendo en Novelda')
    toca('m4'); p.click('#ccSin [data-ccin="0"]')
    ver('Ya en Agost · 0' in p.inner_text('#ccSin'), 'meter en un coche a quien estaba «ya allí» lo quita de ahí')
    p.click('#fb [data-ccpdel="0|0"]')
    ver(p.locator('#fb select[data-ccsube]').count() == 0, 'sin paradas, ya no se pregunta dónde sube')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    c = acto(p)['coches'][0]
    ver(c['paradas'] == [] and c['sube'] == {} and acto(p)['yaAlli'] == [] and c['pax'] == ['m2', 'm3', 'm4'], 'al quitar la parada, todos suben en la salida')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
