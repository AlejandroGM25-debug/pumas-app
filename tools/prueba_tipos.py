"""Prueba de los tipos de acto propios (punto 5) y del pueblo en el nombre de presupuestos y contratos (punto 9).
Uso:  python3 tools/prueba_tipos.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
SEED = {
  'actos': [
    {'id': 'a1', 'titulo': 'Fiesta', 'fecha': '2027-05-01', 'pueblo': 'Monforte del Cid', 'estado': 'Confirmado', 'tipo': 'Pasacalles',
     'docs': [{'id': 'd1', 'tipo': 'presupuesto', 'num': '115/2026', 'nombre': 'x.pdf', 'path': 'x', 'fecha': '2026-12-01', 'datos': {'total': 500, 'filas': []}}]},
    {'id': 'a2', 'titulo': 'Comida de Navidad', 'fecha': '2026-12-10', 'pueblo': 'Monforte del Cid', 'estado': 'Confirmado', 'tipo': 'Comida', 'importe': 100},
    {'id': 'aG', 'titulo': 'Del calendario', 'fecha': '2027-07-01', 'pueblo': 'Elda', 'estado': 'Confirmado', 'gcal': 'evX', 'tipo': 'Pasacalles'},
    {'id': 'a3', 'titulo': 'Cena futura', 'fecha': '2027-06-01', 'pueblo': 'Agost', 'estado': 'Confirmado', 'tipo': 'Comida'},
  ],
  'presupuestos': [{'id': 'p1', 'titulo': 'Mañana navideña', 'pueblo': 'Agost', 'estado': 'Enviado', 'hist': [{'est': 'Enviado', 'fecha': 1766000000000}],
                    'docs': [{'id': 'd2', 'tipo': 'presupuesto', 'num': '116/2026', 'nombre': 'y.pdf', 'path': 'y', 'datos': {'total': 300, 'filas': [{'fecha': '2027-01-10'}]}}]}],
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
tipos = lambda p: p.evaluate("(window.__DB.config.find(r=>r.id==='tipos')||{data:{}}).data.lista||[]")
tarjeta = lambda p, id: p.locator('#cuList .cqc', has=p.locator(f'[data-open="actos:{id}"]')).inner_text()

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["cuadrantes","tesoreria"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#cuadrantes'); p.wait_for_selector('#cuList .cqc')

    print('Punto 9 · nombre con el pueblo')
    ver('115/2026 · Presupuesto · Monforte del Cid' in tarjeta(p, 'a1'), 'tarjeta del acto: «115/2026 · Presupuesto · Monforte del Cid»')
    p.evaluate("location.hash='#presupuestos'"); p.wait_for_selector('#pList .pcard')
    ver('116/2026 · Presupuesto · Agost' in p.inner_text('#pList'), 'pestaña Presupuestos: «116/2026 · Presupuesto · Agost»')
    p.evaluate("location.hash='#documentos'"); p.select_option('#dE', '')
    ver('115/2026 · Presupuesto · Monforte del Cid' in p.inner_text('#dList'), 'Comparar precios lleva el pueblo')
    p.evaluate("location.hash='#cuadrantes'"); p.click('#cuList [data-open="actos:a1:musicos"]'); p.click('#fb [data-tab="docs"]')
    ver('115/2026 · Presupuesto · Monforte del Cid' in p.inner_text('#docsBox'), 'pestaña Documentos del acto lleva el pueblo')
    p.click('#cancel')

    print('Punto 5 · tipos propios')
    ver('Sin músicos' in tarjeta(p, 'a3'), 'antes de crear el tipo, la cena avisa de que faltan músicos')
    p.evaluate("location.hash='#tesoreria'")
    ver('Comida de Navidad' in p.inner_text('#porCobrar'), 'antes, la comida sale en «Por cobrar»')
    p.evaluate("location.hash='#cuadrantes'"); p.click('#cuList [data-open="actos:a3"]'); p.wait_for_selector('#dlg[open]')
    ver(p.locator('#tipoNew').is_hidden(), 'la caja de tipo nuevo está escondida')
    p.select_option('#fb select[name=tipo]', '__nuevo')
    ver(p.locator('#tipoNew').is_visible(), 'elegir «Crear un tipo nuevo…» abre la caja')
    p.click('[data-tncancel]')
    ver(p.input_value('#fb select[name=tipo]') == 'Comida' and p.locator('#tipoNew').is_hidden(), '«Cancelar» deja el tipo como estaba')
    p.select_option('#fb select[name=tipo]', '__nuevo'); p.fill('#tnNom', 'comida')
    ver(not p.is_checked('#tnAct'), 'por defecto, un tipo nuevo NO es actuación')
    p.click('[data-tnok]'); p.wait_for_function("(window.__DB.config.find(r=>r.id==='tipos')||{data:{lista:[]}}).data.lista.length===1")
    ver(tipos(p) == [{'nombre': 'Comida', 'actuacion': False}], 'se guarda el tipo nuevo')
    p.select_option('#fb select[name=tipo]', '__nuevo'); p.fill('#tnNom', 'Reunión'); p.check('#tnAct'); p.click('[data-tnok]')
    p.wait_for_function("window.__DB.config.find(r=>r.id==='tipos').data.lista.length===2")
    ver(p.input_value('#fb select[name=tipo]') == 'Reunión', 'el tipo creado queda elegido')
    p.select_option('#fb select[name=tipo]', 'Comida'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    p.wait_for_function("[...document.querySelectorAll('#cuList .cqc')].some(c=>c.innerText.includes('Comida'))", timeout=5000)
    t = tarjeta(p, 'a3')
    ver('Sin músicos' not in t and 'Falta decidir' not in t and 'Comida' in t, 'la cena ya no avisa de músicos ni uniforme, y enseña su tipo')
    ver('Sin músicos' in tarjeta(p, 'a1'), 'una actuación normal sigue avisando')
    p.evaluate("location.hash='#tesoreria'")
    ver('Comida de Navidad' not in p.inner_text('#porCobrar'), 'la comida ya no sale en «Por cobrar»')
    p.click('[data-tseg="res"]')
    ver('100' not in p.inner_text('#kpis'), 'la comida no cuenta en el resumen del año')
    p.evaluate("location.hash='#cuadrantes'"); p.click('#cuList [data-open="actos:a3"]'); p.wait_for_selector('#dlg[open]')
    p.select_option('#fb select[name=tipo]', '__nuevo')
    d = p.locator('[data-tndel="0"]'); d.click(); d.click()
    p.wait_for_function("window.__DB.config.find(r=>r.id==='tipos').data.lista.length===1")
    ver(tipos(p) == [{'nombre': 'Reunión', 'actuacion': True}], 'un tipo creado se puede borrar de la lista')
    p.click('[data-tncancel]'); p.click('#cancel')
    print('Borrar un acto que está en Google Calendar')
    p.fill('#cuq', 'Del calendario'); p.click('#cuList [data-open="actos:aG"]'); p.wait_for_selector('#dlg[open]')
    p.click('#del'); p.click('#del'); p.wait_for_selector('#dlg', state='hidden')
    cs = p.evaluate("(window.__DB.config.find(r=>r.id==='calsync')||{data:{}}).data.cancelar||[]")
    ver(cs == ['evX'], 'al borrarlo, queda apuntado para poner «CANCELADO» en el calendario')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
