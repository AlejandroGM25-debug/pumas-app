"""Prueba de las compras que adelanta alguien de su bolsillo («Por devolver»).
Uso:  python3 tools/prueba_adelantos.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib, datetime
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
SEED = {
  'config': [{'id': 'saldos', 'fecha': '2026-01-01', 'Efectivo': 100, 'Cajamar': 1000, 'Cooperativa': 0}],
  'musicos': [{'id': 'm1', 'nombre': 'Alejandro Gandía', 'instrumento': 'Trompeta', 'activo': 'Activo'}],
  'actos': [],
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
HOY = datetime.date.today().isoformat()

def saldos(p):  # {'Efectivo': 100.0, ...}
    r = {}
    for t in p.locator('#saldos .kpi').all_inner_texts():
        v, l = t.split('\n')[0], t.split('\n')[-1]
        n = float(re.sub(r'[^\d,-]', '', v).replace(',', '.') or 0)
        for k in ('Efectivo', 'Cajamar', 'Cooperativa'):
            if k in l: r[k] = n
    return r
movs = lambda p: p.evaluate("window.__DB.movs.map(r=>({...r.data,id:r.id}))")

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["tesoreria","devoluciones"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#tesoreria'); p.wait_for_selector('#saldos .kpi')

    print('Apuntar una compra que adelantó alguien')
    p.click('.quick [data-tipo="Gasto"]'); p.wait_for_selector('#dlg[open]')
    vis = lambda n: p.locator(f'#fb [name={n}]').locator('xpath=ancestor::label').is_visible()
    ver(vis('pagadoPor') and not vis('devEstado') and vis('cuenta'), 'el campo «Lo pagó de su bolsillo» está; la devolución aún no')
    p.fill('#fb input[name=concepto]', 'Cuerdas'); p.fill('#fb input[name=importe]', '40'); p.fill('#fb input[name=pagadoPor]', 'alejandro gandia')
    ver(vis('devEstado') and not vis('devCuenta') and not vis('cuenta'), 'al poner quién lo pagó, sale «Devolución» y se esconde la cuenta')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    m = [x for x in movs(p) if x['concepto'] == 'Cuerdas'][0]
    ver(m['pagadoPor'] == 'Alejandro Gandía' and m['devEstado'] == 'Pendiente', 'se guarda como pendiente de devolver a «Alejandro Gandía» (escrito como siempre)')
    ver(saldos(p)['Efectivo'] == 100, 'todavía no resta nada de las cuentas')
    p.wait_for_selector('#devCard:not([hidden])', timeout=5000)
    ver(p.locator('#devCard').is_visible() and 'Cuerdas' in p.inner_text('#porDevolver') and 'Alejandro Gandía: 40' in p.inner_text('#devTot'), '«Por devolver» enseña la compra y cuánto se le debe')
    ver(p.inner_text('#tcPend') == '1', 'cuenta en el número de «Pendiente»')

    print('Devolverle el dinero')
    p.click(f'#porDevolver [data-dvsel="{m["id"]}|Efectivo"]')
    ver(movs(p)[0].get('devEstado') == 'Pendiente', 'tocar la cuenta todavía no devuelve nada')
    p.click(f'#porDevolver [data-dvok="{m["id"]}"]'); p.wait_for_selector('#aviso:not([hidden])')
    m = [x for x in movs(p) if x['concepto'] == 'Cuerdas'][0]
    ver(m['devEstado'] == 'Devuelto' and m['devCuenta'] == 'Efectivo' and m['devFecha'] == HOY, 'al confirmar queda devuelto desde Efectivo, con fecha de hoy')
    ver(saldos(p)['Efectivo'] == 60 and p.locator('#devCard').is_hidden(), 'ahora sí resta 40 € de Efectivo y la lista queda vacía')
    p.click('#aviso [data-deshacer]'); p.wait_for_selector('#aviso', state='hidden')
    ver([x for x in movs(p) if x['concepto'] == 'Cuerdas'][0]['devEstado'] == 'Pendiente' and saldos(p)['Efectivo'] == 100, '«Deshacer» la deja pendiente otra vez')

    print('Desde la ficha del gasto y gastos normales')
    p.click('[data-tseg="movs"]')
    ver('pendiente de devolver' in p.inner_text('#mBody'), 'en «Compras y gastos» se ve que está pendiente de devolver')
    p.click(f'#mBody [data-open="movs:{m["id"]}"]'); p.wait_for_selector('#dlg[open]')
    p.select_option('#fb select[name=devEstado]', 'Devuelto')
    ver(vis('devCuenta') and vis('devFecha'), 'al marcar «Devuelto» pide desde qué cuenta y cuándo')
    p.click('#save'); p.wait_for_timeout(300)
    ver(p.locator('#dlg[open]').count() == 1 and 'qué cuenta' in p.inner_text('#note'), 'sin cuenta no deja guardar')
    p.select_option('#fb select[name=devCuenta]', 'Cajamar'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    p.wait_for_timeout(300); ver(saldos(p)['Cajamar'] == 960, 'devuelto desde Cajamar: resta de Cajamar')
    p.click('.quick [data-tipo="Gasto"]'); p.fill('#fb input[name=concepto]', 'Cinta'); p.fill('#fb input[name=importe]', '10')
    p.select_option('#fb select[name=cuenta]', 'Cajamar'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden')
    p.wait_for_timeout(300); c = [x for x in movs(p) if x['concepto'] == 'Cinta'][0]
    ver(not c['pagadoPor'] and not c['devEstado'] and saldos(p)['Cajamar'] == 950, 'una compra que paga el grupo funciona como siempre')
    p.click('[data-tseg="res"]')
    ver('50' in p.inner_text('#kpis'), 'en el resumen del año, las dos compras cuentan como gasto del grupo (50 €)')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()

    print('Tesorería sin «Devoluciones» (por ejemplo, Antonio)')
    seed = dict(SEED); seed['movs'] = [
        {'id': 'p1', 'fecha': '2026-12-20', 'tipo': 'Gasto', 'concepto': 'Pendiente', 'importe': 30, 'cuenta': 'Efectivo', 'pagadoPor': 'Vicente Calpena', 'devEstado': 'Pendiente'},
        {'id': 't1', 'fecha': '2026-12-18', 'tipo': 'Gasto', 'concepto': 'Con ticket equivocado', 'importe': 12, 'cuenta': 'Efectivo', 'ticket': 'tk/2026-12-18-mal.jpg'},
        {'id': 'd1', 'fecha': '2026-12-19', 'tipo': 'Gasto', 'concepto': 'Devuelta', 'importe': 20, 'cuenta': 'Efectivo', 'pagadoPor': 'Vicente Calpena', 'devEstado': 'Devuelto', 'devCuenta': 'Cajamar', 'devFecha': '2026-12-20'}]
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(seed)};window.__ZONAS=["tesoreria"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#tesoreria'); p.wait_for_selector('#devCard:not([hidden])')
    ver(p.locator('#porDevolver [data-dvsel]').count() == 0 and 'la marcan Roberto, Vicente' in p.inner_text('#porDevolver'), 've la lista «Por devolver» pero no los botones de devolver')
    p.click('.quick [data-tipo="Gasto"]'); p.fill('#fb input[name=concepto]', 'Ticket nuevo'); p.fill('#fb input[name=importe]', '15'); p.fill('#fb input[name=pagadoPor]', 'Antonio Asensi')
    ver(p.locator('#fb select[name=devEstado]').is_disabled(), 'puede apuntar quién lo pagó, pero no cambiar el estado de la devolución')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(200)
    n = [x for x in movs(p) if x['concepto'] == 'Ticket nuevo'][0]
    ver(n['pagadoPor'] == 'Antonio Asensi' and n['devEstado'] == 'Pendiente', 'la compra queda pendiente de devolver')
    p.click('[data-tseg="movs"]'); p.click('#mBody [data-open="movs:d1"]'); p.wait_for_selector('#dlg[open]')
    p.fill('#fb textarea[name=notas]', 'nota nueva'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(200)
    d = [x for x in movs(p) if x['id'] == 'd1'][0]
    ver(d['notas'] == 'nota nueva' and d['devEstado'] == 'Devuelto' and d['devCuenta'] == 'Cajamar', 'en una compra ya devuelta puede cambiar la nota, y la devolución se queda como estaba')
    print('Quitar un ticket subido por error')
    p.click('[data-tseg="movs"]'); p.click('#mBody [data-open="movs:t1"]'); p.wait_for_selector('#dlg[open]')
    p.click('#fb [data-tkdel="ticket"]')
    ver('Ticket quitado' in p.inner_text('#tk-ticket'), 'en la compra se puede quitar el ticket')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(2000)
    ver(not [x for x in movs(p) if x['id'] == 't1'][0].get('ticket'), 'al guardar, la compra se queda sin ticket')
    ver(p.evaluate("window.__BORRADOS||[]") == ['tickets/tk/2026-12-18-mal.jpg'], 'y el archivo del ticket se borra')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
