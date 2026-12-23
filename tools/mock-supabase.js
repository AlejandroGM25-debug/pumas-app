/* Supabase simulado para las pruebas: sustituye a la librería real (no toca datos de verdad).
   Las pruebas ponen antes window.__SEED = {actos:[...], musicos:[...], ...} y window.__ZONAS = ['tesoreria',...]. */
(function () {
  const DB = {}; const seed = window.__SEED || {};
  for (const t of ['actos', 'musicos', 'movs', 'inv', 'config', 'presupuestos', 'facturas', 'reuniones']) DB[t] = (seed[t] || []).map(r => ({ id: r.id, data: (({ id, ...x }) => x)(r) }));
  window.__DB = DB; window.__ESCRITURAS = 0; window.__ESCRITURAS_T = {};
  const ok = (data) => Promise.resolve({ data, error: null });
  function query(t) {
    const st = { filtros: [] };
    const q = {
      select() { return q; }, eq(k, v) { st.filtros.push([k, v]); return q; },
      range(a, b) { return ok((DB[t] || []).slice(a, b + 1).map(r => ({ id: r.id, data: JSON.parse(JSON.stringify(r.data)) }))); },
      maybeSingle() { return ok(null); },
      upsert(row) { window.__ESCRITURAS++; window.__ESCRITURAS_T[t] = (window.__ESCRITURAS_T[t] || 0) + 1; const L = DB[t] ??= []; const i = L.findIndex(r => r.id === row.id); const r = { id: row.id, data: JSON.parse(JSON.stringify(row.data)) }; if (i >= 0) L[i] = r; else L.push(r); return ok(null); },
      delete() { return { eq(k, v) { window.__ESCRITURAS++; DB[t] = (DB[t] || []).filter(r => r[k] !== v); return ok(null); } }; },
      then(res, rej) { return ok([]).then(res, rej); }
    };
    return q;
  }
  const client = {
    auth: {
      getSession: () => ok({ session: { user: { email: 'prueba@pumas.test' } } }),
      onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
      signOut: () => ok(null), signInWithOtp: () => ok(null), verifyOtp: () => ok(null)
    },
    rpc: (n) => n === 'yo' ? ok({ nombre: 'Prueba', zonas: window.__ZONAS || ['tesoreria', 'cuadrantes', 'inventario', 'admin'] }) : n === 'siguiente_numero' ? ok(1) : ok(true),
    from: query,
    channel: () => { const c = { on: () => c, subscribe: (cb) => { cb && cb('SUBSCRIBED'); return c; } }; return c; },
    storage: { from: (b) => ({ upload: (p) => { (window.__SUBIDOS ??= []).push(b + '/' + p); return ok({}); }, copy: (a, c) => { (window.__COPIADOS ??= []).push(b + '/' + a + ' -> ' + c); return ok({}); }, createSignedUrl: (p, t, o) => { window.__FIRMADO = { b, p, o }; console.log('FIRMADO ' + JSON.stringify({ b, p, o })); return ok({ signedUrl: 'about:blank' }); }, remove: (L) => { (window.__BORRADOS ??= []).push(...L.map((x) => b + '/' + x)); return ok(null); } }) },
    functions: { invoke: () => ok({ mensaje: 'ok' }) }
  };
  window.supabase = { createClient: () => client };
})();
