"""Prueba de las listas de clientes e instrumentos (revisión 18/12/2026, puntos 1 y 2).
Uso:  python3 tools/prueba_listas.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
SEED = {
  'musicos': [
    {'id': 'm1', 'nombre': 'Ana Trompeta', 'instrumento': 'Trompeta', 'activo': 'Activo'},
    {'id': 'm2', 'nombre': 'Berto Trompeta', 'instrumento': 'Trompeta', 'activo': 'Activo'},
    {'id': 'm3', 'nombre': 'Carla', 'instrumento': 'trompeta', 'activo': 'Activo'},
    {'id': 'm4', 'nombre': 'Dani', 'instrumento': 'Bombo', 'activo': 'Activo'},
    {'id': 'm5', 'nombre': 'Eva Baja', 'instrumento': 'Trompeta', 'activo': 'Baja'},
  ],
  'actos': [
    {'id': 'a1', 'titulo': 'Fiesta Uno', 'fecha': '2027-02-01', 'pueblo': 'Agost', 'estado': 'Confirmado', 'cliente': 'Comisión de Fiestas Agost', 'contacto': '600 111 222'},
    {'id': 'a2', 'titulo': 'Fiesta Dos', 'fecha': '2027-02-02', 'pueblo': 'Agost', 'estado': 'Confirmado', 'cliente': 'Comisión de Fiestas Agost'},
    {'id': 'a3', 'titulo': 'Fiesta Tres', 'fecha': '2027-02-03', 'pueblo': 'Agost', 'estado': 'Confirmado', 'cliente': 'comision de fiestas agost'},
    {'id': 'a4', 'titulo': 'Boda', 'fecha': '2027-03-01', 'pueblo': 'Novelda', 'estado': 'Confirmado', 'cliente': 'Comision Unica'},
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
db = lambda p, col, id: p.evaluate(f"(window.__DB.{col}.find(r=>r.id==='{id}')||{{}}).data")
opciones = lambda p, sel: p.eval_on_selector_all(sel + ' option', 'os=>os.map(o=>o.value)')

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["cuadrantes","tesoreria"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#cuadrantes'); p.wait_for_selector('#cuList .cqc, #cuList .fold')

    print('Punto 1 · clientes')
    p.click('#v-cuadrantes [data-new="actos"]'); p.wait_for_selector('#dlg[open]')
    ops = opciones(p, '#dl-cliente')
    ver(sorted(ops) == sorted(['Comision Unica', 'Comisión de Fiestas Agost']), 'la lista de clientes no repite al mismo cliente escrito de dos maneras')
    p.fill('#fb input[name=titulo]', 'Acto nuevo'); p.fill('#fb input[name=fecha]', '2027-04-01')
    p.fill('#fb input[name=cliente]', 'comision de fiestas  AGOST')
    ver(p.input_value('#fb input[name=contacto]') == '600 111 222', 'al poner un cliente conocido se trae su contacto')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    nuevo = p.evaluate("window.__DB.actos.find(r=>r.data.titulo==='Acto nuevo').data")
    ver(nuevo['cliente'] == 'Comisión de Fiestas Agost', 'se guarda con la forma de siempre: «Comisión de Fiestas Agost»')
    p.select_option('#cuF', 'all'); p.fill('#cuq', 'comision fiestas'); p.wait_for_timeout(100)
    ver(p.locator('#cuList [data-open^="actos:"]').count() == 0, 'buscar palabras sueltas que no van seguidas no inventa resultados')
    p.fill('#cuq', 'comision de fiestas'); p.wait_for_timeout(100)
    ver('Fiesta Uno' in p.inner_text('#cuList') or p.locator('#cuFolds .fchip').count() > 0, 'el buscador encuentra al cliente sin tildes ni mayúsculas')
    p.fill('#cuq', 'Boda'); p.click('#cuList [data-open="actos:a4"]')
    p.wait_for_selector('#dlg[open]')
    p.fill('#fb input[name=cliente]', 'Comisión Única'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    ver(db(p, 'actos', 'a4')['cliente'] == 'Comisión Única', 'se puede corregir una falta en un cliente que solo sale una vez')

    print('Punto 2 · instrumentos')
    p.fill('#cuq', 'Fiesta Uno'); p.click('#cuList [data-open="actos:a1:musicos"]'); p.wait_for_selector('#dlg[open]')
    ver(opciones(p, '#dl-inst') == ['Bombo', 'Trompeta'], 'la lista de instrumentos no repite «Trompeta» y «trompeta»')
    p.fill('#addName', 'trompeta')
    sug = p.locator('#addSug [data-addsug]')
    ver(sug.count() == 3, 'escribir «trompeta» sugiere las 3 trompetas activas (no la que está de baja)')
    ver('Trompeta' in sug.first.inner_text(), 'cada sugerencia enseña su instrumento')
    p.click('#addSug [data-addsug="m3"]')
    ver(p.locator('#cq .cqr').count() == 1 and p.input_value('#addName') == '' and p.locator('#addSug [data-addsug]').count() == 0, 'tocar una sugerencia lo añade al cuadrante')
    p.fill('#addName', 'trom')
    ver(p.locator('#addSug [data-addsug]').count() == 2, 'el que ya está en el cuadrante no vuelve a salir')
    p.fill('#addName', 'dan'); ver(p.locator('#addSug [data-addsug="m4"]').count() == 1, 'también busca por nombre')
    p.fill('#addName', 'zzz'); ver('Nadie' in p.inner_text('#addSug'), 'si no hay nadie, lo dice')
    p.fill('#addName', '')
    p.fill('#cq input[data-f=inst]', 'trompeta ')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    ver(db(p, 'actos', 'a1')['inst'] == {'m3': 'Trompeta'}, 'el instrumento del cuadrante se guarda con la forma de siempre')
    p.evaluate("location.hash='#plantilla'"); p.click('#plBody [data-open="musicos:m3"]'); p.wait_for_selector('#dlg[open]')
    ver(p.locator('#fb input[name=instrumento][list="dl-instrumento"]').count() == 1, 'la ficha del músico también sugiere instrumentos')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    ver(db(p, 'musicos', 'm3')['instrumento'] == 'Trompeta', 'al guardar el músico se iguala «trompeta» a «Trompeta»')
    p.evaluate("location.hash='#presupuestos'"); p.click('#pNew'); p.wait_for_selector('#dlgDoc[open]')
    ver('Comisión de Fiestas Agost' in opciones(p, '#dl-pcli'), 'el presupuesto nuevo también sugiere clientes')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
