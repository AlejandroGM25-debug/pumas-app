"""Prueba de la campanita de novedades (revisión 18/12/2026, punto 6).
Uso:  python3 tools/prueba_avisos.py      (necesita playwright y Chrome; usa tools/mock-supabase.js, no toca datos reales)"""
import json, re, sys, threading, functools, http.server, pathlib
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
WEB, MOCK = RAIZ / 'web', (RAIZ / 'tools' / 'mock-supabase.js').read_text(encoding='utf-8')
# «Prueba» (quien entra en la prueba) miró por última vez en t=1000. Desde entonces, Vicente ha tocado cosas.
SEED = {
  'config': [{'id': 'visto-prueba', 't': 1000, 'a': {
      'a1': '2099-01-10|10:00|Confirmado|Fiesta|Agost',
      'a4': '2099-02-01|12:00|Confirmado|Igual|Elda',
      'aDel': '2099-03-01||Confirmado|Borrado|Elda'}}],
  'actos': [
    {'id': 'a1', 'titulo': 'Fiesta', 'fecha': '2099-01-12', 'hora': '10:00', 'pueblo': 'Agost', 'estado': 'Confirmado', 'updPor': 'Vicente Calpena', 'updT': 5000, 'upd': 5000},
    {'id': 'a2', 'titulo': 'Boda', 'fecha': '2099-04-01', 'pueblo': 'Novelda', 'estado': 'Pendiente', 'creadoPor': 'Vicente Calpena', 'creado': 4000, 'upd': 4000},
    {'id': 'a3', 'titulo': 'Mío', 'fecha': '2099-05-01', 'pueblo': 'Novelda', 'estado': 'Pendiente', 'creadoPor': 'Prueba', 'creado': 4000, 'upd': 4000},
    {'id': 'a4', 'titulo': 'Igual', 'fecha': '2099-02-01', 'hora': '12:00', 'pueblo': 'Elda', 'estado': 'Confirmado'},
    {'id': 'aViejo', 'titulo': 'Antiguo', 'fecha': '2020-01-01', 'pueblo': 'Elda', 'estado': 'Cobrado'},
  ],
  'presupuestos': [{'id': 'p1', 'titulo': 'Mañana navideña', 'pueblo': 'Agost', 'estado': 'Enviado',
                    'hist': [{'est': 'Borrador', 'por': 'Prueba', 'fecha': 500}, {'est': 'Enviado', 'por': 'Vicente Calpena', 'fecha': 6000}], 'docs': []}],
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

MOVIL = '''window.Notification={permission:'default',requestPermission:async()=>(window.Notification.permission='granted')};
window.PushManager=function(){};let sub=null;
const pm={getSubscription:async()=>sub,subscribe:async(o)=>{window.__clave=o.applicationServerKey;sub={endpoint:'https://push.prueba/movil1',toJSON(){return {endpoint:this.endpoint,keys:{p256dh:'P',auth:'A'}}},unsubscribe:async()=>{sub=null;return true}};return sub}};
const reg={pushManager:pm};Object.defineProperty(navigator,'serviceWorker',{value:{getRegistration:async()=>reg,ready:Promise.resolve(reg),register:async()=>reg}});
navigator.setAppBadge=async n=>{window.__badge=n};navigator.clearAppBadge=async()=>{window.__badge=0};'''

def abrir(pw, seed, extra='', hash='#calendario'):
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(service_workers='block', viewport={'width': 1200, 'height': 900})
    ctx.add_init_script(f'window.__SEED={json.dumps(seed)};window.__ZONAS=["cuadrantes"];try{{localStorage.clear()}}catch(e){{}}' + extra)
    ctx.route(re.compile(r'^https?://(?!127\.0\.0\.1).*'), lambda r: r.abort())
    ctx.route('**/supabase-js@*/**', lambda r: r.fulfill(body=MOCK, content_type='text/javascript'))
    p = ctx.new_page(); err = []
    p.on('pageerror', lambda e: err.append(str(e)))
    p.goto(URL + hash); p.wait_for_selector('#bell:not([hidden])')
    return b, p, err
visto = lambda p: p.evaluate("(window.__DB.config.find(r=>r.id==='visto-prueba')||{}).data")

with sync_playwright() as pw:
    print('Con novedades pendientes')
    b, p, err = abrir(pw, SEED)
    p.wait_for_function("document.querySelector('#bellN').textContent!==''")
    ver(p.inner_text('#bellN') == '4', f'la campanita marca 4 novedades (marca {p.inner_text("#bellN")})')
    p.click('#bell'); p.wait_for_selector('#dlgNov[open]')
    t = p.inner_text('#novB')
    ver('Acto nuevo' in t and 'Boda' in t and 'Por Vicente' in t, 'avisa del acto nuevo y de quién lo añadió')
    ver('cambia de fecha' in t and 'Fiesta' in t, 'avisa del cambio de fecha')
    ver('Acto borrado' in t and 'Borrado' in t, 'avisa del acto borrado')
    ver('Mañana navideña' in t and 'esperando respuesta' in t, 'avisa del presupuesto enviado por otro')
    ver('Mío' not in t and 'Igual' not in t and 'Antiguo' not in t, 'no avisa de lo propio, de lo que no cambió ni de lo antiguo')
    p.wait_for_function("(window.__DB.config.find(r=>r.id==='visto-prueba')||{data:{}}).data.t>1000")
    v = visto(p); ver('a2' in v['a'] and 'aDel' not in v['a'], 'al abrirla, queda todo marcado como visto')
    p.click('#novB [data-novacto="a2"]'); p.wait_for_selector('#dlg[open]')
    ver('Boda' in p.inner_text('#dT'), 'tocar un aviso abre ese acto')
    p.click('#cancel'); p.wait_for_timeout(200)
    ver(p.inner_text('#bellN') == '', 'después, la campanita queda a cero')
    p.click('#bell'); ver('No hay nada nuevo' in p.inner_text('#novB') and 'Boda' in p.inner_text('#novB'), 'al volver a abrirla dice que no hay nada nuevo y enseña lo último visto')
    p.click('#dlgNov [data-novclose].btn')
    p.click('#prox [data-open="actos:a4"]'); p.wait_for_selector('#dlg[open]')
    p.fill('#fb input[name=hora]', '13:00'); p.click('#save'); p.wait_for_selector('#dlg', state='hidden'); p.wait_for_timeout(200)
    ver(p.inner_text('#bellN') == '', 'lo que cambio yo no me avisa a mí')
    a4 = p.evaluate("window.__DB.actos.find(r=>r.id==='a4').data")
    ver(a4.get('updPor') == 'Prueba' and a4.get('updT') == a4.get('upd'), 'el acto guarda quién lo cambió (para avisar a los demás)')
    ver(not err, 'sin errores en la página' + (': ' + ' | '.join(err) if err else ''))
    b.close()

    print('Primera vez en la app')
    seed = dict(SEED); seed['config'] = []
    b, p, err = abrir(pw, seed)
    p.wait_for_function("!!window.__DB.config.find(r=>r.id==='visto-prueba')")
    ver(p.inner_text('#bellN') == '', 'la primera vez no salen avisos de todo lo anterior')
    ver(not err, 'sin errores en la página' + (': ' + ' | '.join(err) if err else ''))
    b.close()
    print('Avisos en el móvil')
    b, p, err = abrir(pw, SEED, MOVIL, '#novedades')
    p.wait_for_selector('#dlgNov[open]')
    ver(True, 'al abrir la app desde una notificación (#novedades) salen las novedades')
    p.wait_for_selector('#pushBox [data-pushon]')
    ver('Activar avisos en este móvil' in p.inner_text('#pushBox'), 'en Novedades está el botón «Activar avisos en este móvil»')
    p.click('#pushBox [data-pushon]'); p.wait_for_selector('#pushBox [data-pushoff]')
    c = p.evaluate("(window.__DB.config.find(r=>r.id==='push-prueba')||{}).data")
    ver(c and c['nombre'] == 'Prueba' and c['subs'][0]['endpoint'].endswith('movil1'), 'al activarlo se guarda este móvil para mandarle avisos')
    ver(p.evaluate('window.__clave.length') == 65, 'el móvil se apunta con la clave pública de la app')
    ver('activados' in p.inner_text('#pushBox'), 'y dice que están activados')
    p.click('#pushBox [data-pushoff]'); p.wait_for_selector('#pushBox [data-pushon]')
    ver(p.evaluate("window.__DB.config.find(r=>r.id==='push-prueba').data.subs.length") == 0, 'al desactivarlo se quita')
    p.click('#dlgNov [data-novclose].btn')
    ver(p.evaluate('window.__badge') == 0, 'con todo visto, el icono del móvil queda sin número')
    ver(not err, 'sin errores en la página' + (': ' + ' | '.join(err) if err else ''))
    b.close()
    b, p, err = abrir(pw, SEED, MOVIL)
    p.wait_for_function("document.querySelector('#bellN').textContent!==''")
    ver(p.evaluate('window.__badge') == 4, 'el icono del móvil marca las 4 novedades pendientes')
    p.evaluate("window.Notification.permission='denied'"); p.click('#bell'); p.wait_for_selector('#pushBox p')
    ver('bloqueados' in p.inner_text('#pushBox'), 'si los avisos están bloqueados, explica cómo permitirlos')
    b.close()
srv.shutdown()
print('TODO OK' if not fallos else f'{len(fallos)} FALLO(S)'); sys.exit(1 if fallos else 0)
