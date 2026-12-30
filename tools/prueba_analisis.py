"""Prueba de «Lo que deja cada acto», «Comparado con el año anterior», músicos sin contestar y nombres de contratos y facturas (24/12/2026).
Uso:  python3 tools/prueba_analisis.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
NOM = {'m1': 'Ana', 'm2': 'Berto', 'm3': 'Carla'}
def acto(i, fecha, titulo, pueblo, tipo, importe, gas, pagos, conv=None):
    return {'id': i, 'titulo': titulo, 'fecha': fecha, 'pueblo': pueblo, 'tipo': tipo, 'estado': 'Cobrado', 'importe': importe, 'gasolina': gas,
            'musicos': list(pagos), 'pagos': pagos, 'conv': conv or {k: {'est': 'Confirmado', 'hist': []} for k in pagos}}
SEED = {
  'musicos': [{'id': k, 'nombre': v, 'instrumento': {'m1': 'Clarinete', 'm2': 'Saxofón alto', 'm3': 'Trompeta'}[k], 'activo': 'Activo', 'telefono': '600000000'} for k, v in NOM.items()],
  'actos': [
    acto('a1', '2026-05-01', 'Desfile', 'Elda', 'Desfile', 1000, 50, {'m1': 300, 'm2': 300, 'm3': 300}),        # queda 50 (5%)
    acto('a2', '2026-06-01', 'Ofrenda', 'Novelda', 'Ofrenda', 800, 20, {'m1': 200, 'm2': 200}),                  # queda 380 (+5 multa = 385)
    acto('a3', '2026-12-28', 'Mañana Navideña', 'Monforte del Cid', 'Otro', 500, 0, {'m1': 45, 'm2': 45, 'm3': 45},
         {'m1': {'est': 'Pendiente', 'hist': []}, 'm2': {'est': 'Pendiente', 'hist': [], 'preg': 0}, 'm3': {'est': 'Confirmado', 'hist': []}}),
    {'id': 'b1', 'titulo': 'Desfile', 'fecha': '2025-05-01', 'pueblo': 'Elda', 'tipo': 'Desfile', 'estado': 'Cobrado', 'importe': 900, 'musicos': [], 'pagos': {}},
    {'id': 'b2', 'titulo': 'Ofrenda', 'fecha': '2025-06-01', 'pueblo': 'Novelda', 'tipo': 'Ofrenda', 'estado': 'Cobrado', 'importe': 700, 'musicos': [], 'pagos': {}},
  ],
  'movs': [{'id': 'mt1', 'fecha': '2026-06-01', 'tipo': 'Multa', 'concepto': 'Tarjeta roja', 'importe': 5, 'musico': 'm1', 'acto': 'a2'}],
  'facturas': [{'id': 'f1', 'fecha': '2026-06-02', 'n': 22, 'anio': 2026, 'num': '22/2026', 'cli': {'nombre': 'Ayto'}, 'lineas': [{'desc': 'x', 'cant': 1, 'base': 800, 'aid': 'a2'}], 'actos': ['a2'], 'total': 800, 'estado': 'Pendiente', 'path': 'facturas/f1/fac-2026-022.pdf', 'nombre': '2026.FAC.022_PUMAS BAND - AYTO.pdf'}],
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
    # el reloj de la página queda fijo en el 24/12/2026 para que las fechas de la prueba no caduquen
    import datetime as _dt
    ctx.clock.install(time=_dt.datetime(2026, 12, 24, 12, 0, 0))
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL[:-1])
    ctx.add_init_script(f'window.__SEED={json.dumps(SEED)};window.__ZONAS=["cuadrantes","tesoreria"];try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#calendario'); p.wait_for_timeout(800)

    firmas = []
    p.on('console', lambda m: firmas.append(json.loads(m.text[8:])) if m.text.startswith('FIRMADO ') else None)
    print('Inicio: músicos sin contestar')
    t = p.inner_text('#inicio')
    ver('Músicos sin contestar · 2' in t and 'Sin preguntar' in t, 'Inicio avisa de los músicos «Pendiente» de los próximos actos: ' + t[t.find('Músicos'):t.find('Músicos')+120].replace('\n', ' | '))
    ver('Falta: saxofón tenor' in t and 'clarinete' not in t.split('Falta: saxofón tenor')[0][-40:], 'Inicio avisa de que en la Mañana Navideña falta el saxofón tenor')
    ver('trombón' in t and 'percusión' in t, 'y también el trombón y la percusión')
    print('Preguntar apunta la fecha')
    p.click('#inicio [data-open="actos:a3:musicos"]'); p.wait_for_selector('#dlg[open]')
    p.click('#pregBox summary'); p.wait_for_timeout(200)
    p.evaluate("window.__wo=window.open;window.open=()=>{}")
    p.click('#pgMus [data-pgmid="m1"]'); p.wait_for_timeout(400)
    p.evaluate("window.open=window.__wo")
    c = p.evaluate("window.__DB.actos.find(r=>r.id==='a3').data.conv.m1")
    ver(c.get('preg') and c['est'] == 'Pendiente', 'al abrir su WhatsApp queda apuntado cuándo se le preguntó, sin tener que guardar')
    ver('Preguntado ahora mismo' in p.inner_text('#cq'), 'en el cuadrante sale «Preguntado ahora mismo»')
    ver(p.is_visible('#faltaInst') and 'saxofón tenor' in p.inner_text('#faltaInst'), 'debajo del cuadrante avisa: «Falta en el cuadrante: saxofón tenor»')
    p.fill('#cq [data-cq="2"][data-f="inst"]', 'Saxofón tenor'); p.wait_for_timeout(200)
    ver('saxofón tenor' not in p.inner_text('#faltaInst') and 'trompeta' in p.inner_text('#faltaInst'), 'al poner a Carla de saxofón tenor, deja de pedir el tenor (y ahora pide la trompeta que tocaba ella)')
    p.click('#save'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(300)
    ver(p.evaluate("!!window.__DB.actos.find(r=>r.id==='a3').data.conv.m1.preg"), 'y se conserva al guardar el acto')
    p.goto(URL + '#calendario'); p.wait_for_timeout(800)
    ver('Preguntado ahora mismo' in p.inner_text('#inicio'), 'Inicio enseña que ya se le preguntó')
    print('Contabilidad › Temporada')
    p.goto(URL + '#tesoreria'); p.wait_for_selector('[data-tseg="res"]'); p.click('[data-tseg="res"]'); p.select_option('#tYear', '2026'); p.wait_for_timeout(300)
    k = p.inner_text('#kpis')
    ver(k.split('Margen del grupo')[0].replace('\xa0', ' ').strip().endswith('800 €'), 'el «Margen del grupo» ya no cuenta dos veces: 800 € (' + k.split('Margen')[0].strip() + ')')
    m = p.inner_text('#anMargen')
    # a1: 1000-900-50=50 · a2: 800-(400-5)-20=385 · a3: 500-135-0=365 (Pendientes cuentan) → total 800
    ver('800' in m and '3' in m, 'suma lo que queda de cada acto (50 + 385 + 365 = 800 €)')
    ver('Elda' in m and 'Novelda' in m and 'Por tipo de acto' in m, 'lo reparte por pueblo y por tipo')
    i = m.find('dejan poco')
    ver(i > 0 and 'Desfile' in m[i:], 'el Desfile de Elda (5%) sale en «Los que dejan poco o nada»')
    cmp_ = p.inner_text('#anComp')
    ver('Comparado con 2025' in cmp_ and '2300' in cmp_ and '1600' in cmp_ and '▲' in cmp_, 'compara con 2025: contratado 2.300 € frente a 1.600 €, con la flecha')
    print('Resumen del mes')
    p.click('[data-tseg="mes"]'); p.wait_for_selector('#mSel')
    ver(p.input_value('#mSel') == '2026-11', 'por defecto enseña el mes anterior (noviembre)')
    p.select_option('#mSel', '2026-06'); p.wait_for_timeout(200)
    r = p.inner_text('#mRes')
    ver('Ofrenda' in r and '800' in r and 'Queda para el grupo' in r and '385' in r, 'junio: el acto, lo contratado y lo que queda (385 €)')
    ver('Facturas hechas' in r and 'Sanciones (1)' in r and 'Músicos distintos' in r and 'Julio 2026' in r, 'también facturas, sanciones, músicos y lo apuntado para julio')
    p.click('#mCopy'); w = p.evaluate('navigator.clipboard.readText()')
    ver('Resumen de junio 2026' in w and 'Ofrenda (Novelda)' in w and 'Queda para el grupo: 385' in w, '«Copiar para WhatsApp» copia el resumen')
    p.evaluate("location.hash='#calendario'"); p.wait_for_timeout(300); p.evaluate("location.hash='#resumen'"); p.wait_for_timeout(500)
    ver(p.is_visible('#mRes') and p.input_value('#mSel') == '2026-11', 'al tocar el aviso del resumen (#resumen) se abre aquí, con el mes anterior')
    print('Facturas y contratos')
    p.click('[data-tseg="fac"]'); p.select_option('#fYear', '2026'); p.wait_for_selector('[data-fver="f1"]')
    with p.expect_popup(): p.click('[data-fver="f1"]')
    p.wait_for_timeout(800)
    f = firmas[-1] if firmas else {}
    ver(f.get('p') == 'facturas/f1/FAC-22-2026-OFRENDA NOVELDA.pdf', 'la factura se pasa a «FAC-22-2026-OFRENDA NOVELDA.pdf»: ' + str(f.get('p')))
    ver(p.evaluate("window.__DB.facturas.find(r=>r.id==='f1').data.path").endswith('FAC-22-2026-OFRENDA NOVELDA.pdf'), 'y queda apuntado en la factura')
    ver(p.locator('[data-fdes="f1"]').count() == 1, 'la factura tiene su botón de compartir o descargar')
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
