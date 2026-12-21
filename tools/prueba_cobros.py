"""Prueba de los cobros en Tesorería (confirmar, repartir, deshacer, Cobrados) y de que todas las pestañas abren sin errores.
Uso:  python3 tools/prueba_cobros.py      (necesita playwright y Chrome; no toca datos reales: usa tools/mock-supabase.js)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
SEED = {
  'config': [{'id': 'saldos', 'fecha': '2026-01-01', 'Efectivo': 100, 'Cajamar': 1000, 'Cooperativa': 0}],
  'musicos': [{'id': 'm1', 'nombre': 'Músico Uno', 'instrumento': 'Trompeta', 'activo': 'Activo'}],
  'actos': [
    {'id': 'a1', 'titulo': 'Fiesta Uno', 'fecha': '2026-12-01', 'pueblo': 'Agost', 'estado': 'Confirmado', 'importe': 500, 'cliente': 'Comisión Uno'},
    {'id': 'a2', 'titulo': 'Fiesta Dos', 'fecha': '2026-12-05', 'pueblo': 'Novelda', 'estado': 'Confirmado', 'importe': 300},
    {'id': 'a3', 'titulo': 'Fiesta Tres', 'fecha': '2026-11-01', 'pueblo': 'Monforte', 'estado': 'Cobrado', 'cobro': 'Cajamar', 'importe': 200},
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

def abrir(pw, zonas):
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS={json.dumps(zonas)};try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())  # nada sale a internet
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))  # (la última ruta manda)
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#tesoreria'); p.wait_for_selector('#porCobrar .pc')
    return b, p, errores

db = lambda p, id: p.evaluate(f"(window.__DB.actos.find(r=>r.id==='{id}')||{{}}).data")
saldo = lambda p: re.sub(r'\s', ' ', p.inner_text('#saldos'))
def pc(p, id):  # tarjeta de «Por cobrar» del acto
    return p.locator('#porCobrar .pc', has=p.locator(f'[data-open="actos:{id}"]'))

with sync_playwright() as pw:
    print('Tesorería con permiso de cobrar')
    b, p, errores = abrir(pw, ['tesoreria', 'cuadrantes', 'inventario', 'admin'])
    ver('1200' in saldo(p).replace('.', ''), 'saldo inicial de Cajamar 1200 (incluye el acto ya cobrado)')
    c = pc(p, 'a1')
    c.locator('[data-cbsel$="|Cajamar"]').click()
    ver(pc(p, 'a1').locator('[data-cbsel$="|Cajamar"]').get_attribute('aria-pressed') == 'true', 'al tocar Cajamar se queda resaltado')
    ver(p.evaluate('window.__ESCRITURAS_T.actos||0') == 0 and db(p, 'a1')['estado'] == 'Confirmado', 'tocar una cuenta NO cobra todavía')
    pc(p, 'a1').locator('[data-cbsel$="|Efectivo"]').click()
    ins = pc(p, 'a1').locator('[data-cbimp]')
    ver(ins.count() == 2, 'con dos cuentas salen dos importes')
    ver([ins.nth(i).input_value() for i in range(2)] == ['250', '250'], 'el importe se reparte a medias por defecto')
    pc(p, 'a1').locator('[data-cbimp$="|Efectivo"]').fill('100')
    ver(pc(p, 'a1').locator('[data-cbok]').is_disabled() and 'Faltan' in pc(p, 'a1').inner_text(), 'si no cuadra, avisa y no deja confirmar')
    pc(p, 'a1').locator('[data-cbimp$="|Cajamar"]').fill('400')
    ver(pc(p, 'a1').locator('[data-cbok]').is_enabled(), 'cuando cuadra, deja confirmar')
    pc(p, 'a1').locator('[data-cbok]').click(); p.wait_for_selector('#aviso:not([hidden])')
    a1 = db(p, 'a1')
    ver(a1['estado'] == 'Cobrado' and a1.get('cobros') == {'Efectivo': 100, 'Cajamar': 400} and a1['cobro'] == 'Cajamar', 'confirmar guarda el cobro repartido')
    s = saldo(p).replace('.', '')
    ver('1600' in s and '200' in s, 'el saldo suma 100 a Efectivo y 400 a Cajamar')
    ver(pc(p, 'a1').count() == 0, 'el acto sale de «Por cobrar»')
    p.click('#aviso [data-deshacer]'); p.wait_for_selector('#aviso', state='hidden')
    a1 = db(p, 'a1')
    ver(a1['estado'] == 'Confirmado' and 'cobros' not in a1 and not a1.get('cobro'), '«Deshacer» lo deja como antes')
    p.wait_for_selector('#porCobrar [data-open="actos:a1"]')
    ver(True, 'el acto vuelve a «Por cobrar»')
    pc(p, 'a2').locator('[data-cbsel$="|Cooperativa"]').click(); pc(p, 'a2').locator('[data-cbok]').click()
    p.wait_for_function("window.__DB.actos.find(r=>r.id==='a2').data.estado==='Cobrado'")
    a2 = db(p, 'a2'); ver(a2['cobro'] == 'Cooperativa' and 'cobros' not in a2, 'cobro en una sola cuenta')
    p.click('[data-tseg="cob"]')
    ver(p.locator('#cbList .pc').count() == 2, 'la pestaña «Cobrados» muestra los 2 actos cobrados')
    p.select_option('#cbCta', 'Cooperativa')
    ver(p.locator('#cbList .pc').count() == 1 and 'Fiesta Dos' in p.inner_text('#cbList'), 'filtro por cuenta')
    btn = p.locator('#cbList [data-cbrev="a2"]'); btn.click()
    ver(db(p, 'a2')['estado'] == 'Cobrado' and '¿Seguro?' in btn.inner_text(), '«Volver a pendiente» pide pulsar dos veces')
    btn.click(); p.wait_for_function("window.__DB.actos.find(r=>r.id==='a2').data.estado==='Confirmado'")
    ver(not db(p, 'a2').get('cobro'), '«Volver a pendiente» quita la cuenta')
    # ficha del acto con cobro repartido
    p.click('[data-tseg="pend"]')
    pc(p, 'a1').locator('[data-cbsel$="|Cajamar"]').click(); pc(p, 'a1').locator('[data-cbsel$="|Efectivo"]').click(); pc(p, 'a1').locator('[data-cbok]').click()
    p.wait_for_function("window.__DB.actos.find(r=>r.id==='a1').data.estado==='Cobrado'")
    p.click('[data-tseg="cob"]'); p.select_option('#cbCta', ''); p.click('#cbList [data-open="actos:a1"]')
    p.click('#fb [data-tab="musicos"]')
    ver('Repartido' in p.inner_text('#fcobBox') and [p.input_value(f'#fcobBox [data-fcimp="{k}"]') for k in ('Efectivo', 'Cajamar')] == ['250', '250'], 'la ficha del acto enseña el cobro repartido')
    ver(p.locator('#fb input[name=gasolina]:not([type=hidden])').count() == 0, 'en «Músicos y pagos» ya no está el campo de gasolina')
    p.fill('#fb input[name=importe]', '600')
    ver('Faltan' in p.inner_text('#fcobSum'), 'si cambia el contrato, avisa de que el reparto no cuadra')
    p.click('#save'); p.wait_for_timeout(300)
    ver(p.locator('#dlg[open]').count() == 1 and db(p, 'a1')['importe'] == 500, 'y no deja guardar hasta que cuadre')
    p.fill('#fcobBox [data-fcimp="Cajamar"]', '350'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    a1 = db(p, 'a1'); ver(a1['importe'] == 600 and a1.get('cobros') == {'Efectivo': 250, 'Cajamar': 350} and a1['cobro'] == 'Cajamar', 'al cuadrar, se guarda el nuevo reparto')
    p.click('#cbList [data-open="actos:a1"]'); p.click('#fb [data-tab="musicos"]'); p.click('#fcobBox [data-fcob="Efectivo"]'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    a1 = db(p, 'a1'); ver('cobros' not in a1 and a1['cobro'] == 'Cajamar' and a1['estado'] == 'Cobrado', 'quitando una cuenta queda cobrado solo en la otra')
    p.click('[data-tseg="pend"]'); p.click('#porCobrar [data-open="actos:a2"]'); p.click('#fb [data-tab="musicos"]')
    p.click('#fcobBox [data-fcob="Cooperativa"]')
    ver(p.input_value('#fb select[name=estado]') == 'Cobrado', 'en la ficha, elegir dónde se cobró pone el acto en «Cobrado»')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    a2 = db(p, 'a2'); ver(a2['estado'] == 'Cobrado' and a2['cobro'] == 'Cooperativa', 'y se guarda cobrado en la Cooperativa')
    p.click('[data-tseg="cob"]'); p.click('#cbList [data-open="actos:a2"]'); p.click('#fb [data-tab="docs"]')
    ver(p.locator('#docsBox [data-dnew]').count() == 0 and p.locator('#docsBox [data-fnew]').count() == 1 and p.locator('#docsBox [data-dup]').count() == 2, 'Documentos: solo «+ Factura», «Adjuntar contrato firmado» y «Adjuntar otro documento»')
    p.click('#cancel')
    for v in ['calendario', 'cuadrantes', 'presupuestos', 'documentos', 'plantilla', 'tesoreria', 'inventario']:
        p.evaluate(f"location.hash='#{v}'"); p.wait_for_timeout(150)
        ver(p.locator(f'#v-{v}').is_visible(), f'la pestaña {v} abre')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()

    print('Solo Cuadrantes (sin permiso de Tesorería)')
    b, p, errores = abrir(pw, ['cuadrantes'])
    ver(pc(p, 'a1').locator('[data-cbsel]').count() == 0, 'no ve los botones de cobrar')
    p.click('[data-tseg="cob"]')
    ver(p.locator('#cbList .pc').count() == 1 and p.locator('[data-cbrev]').count() == 0, 've los cobrados pero no puede devolverlos a pendiente')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
