"""Prueba del presupuesto: negrita en «Músicos» y precio por acto con varias actuaciones (pedido por Antonio el 23/12/2026).
Uso:  python3 tools/prueba_presupuesto_precios.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
SEED = {'musicos': [], 'config': [{'id': 'agrupacion', 'iban': 'X'}],
        'presupuestos': [{'id': 'pv', 'titulo': 'Desfile', 'pueblo': 'Elda', 'estado': 'Enviado', 'creado': '2026-12-01', 'hist': [], 'actos': [], 'total': 900,
                          'docs': [{'id': 'dv', 'tipo': 'presupuesto', 'num': '120/2026', 'n': 120, 'anio': 2026, 'nombre': '2026.PPTO.120_PUMAS BAND - DESFILE.pdf', 'path': 'presupuestos/pv/ppto-2026-120.pdf', 'fecha': '2026-12-01', 'datos': {}}]}]}
fallos = []
def ver(cond, txt):
    print(('  OK   ' if cond else '  FALLO ') + txt)
    if not cond: fallos.append(txt)

class Silencio(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Silencio, directory=str(WEB)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'

def abrir(pw, zonas, seed=SEED):
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL[:-1])
    ctx.add_init_script(f'window.__SEED={json.dumps(seed)};window.__ZONAS={json.dumps(zonas)};try{{localStorage.clear()}}catch(e){{}}')
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    # generador de PDF simulado: guarda lo que se iba a imprimir
    ctx.route('**/pdfmake@*/**', lambda r: r.fulfill(body="window.pdfMake={createPdf:d=>{window.__pdf=d;return {getBlob:cb=>cb(new Blob(['x']))}}};", content_type='text/javascript'))
    p = ctx.new_page(); errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.goto(URL + '#presupuestos'); p.wait_for_selector('#pNew:not([hidden])')
    return b, p, errores

with sync_playwright() as pw:
    b, p, errores = abrir(pw, ['cuadrantes'])
    p.click('#pNew'); p.wait_for_selector('#dlgDoc[open]')
    p.fill('#ddB [data-pk="titulo"]', 'Hoguera Barrio Obrero'); p.fill('#ddB [data-pk="pueblo"]', 'Alicante')
    p.fill('#ddB [data-k="t1"]', 'HOGUERA BARRIO OBRERO')
    ver(p.locator('#ddB [data-fk="precio"]').count() == 0, 'con una sola actuación no hay precio por acto')
    p.fill('#ddB [data-fi="0"][data-fk="fecha"]', '2027-06-20'); p.fill('#ddB [data-fi="0"][data-fk="musicos"]', '**36 músicos** + 2 tiradores'); p.fill('#ddB [data-fi="0"][data-fk="evento"]', 'Desfile')
    p.click('#ddB [data-dadd]')
    ver(p.locator('#ddB [data-fk="precio"]').count() == 2, 'con varias actuaciones, cada una tiene su precio')
    p.fill('#ddB [data-fi="1"][data-fk="fecha"]', '2027-06-21'); p.fill('#ddB [data-fi="1"][data-fk="musicos"]', '12'); p.fill('#ddB [data-fi="1"][data-fk="evento"]', 'Charanga')
    p.fill('#ddB [data-fi="0"][data-fk="precio"]', '1900'); p.fill('#ddB [data-fi="1"][data-fk="precio"]', '750')
    ver(p.input_value('#ddB [data-k="total"]') == '2650', 'el total se suma solo (1900 + 750)')
    p.fill('#ddB [data-k="total"]', '2000'); p.evaluate("document.querySelector('#ddB [data-k=total]').dispatchEvent(new Event('input',{bubbles:true}))")
    p.click('#ddF [data-dprev]'); p.wait_for_timeout(300)
    ver('no coincide con el precio total' in p.inner_text('#note'), 'si la suma no coincide con el total, avisa')
    p.fill('#ddB [data-k="total"]', '2650'); p.evaluate("document.querySelector('#ddB [data-k=total]').dispatchEvent(new Event('input',{bubbles:true}))")
    with p.expect_popup(): p.click('#ddF [data-dprev]')
    p.wait_for_timeout(500)
    t = p.evaluate("JSON.stringify(window.__pdf.content)")
    ver('PRECIO\\n(por acto)' in t and '1900€' in t and '750€' in t, 'el PDF lleva la columna «PRECIO (por acto)» con cada precio')
    ver('"text":"36 músicos","bold":true' in t and '**' not in t and '"text":" + 2 tiradores"' in t, 'en «Músicos» la negrita funciona y no salen los asteriscos')
    print('Nombre del archivo')
    p.fill('#ddB [data-pk="titulo"]', 'Desfile'); p.fill('#ddB [data-pk="pueblo"]', 'Elda')
    p.click('#ddF [data-dsave]'); p.wait_for_selector('#dlgDoc', state='hidden'); p.wait_for_timeout(300)
    doc = p.evaluate("window.__DB.presupuestos.find(r=>r.id!=='pv').data.docs[0]")
    ver(doc['nombre'] == 'PPTO-1-2026-DESFILE ELDA.pdf', 'se guarda como «PPTO-1-2026-DESFILE ELDA.pdf» (número, año, acto y municipio): ' + doc['nombre'])
    ver(doc['path'].endswith('/PPTO-1-2026-DESFILE ELDA.pdf'), 'el archivo guardado también lleva ese nombre, para que salga bien al compartirlo desde «Ver PDF»')
    p.evaluate("window.__PDFS=[]")
    firmas = []
    p.on('console', lambda m: firmas.append(json.loads(m.text[8:])) if m.text.startswith('FIRMADO ') else None)
    p.click('[data-pdes][data-pdes="' + p.evaluate("window.__DB.presupuestos.find(r=>r.id!=='pv').id") + '"]'); p.wait_for_timeout(600)
    f = firmas[-1] if firmas else None
    ver(f and f['o'] and f['o']['download'] == 'PPTO-1-2026-DESFILE ELDA.pdf', '«Descargar PDF» lo baja con ese nombre')
    print('Presupuesto antiguo')
    p.goto(URL + '#presupuestos'); p.wait_for_selector('[data-pdes="pv"]')
    firmas.clear()
    with p.expect_popup(): p.click('[data-pver="pv"]')
    p.wait_for_timeout(800)
    f = firmas[-1] if firmas else {}
    ver(f.get('p') == 'presupuestos/pv/PPTO-120-2026-DESFILE ELDA.pdf', 'uno antiguo se pasa una vez a su nombre bueno, para que la vista previa del iPhone lo enseñe: ' + str(f))
    dv = p.evaluate("window.__DB.presupuestos.find(r=>r.id==='pv').data.docs[0]")
    ver(dv['path'] == 'presupuestos/pv/PPTO-120-2026-DESFILE ELDA.pdf' and 'presupuestos/pv/ppto-2026-120.pdf' in p.evaluate('window.__BORRADOS||[]').__str__().replace('documentos/', ''), 'queda apuntado el archivo nuevo y se borra el viejo')
    print('Compartir como archivo (móvil)')
    q = p.context.new_page(); q.on('pageerror', lambda e: errores.append(str(e)))
    q.add_init_script("""navigator.canShare=()=>true;navigator.share=async o=>{window.__COMPARTIDO=o.files.map(f=>f.name+'|'+f.type);};
      const f0=window.fetch;window.fetch=(u,...r)=>String(u)==='about:blank'?Promise.resolve(new Response(new Blob(['%PDF'],{type:'application/pdf'}))):f0(u,...r);""")
    q.goto(URL + '#presupuestos'); q.wait_for_selector('[data-pdes="pv"]')
    ver(q.inner_text('[data-pdes="pv"]') == 'Compartir PDF', 'en el móvil el botón es «Compartir PDF»')
    q.click('[data-pdes="pv"]'); q.wait_for_function('window.__COMPARTIDO')
    c = q.evaluate('window.__COMPARTIDO')
    ver(c == ['PPTO-120-2026-DESFILE ELDA.pdf|application/pdf'], 'comparte solo el PDF, ya con su nombre, sin enlace: ' + str(c))
    ver(not errores, 'sin errores en la página' + (': ' + ' | '.join(errores) if errores else ''))
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
