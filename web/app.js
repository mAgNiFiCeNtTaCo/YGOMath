/* YGOMath screens. Vanilla JS, no libraries.
   The page never does money maths: it converts what you type ("4.50" -> 450 cents, "8" % -> 800 bps),
   sends it to the API and shows what comes back. */
(function () {
  'use strict';

  var MOCK = /[?&]mock=1/.test(location.search);
  var TABS = ['home', 'inventory', 'plan', 'compare', 'surprise', 'party', 'live', 'pulls', 'history', 'settings', 'help'];
  var KEYS = TABS.filter(function (t) { return t !== 'party'; }).slice(0, 9);   // Alt + 1 to 9: the built-in screens, whatever a local add-on adds
  var S = {
    state: null, tab: null,
    plan: { batchId: null, formatId: null, form: null, result: null },
    live: { id: null, data: null, sig: '', posting: false, gen: 0, timer: null, ui: null },
    uid: 0
  };

  /* ---------- small helpers ---------- */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function clean(t) {
    if (t == null) return '';
    return String(t).replace(/\b(NaN|-?Infinity|undefined|null)\b/g, '—');
  }
  function el(tag, props) {
    var n = document.createElement(tag), i, k;
    props = props || {};
    for (k in props) {
      if (!Object.prototype.hasOwnProperty.call(props, k)) continue;
      var v = props[k];
      if (v == null || v === false) continue;
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = clean(v);
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), v);
      else if (k === 'value') n.value = v;
      else if (k === 'checked' || k === 'disabled' || k === 'hidden' || k === 'open') n[k] = !!v;
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (i = 2; i < arguments.length; i++) add(n, arguments[i]);
    if (tag === 'button' && props['aria-label'] && !props.title) n.title = props['aria-label'];
    return n;
  }
  function add(n, kid) {
    if (kid == null || kid === false) return;
    if (Array.isArray(kid)) { kid.forEach(function (x) { add(n, x); }); return; }
    n.appendChild(typeof kid === 'string' || typeof kid === 'number' ? document.createTextNode(clean(kid)) : kid);
  }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); return n; }
  function svg(tag, attrs) {
    var n = document.createElementNS('http://www.w3.org/2000/svg', tag), k;
    for (k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) n.setAttribute(k, attrs[k]);
    for (var i = 2; i < arguments.length; i++) if (arguments[i]) n.appendChild(arguments[i]);
    return n;
  }
  function store(key, val) {
    try {
      if (val === undefined) { var raw = localStorage.getItem('ygomath.' + key); return raw == null ? null : JSON.parse(raw); }
      localStorage.setItem('ygomath.' + key, JSON.stringify(val));
    } catch (e) { /* private mode: nothing is remembered, the app still works */ }
    return null;
  }

  /* ---------- numbers: show ---------- */
  function isNum(x) { return typeof x === 'number' && isFinite(x); }
  function trimZeros(s) { return s.indexOf('.') < 0 ? s : s.replace(/0+$/, '').replace(/\.$/, ''); }
  function money(c) {
    if (!isNum(c)) return '—';
    var n = Math.round(c), neg = n < 0;
    n = Math.abs(n);
    var r = n % 100;
    return (neg ? '-' : '') + '$' + Math.floor(n / 100).toLocaleString('en-US') + '.' + (r < 10 ? '0' : '') + r;
  }
  function moneyShort(c) {
    if (!isNum(c)) return '—';
    var d = Math.round(c / 100);
    return (d < 0 ? '-$' : '$') + Math.abs(d).toLocaleString('en-US');
  }
  function pct(bps) { return isNum(bps) ? trimZeros((bps / 100).toFixed(2)) + '%' : '—'; }
  function chance(p) {
    if (!isNum(p)) return '—';
    if (p <= 0) return '0%';
    if (p >= 1) return '100%';
    if (p < 0.01) return 'under 1%';
    if (p > 0.99) return 'over 99%';
    return Math.round(p * 100) + '%';
  }
  function num(x) {
    if (!isNum(x)) return '—';
    return Number.isInteger(x) ? x.toLocaleString('en-US') : trimZeros(x.toFixed(2));
  }
  function when(iso, withTime) {
    if (!iso) return '';
    var d = new Date(String(iso).length === 10 ? iso + 'T12:00:00' : iso);
    if (isNaN(d.getTime())) return clean(iso);
    var day = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
    if (!withTime) return day;
    return day + ' ' + ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
  }
  function clock(iso) {
    var d = new Date(iso);
    if (!iso || isNaN(d.getTime())) return '';
    return ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
  }

  /* ---------- numbers: read what was typed ---------- */
  function tidy(s) { return String(s == null ? '' : s).replace(/[\s,]/g, ''); }
  function parseMoney(s) {
    var t = tidy(s).replace(/^\$/, '').replace(/\$$/, '');
    if (t === '') return { empty: true };
    var m = /^(\d*)(?:\.(\d*))?$/.exec(t);
    if (!m || (m[1] === '' && !m[2])) return { msg: 'Type an amount in dollars, like 4.50' };
    if ((m[2] || '').length > 2) return { msg: 'Dollars and cents only, like 4.50' };
    var whole = m[1] === '' ? 0 : parseInt(m[1], 10);
    if (whole > 100000000) return { msg: 'That amount is too large.' };
    return { value: whole * 100 + parseInt(((m[2] || '') + '00').slice(0, 2), 10) };
  }
  function parsePercent(s) {
    var t = tidy(s).replace(/%$/, '');
    if (t === '') return { empty: true };
    var m = /^(\d*)(?:\.(\d*))?$/.exec(t);
    if (!m || (m[1] === '' && !m[2])) return { msg: 'Type a percent, like 8' };
    if ((m[2] || '').length > 2) return { msg: 'At most 2 decimals, like 2.90' };
    return { value: (m[1] === '' ? 0 : parseInt(m[1], 10)) * 100 + parseInt(((m[2] || '') + '00').slice(0, 2), 10) };
  }
  function parseChance(s) {
    var t = tidy(s).replace(/%$/, '');
    if (t === '') return { empty: true };
    if (!/^(\d+\.?\d*|\.\d+)$/.test(t)) return { msg: 'Type a percent, like 4.2' };
    var v = parseFloat(t);
    if (!isFinite(v) || v < 0 || v > 100) return { msg: 'Must be between 0 and 100.' };
    return { value: v / 100 };
  }
  function parseWhole(s) {
    var t = tidy(s);
    if (t === '') return { empty: true };
    if (!/^\d+$/.test(t)) return { msg: 'Type a whole number, like 24' };
    var v = parseInt(t, 10);
    if (v > 100000000) return { msg: 'That number is too large.' };
    return { value: v };
  }
  function parseDecimal(s) {
    var t = tidy(s);
    if (t === '') return { empty: true };
    if (!/^(\d+\.?\d*|\.\d+)$/.test(t)) return { msg: 'Type a number, like 1.5' };
    var v = parseFloat(t);
    return isFinite(v) ? { value: v } : { msg: 'Type a number, like 1.5' };
  }
  var TYPES = {
    cents: { parse: parseMoney, show: function (v) { return isNum(v) ? money(v).replace('$', '').replace(/,/g, '') : ''; }, pre: '$', mode: 'decimal', fmt: money },
    bps: { parse: parsePercent, show: function (v) { return isNum(v) ? trimZeros((v / 100).toFixed(2)) : ''; }, post: '%', mode: 'decimal', fmt: pct },
    prob: { parse: parseChance, show: function (v) { return isNum(v) ? trimZeros((v * 100).toFixed(4)) : ''; }, post: '%', mode: 'decimal', fmt: function (v) { return trimZeros((v * 100).toFixed(2)) + '%'; } },
    int: { parse: parseWhole, show: function (v) { return isNum(v) ? String(v) : ''; }, mode: 'numeric', fmt: num },
    float: { parse: parseDecimal, show: function (v) { return isNum(v) ? trimZeros(v.toFixed(4)) : ''; }, mode: 'decimal', fmt: num }
  };
  TYPES.number = TYPES.float;
  TYPES.decimal = TYPES.float;

  var CHOICE_WORDS = {
    auction: 'Auction', bin: 'Buy it now', refund: 'Refund the buyer', open_more: 'Open more product',
    random: 'Random', pick: 'Pick your number', keep: 'Keep the packs', cancel: 'Cancel the break',
    ultra_up: 'Ultra and up', secret_up: 'Secret and up', chase: 'Chase cards only',
    per_order: 'On every pack won', per_buyer: 'Once per buyer per show',
    box: 'Box', 'case': 'Case', pack: 'Loose packs', tin: 'Tin', other: 'Other'
  };
  function words(v) {
    if (Object.prototype.hasOwnProperty.call(CHOICE_WORDS, v)) return CHOICE_WORDS[v];
    var t = String(v).replace(/_/g, ' ');
    return t.charAt(0).toUpperCase() + t.slice(1);
  }

  /* ---------- API ---------- */
  function ApiError(msg, status, field) { this.message = msg; this.status = status; this.field = field || null; }
  function api(method, path, body) {
    if (MOCK) {
      return new Promise(function (resolve, reject) {
        setTimeout(function () {
          try { resolve(window.YGOMOCK.handle(method, path, body)); }
          catch (e) { reject(new ApiError(e.message || 'Mock error', e.mockStatus || 500)); }
        }, 30);
      });
    }
    var opt = { method: method, credentials: 'same-origin', headers: {} };
    if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
    return fetch(path, opt).then(function (res) {
      if (res.status === 401) { location.href = '/login'; throw new ApiError('Please enter the PIN again.', 401); }
      return res.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
        if (!res.ok) {
          throw new ApiError(data && typeof data.error === 'string' && data.error ? clean(data.error)
            : 'YGOMath on the PC had a problem (code ' + res.status + '). Nothing was changed.', res.status, data && typeof data.field === 'string' ? data.field : null);
        }
        return data || {};
      });
    }, function () {
      throw new ApiError('Can\'t reach YGOMath on the PC. Check that it is running and that this device is connected.', 0);
    });
  }
  function errText(e) {
    if (!e || !e.message || /Traceback|Error:|Exception:|<html/i.test(e.message)) return 'Something went wrong. Check your entries and try again.';
    return clean(e.message);
  }

  /* ---------- toast, sheet, tooltip ---------- */
  var toastTimer = null;
  function toast(text, bad) {
    var t = $('#toast');
    t.textContent = clean(text);
    t.className = 'toast' + (bad ? ' bad' : '');
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.hidden = true; }, bad ? 5000 : 2200);
  }
  function closeSheet() { var w = $('#sheet');
    if (w.hidden) return;
    w.hidden = true;
    clear(w);
    Array.from(document.body.children).forEach(function (n) { n.inert = false; });
    if (w.returnTo) w.returnTo.focus({ preventScroll: true }); }
  function openSheet(title, body, okLabel, onOk) {
    var w = clear($('#sheet')), err = el('p', { class: 'err', role: 'alert' });
    var ok = el('button', { class: 'btn primary big', type: 'button', text: okLabel, onclick: function () {
      err.textContent = '';
      var out = onOk(function (msg) { err.textContent = clean(msg); });
      if (out && out.then) { ok.disabled = true; out.then(closeSheet, function (e) { ok.disabled = false; err.textContent = errText(e); }); }
    } });
    w.appendChild(el('div', { class: 'sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': title },
      el('h3', { text: title }), body, err,
      el('div', { class: 'row2' }, el('button', { class: 'btn big', type: 'button', text: 'Cancel', onclick: closeSheet }), ok)));
    w.returnTo = document.activeElement;
    w.hidden = false;
    Array.from(document.body.children).forEach(function (n) { if (n !== w && n.id !== 'toast') n.inert = true; });
    $('input,button', w).focus();
    w.onclick = function (e) { if (e.target === w) closeSheet(); };
  }
  function showTip(text, x, y) {
    var t = $('#tip');
    t.textContent = clean(text);
    t.hidden = false;
    var w = t.offsetWidth, left = Math.max(8, Math.min(window.innerWidth - w - 8, x - w / 2));
    t.style.left = left + 'px';
    t.style.top = Math.max(8, y - t.offsetHeight - 12) + 'px';
  }
  function hideTip() { $('#tip').hidden = true; }

  /* ---------- form fields ---------- */
  // One field from a param spec {key,label,help,type,default,min,max,choices}. `raw` is what was typed last time.
  function makeField(p, raw, ctx) {
    var id = 'f' + (++S.uid), type = p.type || 'int', T = TYPES[type];
    var err = el('p', { class: 'err', id: id + 'e', role: 'alert' });
    var wrap = el('div', { class: 'field', 'data-key': p.key });
    var f = { key: p.key, node: wrap, spec: p };
    function fail(msg) { err.textContent = msg; wrap.classList.add('bad'); if (f.input) f.input.setAttribute('aria-invalid', 'true'); return { ok: false }; }
    function good() { err.textContent = ''; wrap.classList.remove('bad'); if (f.input) f.input.removeAttribute('aria-invalid'); }
    var help = p.help ? el('p', { class: 'help', text: p.help }) : null;

    if (type === 'bool') {
      var cb = el('input', { type: 'checkbox', id: id, checked: raw != null ? !!raw : !!p.default });
      add(wrap, [el('label', { class: 'check', 'for': id }, cb, el('span', { text: p.label })), help]);
      f.raw = function () { return cb.checked; };
      f.read = function () { return { ok: true, value: cb.checked }; };
      f.set = function (v) { cb.checked = !!v; };
      return f;
    }

    if (type === 'choice') {
      var choices = (p.choices || []).map(function (c) { return typeof c === 'object' && c ? { v: c.value != null ? c.value : c.id, t: c.label || words(c.value) } : { v: c, t: words(c) }; });
      var cur = raw != null && choices.some(function (c) { return c.v === raw; }) ? raw : p.default;
      if (cur == null && choices.length) cur = choices[0].v;
      var seg = el('div', { class: 'seg', role: 'group', 'aria-label': p.label });
      choices.forEach(function (c) {
        seg.appendChild(el('button', { type: 'button', text: c.t, 'aria-pressed': String(c.v === cur), onclick: function () {
          cur = c.v;
          Array.prototype.forEach.call(seg.children, function (b) { b.setAttribute('aria-pressed', String(b === this)); }, this);
          seg.dispatchEvent(new Event('change', { bubbles: true }));
        } }));
      });
      add(wrap, [el('span', { class: 'label', text: p.label }), seg, help]);
      f.raw = function () { return cur; };
      f.read = function () { return cur == null ? { ok: true, omit: true } : { ok: true, value: cur }; };
      return f;
    }

    if (type === 'mix') {
      var have = {};
      (Array.isArray(raw) ? raw : []).forEach(function (m) { if (m && m.batch_id != null) have[String(m.batch_id)] = m.packs; });
      var others = batches().filter(function (b) { return !ctx || String(b.id) !== String(ctx.batchId); });
      var rows = el('div', { class: 'mixrows' }), ins = [];
      others.forEach(function (b) {
        var inp = el('input', { type: 'text', inputmode: 'numeric', autocomplete: 'off', value: have[String(b.id)] != null ? String(have[String(b.id)]) : '', placeholder: '0',
          'aria-label': 'Packs of ' + b.name + ' per lot' });
        inp.addEventListener('input', good);
        ins.push({ id: b.id, input: inp });
        rows.appendChild(el('div', { class: 'mixrow' }, el('span', { text: b.name + ' (' + num(b.packs_left) + ' packs left)' }), inp));
      });
      if (!others.length) rows.appendChild(el('p', { class: 'help', text: 'You have no other batches to mix in.' }));
      add(wrap, [el('span', { class: 'label', text: p.label }), rows, help, err]);
      f.raw = function () {
        return ins.filter(function (x) { return x.input.value.trim() !== ''; }).map(function (x) { return { batch_id: x.id, packs: x.input.value.trim() }; });
      };
      f.read = function () {
        var out = [];
        for (var i = 0; i < ins.length; i++) {
          var t = ins[i].input.value.trim();
          if (t === '') continue;
          var r = parseWhole(t);
          if (r.msg) return fail(r.msg);
          if (r.value > 0) out.push({ batch_id: ins[i].id, packs: r.value });
        }
        good();
        return { ok: true, value: out };
      };
      return f;
    }

    if (type === 'list' || type === 'multi' || type === 'rarities' || Array.isArray(p.default) || p.key === 'hit_rarities') {
      var opts = (ctx && ctx.rarities && ctx.rarities.length ? ctx.rarities : (p.choices || [])).slice();
      var picked = Array.isArray(raw) ? raw : (Array.isArray(p.default) ? p.default : []);
      picked.forEach(function (x) { if (opts.indexOf(x) < 0) opts.push(x); });
      var box = el('div', { class: 'chips', role: 'group', 'aria-label': p.label });
      opts.forEach(function (o) {
        var c = el('input', { type: 'checkbox', checked: picked.indexOf(o) >= 0, value: o });
        box.appendChild(el('label', { class: 'chip' }, c, el('span', { text: o })));
      });
      if (!opts.length) box.appendChild(el('p', { class: 'help', text: 'No rarities are saved for this set. Type your own hit chance below.' }));
      add(wrap, [el('span', { class: 'label', text: p.label }), box, help, err]);
      f.raw = function () { return Array.prototype.filter.call(box.querySelectorAll('input'), function (c) { return c.checked; }).map(function (c) { return c.value; }); };
      f.read = function () { good(); return { ok: true, value: f.raw() }; };
      return f;
    }

    if (!T) T = TYPES.float;
    var startVal = raw != null ? String(raw) : T.show(p.default);
    var input = el('input', { id: id, type: 'text', inputmode: T.mode, autocomplete: 'off', value: startVal, 'aria-describedby': id + 'e',
      placeholder: p.placeholder || (p.default == null && type === 'cents' ? '0.00' : '') });
    input.addEventListener('focus', function () { try { input.select(); } catch (e) { /* older Safari */ } });
    input.addEventListener('input', good);
    add(wrap, [
      el('label', { 'for': id, text: p.label }),
      el('div', { class: 'inwrap' }, T.pre ? el('span', { class: 'adorn', text: T.pre }) : null, input, T.post ? el('span', { class: 'adorn', text: T.post }) : null),
      help, err
    ]);
    f.input = input;
    f.raw = function () { return input.value; };
    f.set = function (v) { input.value = T.show(v); good(); };
    f.read = function () {
      var r = T.parse(input.value);
      if (r.msg) return fail(r.msg);
      if (r.empty) {
        if (p.required || p.default != null) return fail(type === 'cents' ? 'Type an amount, like 4.50' : 'Type a number here.');
        good();
        return { ok: true, omit: true };
      }
      if (isNum(p.min) && r.value < p.min) return fail('Can\'t be less than ' + T.fmt(p.min) + '.');
      if (isNum(p.max) && r.value > p.max) return fail('Can\'t be more than ' + T.fmt(p.max) + '.');
      good();
      return { ok: true, value: r.value };
    };
    return f;
  }

  var EXTRA_KEYS = { giveaways: 1, giveaway_prize_cents: 1, giveaway_bundled_bps: 1, refund_bps: 1, promo_cents: 1 };
  function isPriceKey(k) { return /(low|typical|high)_cents$/.test(k); }

  // The whole form for one format. Remembers what was typed per format.
  function buildForm(format, ctx) {
    var saved = store('form.' + format.id) || {}, fields = [];
    var main = el('div', { class: 'fields' }), extra = el('div', { class: 'fields' });
    var onlyExtras = (format.params || []).every(function (p) { return EXTRA_KEYS[p.key]; });
    (format.params || []).forEach(function (p) {
      var spec = isPriceKey(p.key) && p.default == null ? Object.assign({}, p, { placeholder: 'starting guess', help: p.help || 'Leave empty to use the starting guess.' }) : p;
      var f = makeField(spec, Object.prototype.hasOwnProperty.call(saved, p.key) ? saved[p.key] : null, ctx);
      fields.push(f);
      (EXTRA_KEYS[p.key] && !onlyExtras ? extra : main).appendChild(f.node);
    });
    var node = el('div', { class: 'form' }, main,
      extra.children.length ? el('details', { class: 'more' }, el('summary', { text: 'Giveaways, refunds and promotion' }), extra) : null);
    function remember() {
      var o = {};
      fields.forEach(function (f) { o[f.key] = f.raw(); });
      store('form.' + format.id, o);
    }
    node.addEventListener('change', remember);
    return {
      node: node, fields: fields, remember: remember,
      read: function () {
        var params = {}, ok = true, firstBad = null;
        fields.forEach(function (f) {
          var r = f.read();
          if (!r.ok) { ok = false; firstBad = firstBad || f; }
          else if (!r.omit) params[f.key] = r.value;
        });
        // low <= typical <= high: say it at the field instead of waiting for the server
        var byKey = {};
        fields.forEach(function (f) { byKey[f.key] = f; });
        Object.keys(params).forEach(function (k) {
          if (!/typical_cents$/.test(k)) return;
          var lo = k.replace('typical', 'low'), hi = k.replace('typical', 'high');
          if (isNum(params[lo]) && params[lo] > params[k]) { ok = false; firstBad = firstBad || byKey[lo]; markBad(byKey[lo], 'Lowest can\'t be above the typical price.'); }
          if (isNum(params[hi]) && params[hi] < params[k]) { ok = false; firstBad = firstBad || byKey[hi]; markBad(byKey[hi], 'Highest can\'t be below the typical price.'); }
        });
        if (ok) remember();
        else if (firstBad) {
          var d = firstBad.node.closest('details');
          if (d) d.open = true;
          if (firstBad.input && node.isConnected) firstBad.input.focus();
        }
        return { ok: ok, params: params };
      }
    };
  }
  function markBad(f, msg) {
    if (!f) return;
    f.node.classList.add('bad');
    var e = $('.err', f.node);
    if (e) e.textContent = msg;
  }

  /* ---------- lookups ---------- */
  function batches() { return (S.state && S.state.batches) || []; }
  function formats() { return (S.state && S.state.formats) || []; }
  function sets() { return (S.state && S.state.sets) || []; }
  function batchById(id) { return batches().filter(function (b) { return String(b.id) === String(id); })[0] || null; }
  function formatById(id) { return formats().filter(function (f) { return f.id === id; })[0] || null; }
  function setByCode(code) { return sets().filter(function (s) { return s.code === code; })[0] || null; }
  function formatName(id) { var f = formatById(id); return f ? f.name : words(id || 'format'); }
  var rateCache = {};
  function loadRates(code, onError) {
    if (!code) return Promise.resolve([]);
    if (rateCache[code]) return Promise.resolve(rateCache[code]);
    var s = setByCode(code);
    if (s && Array.isArray(s.rarities)) { rateCache[code] = s.rarities; return Promise.resolve(s.rarities); }
    return api('GET', '/api/pullrates/' + encodeURIComponent(code)).then(function (d) {
      var list = (d && (d.rarities || (d.entry && d.entry.rarities))) || [];
      rateCache[code] = list;
      return list;
    }, function (e) { if (onError) { onError(e); return null; } return []; });
  }
  function same(a, b, tol) { return (a == null && b == null) || (isNum(a) && isNum(b) && Math.abs(a - b) <= tol); }
  function rarityNames(list) { return list.map(function (r) { return r.rarity; }).filter(Boolean); }

  function batchPicker(current, onPick) {
    var sel = el('select', { class: 'bigsel', 'aria-label': 'Batch', onchange: function () { onPick(sel.value); } });
    batches().forEach(function (b) {
      sel.appendChild(el('option', { value: String(b.id), text: b.name + ' (' + num(b.packs_left) + ' left)' }));
    });
    if (current != null) sel.value = String(current);
    return sel;
  }
  function noBatches(what) {
    return el('div', { class: 'card empty' },
      el('p', { text: 'Add what you bought first. ' + what }),
      el('a', { class: 'btn primary', href: '#inventory', text: 'Go to Inventory' }));
  }
  function batchLine(b) {
    return 'Cost per pack ' + money(b.cost_per_pack_cents) + ' · ' + num(b.packs_left) + ' of ' + num(b.packs) + ' packs left';
  }

  /* ---------- the profit-spread chart ---------- */
  function histogram(sim) {
    var bins = (sim && Array.isArray(sim.histogram) ? sim.histogram : []).filter(function (b) {
      return b && isNum(b.from_cents) && isNum(b.to_cents) && isNum(b.count) && b.to_cents > b.from_cents;
    });
    var box = el('div', { class: 'chart' });
    if (!bins.length) { box.appendChild(el('p', { class: 'muted', text: 'No chart for this result.' })); return box; }
    var W = 360, H = 176, L = 10, R = 350, TOP = 22, BASE = 132;
    var lo = bins[0].from_cents, hi = bins[bins.length - 1].to_cents, span = hi - lo;
    var maxC = Math.max.apply(null, bins.map(function (b) { return b.count; })) || 1;
    var total = isNum(sim.runs) && sim.runs > 0 ? sim.runs : bins.reduce(function (a, b) { return a + b.count; }, 0) || 1;
    function X(c) { return L + (c - lo) / span * (R - L); }
    function bar(x0, x1, h, cls, roundL, roundR) {
      var w = x1 - x0;
      if (w < 0.6 || h <= 0) return null;
      var r = Math.min(4, w / 2, h), y = BASE - h, rl = roundL ? r : 0, rr = roundR ? r : 0;
      return svg('path', { 'class': cls, d: 'M' + x0 + ',' + BASE + 'V' + (y + rl) + (rl ? 'Q' + x0 + ',' + y + ' ' + (x0 + rl) + ',' + y : '') +
        'H' + (x1 - rr) + (rr ? 'Q' + x1 + ',' + y + ' ' + x1 + ',' + (y + rr) : '') + 'V' + BASE + 'Z' });
    }
    var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img',
      'aria-label': 'Bar chart of profit across ' + num(total) + ' simulated shows. The table below has the numbers.' });
    root.appendChild(svg('line', { 'class': 'c-base', x1: L, x2: R, y1: BASE + 0.5, y2: BASE + 0.5 }));
    var tallest = null;
    bins.forEach(function (b) {
      var x0 = X(b.from_cents) + 1, x1 = X(b.to_cents) - 1, h = b.count / maxC * (BASE - TOP);
      if (b.count > 0 && h < 2) h = 2;
      var g = svg('g', { tabindex: '0', 'class': 'c-bin' });
      var label = 'Profit between ' + money(b.from_cents) + ' and ' + money(b.to_cents) + ': ' + num(b.count) + ' of ' + num(total) + ' shows';
      g.setAttribute('aria-label', label);
      var parts;
      if (b.from_cents < 0 && b.to_cents > 0) {
        var xz = X(0);
        parts = [bar(x0, Math.max(x0, xz - 0.5), h, 'c-loss', true, false), bar(Math.min(x1, xz + 0.5), x1, h, 'c-gain', false, true)];
      } else {
        parts = [bar(x0, x1, h, b.to_cents <= 0 ? 'c-loss' : 'c-gain', true, true)];
      }
      parts.forEach(function (p) { if (p) g.appendChild(p); });
      g.appendChild(svg('rect', { 'class': 'c-hit', x: X(b.from_cents), y: TOP - 14, width: X(b.to_cents) - X(b.from_cents), height: BASE - TOP + 30 }));
      function show() {
        var r = g.getBoundingClientRect();
        showTip(label, r.left + r.width / 2, r.top + (BASE - TOP + 14 - h) / (BASE - TOP + 30) * r.height);
      }
      g.addEventListener('pointerenter', show);
      g.addEventListener('focus', show);
      g.addEventListener('click', show);
      g.addEventListener('pointerleave', hideTip);
      g.addEventListener('blur', hideTip);
      root.appendChild(g);
      if (!tallest || b.count > tallest.b.count) tallest = { b: b, x: (x0 + x1) / 2, y: BASE - h };
    });
    if (tallest) {
      var share = tallest.b.count / total;
      var tx = Math.max(L + 44, Math.min(R - 44, tallest.x));
      root.appendChild(svg('text', { 'class': 'c-label', x: tx, y: Math.max(11, tallest.y - 6), 'text-anchor': 'middle' }))
        .textContent = 'most common: ' + chance(share) + ' of shows';
    }
    var zeroIn = lo < 0 && hi > 0, xz0 = zeroIn ? X(0) : null;
    if (zeroIn) {
      root.appendChild(svg('line', { 'class': 'c-zero', x1: xz0, x2: xz0, y1: TOP - 4, y2: BASE + 6 }));
      root.appendChild(svg('text', { 'class': 'c-axis c-strong', x: Math.max(L + 12, Math.min(R - 12, xz0)), y: BASE + 20, 'text-anchor': 'middle' })).textContent = '$0';
    }
    if (!zeroIn || xz0 - L > 48) root.appendChild(svg('text', { 'class': 'c-axis', x: L, y: BASE + 20, 'text-anchor': 'start' })).textContent = moneyShort(lo);
    if (!zeroIn || R - xz0 > 48) root.appendChild(svg('text', { 'class': 'c-axis', x: R, y: BASE + 20, 'text-anchor': 'end' })).textContent = moneyShort(hi);
    root.appendChild(svg('text', { 'class': 'c-axis', x: (L + R) / 2, y: H - 4, 'text-anchor': 'middle' })).textContent = 'profit from one show';
    box.appendChild(root);
    var anyLoss = bins.some(function (b) { return b.from_cents < 0 && b.count > 0; }), anyGain = bins.some(function (b) { return b.to_cents > 0 && b.count > 0; });
    box.appendChild(el('div', { class: 'legend' },
      el('span', {}, el('i', { class: 'sw loss' }), 'Shows that lose money' + (anyLoss ? '' : ' (none)')),
      el('span', {}, el('i', { class: 'sw gain' }), 'Shows that make money' + (anyGain ? '' : ' (none)'))));
    var tbody = el('tbody');
    bins.forEach(function (b) {
      tbody.appendChild(el('tr', {}, el('td', { text: money(b.from_cents) + ' to ' + money(b.to_cents) }), el('td', { class: 'n', text: num(b.count) })));
    });
    box.appendChild(el('details', { class: 'more' }, el('summary', { text: 'Show the chart as a table' }),
      el('table', { class: 'tbl' }, el('thead', {}, el('tr', {}, el('th', { text: 'Profit' }), el('th', { class: 'n', text: 'Shows' }))), tbody)));
    return box;
  }

  /* ---------- result card ---------- */
  var STAT_LABELS = {
    avg_packs_per_run: 'Average packs opened per run', p_first_pack_hit: 'Runs that hit on the first pack',
    p_run_over_2x_avg: 'Runs that take over twice the average', p_run_over_3x_avg: 'Runs that take over 3 times the average',
    p95_packs_per_run: 'A long run (1 in 20 are longer), packs', p_out_of_stock: 'Chance you run out before a hit',
    out_of_stock_cost_cents: 'What running out costs, on average', runs_completed_mean: 'Runs finished per show, on average',
    multi_hit_packs_mean: 'Packs with 2 or more hits per show', avg_packs_per_chase: 'Packs a typical chase buys',
    shipments_mean: 'Shipments per show, on average', kept_packs: 'Packs kept', unsold_packs_mean: 'Packs left unsold, on average',
    expected_packs_to_hit: 'Packs until a hit, on average', per_pack_chance: 'Chance a pack has a hit',
    boxes: 'Boxes for sale', packs_per_box: 'Packs per box', boxes_sold_mean: 'Boxes sold per show, on average',
    packs_opened: 'Packs opened', cases_opened: 'Cases opened', singles_sold_mean: 'Singles sold per show, on average',
    singles_unsold_mean: 'Singles left unsold, on average', bulk_cards_mean: 'Cards to bulk, on average',
    single_market_value_mean_cents: 'Market value of the cards you list, on average'
  };
  // Break-even as a price, or (selling singles) as the share of market the cards must sell for
  function beRow(be, short) {
    if (be.unit === 'share of market') return tr('Break-even sale price (share of market)', isNum(be.market_share_bps) ? pct(be.market_share_bps) : 'none found');
    return tr((short ? 'Break-even' : 'Break-even price') + (be.unit ? ' ' + be.unit : ''), isNum(be.price_cents) ? money(be.price_cents) : 'none found');
  }
  function statValue(k, v) {
    if (typeof v === 'string') return clean(v);
    if (typeof v === 'boolean') return v ? 'Yes' : 'No';
    if (!isNum(v)) return '—';
    if (/_cents$/.test(k)) return money(v);
    if (/_bps$/.test(k)) return pct(v);
    if (/^p_/.test(k) || /chance$/.test(k)) return chance(v);
    return num(v);
  }
  function profitClass(c) { return !isNum(c) ? '' : c < 0 ? 'neg' : 'pos'; }
  function profitWords(c) { return !isNum(c) ? '—' : c < 0 ? money(c) + ' (a\u00a0loss)' : money(c); }
  function tr(label, value, cls) { return el('tr', { class: cls || '' }, el('th', { scope: 'row', text: label }), el('td', { class: 'n', text: value })); }

  // The two big numbers on a result. A giveaways-only plan has no sales, so it shows a cost, not a "loss".
  function heroes(r) {
    var ex = r.expected || {}, sim = r.sim || {}, costs = ex.costs || {};
    if (r.format === 'giveaway_plan' && isNum(costs.total_cents)) {
      return el('div', { class: 'heroes' },
        el('div', { class: 'hero' }, el('span', { class: 'k', text: 'Expected cost' }), el('span', { class: 'v', text: money(costs.total_cents) })),
        el('div', { class: 'hero' }, el('span', { class: 'k', text: 'Sales' }), el('span', { class: 'v small', text: 'None: cost only' })));
    }
    return el('div', { class: 'heroes' },
      el('div', { class: 'hero' }, el('span', { class: 'k', text: 'Expected profit' }),
        el('span', { class: 'v ' + profitClass(ex.net_profit_cents), text: profitWords(ex.net_profit_cents) })),
      el('div', { class: 'hero' }, el('span', { class: 'k', text: 'Chance of a loss' }),
        el('span', { class: 'v', text: chance(sim.p_loss) })));
  }

  function resultCard(r) {
    var card = el('div', { class: 'card result' });
    if (!r || r.allowed === false) {
      card.appendChild(el('p', { text: (r && r.summary) || 'This format is not allowed on Whatnot, so there is no calculator for it.' }));
      return card;
    }
    var ex = r.expected || {}, sim = r.sim || {}, fees = ex.fees || {}, costs = ex.costs || {}, be = r.break_even || {};
    var runs = isNum(sim.runs) ? num(sim.runs) : '10,000';
    var forecast = el('div', { class: 'forecast' }), breakdown = el('div', { class: 'breakdown' });
    add(card, [el('h3', { text: formatName(r.format) + ' estimate' }), el('div', { class: 'result-grid' }, forecast, breakdown)]);
    if (r.summary) forecast.appendChild(el('p', { class: 'summary', text: r.summary }));
    forecast.appendChild(heroes(r));
    forecast.appendChild(el('div', { class: 'range' },
      el('div', {}, el('span', { class: 'k', text: 'Bad show' }), el('span', { class: 'v ' + profitClass(sim.p10_cents), text: money(sim.p10_cents) }), el('span', { class: 'h', text: '1 in 10 are worse' })),
      el('div', {}, el('span', { class: 'k', text: 'Typical show' }), el('span', { class: 'v ' + profitClass(sim.p50_cents), text: money(sim.p50_cents) }), el('span', { class: 'h', text: 'half are better' })),
      el('div', {}, el('span', { class: 'k', text: 'Good show' }), el('span', { class: 'v ' + profitClass(sim.p90_cents), text: money(sim.p90_cents) }), el('span', { class: 'h', text: '1 in 10 are better' }))));
    forecast.appendChild(el('h4', { text: 'How profit is spread' }));
    forecast.appendChild(histogram(sim));

    var t = el('table', { class: 'tbl money' }), tb = el('tbody');
    t.appendChild(tb);
    tb.appendChild(tr('Money in (sales)', money(ex.money_in_cents), 'head'));
    tb.appendChild(tr('Whatnot fees', money(fees.total_cents), 'head'));
    tb.appendChild(tr('Commission', money(fees.commission_cents), 'subrow'));
    tb.appendChild(tr('Payment processing', money(fees.processing_cents), 'subrow'));
    tb.appendChild(tr('Sales tax on the processing fee', money(fees.fee_tax_cents), 'subrow'));
    tb.appendChild(tr('Your costs', money(costs.total_cents), 'head'));
    [['product_cents', 'Product (packs used)'], ['shipping_cents', 'Shipping you pay'], ['supplies_cents', 'Supplies'],
      ['giveaways_cents', 'Giveaways'], ['promo_cents', 'Promotion'], ['refunds_cents', 'Refunds']].forEach(function (c) {
      if (c[0] === 'product_cents' || (isNum(costs[c[0]]) && costs[c[0]] !== 0)) tb.appendChild(tr(c[1], money(costs[c[0]]), 'subrow'));
    });
    tb.appendChild(tr('Net profit', profitWords(ex.net_profit_cents), 'head total'));
    tb.appendChild(tr('Profit per pack' + (isNum(ex.packs_used) ? ' (' + num(ex.packs_used) + ' packs used)' : ''), money(ex.profit_per_pack_cents)));
    tb.appendChild(tr('Margin (profit as a share of sales)', pct(ex.margin_bps)));
    var breakEven = beRow(be);
    breakEven.classList.add('break-even');
    tb.appendChild(breakEven);
    breakdown.appendChild(el('h4', { text: 'Where the money goes (average show)' }));
    breakdown.appendChild(t);
    if (be.note) breakdown.appendChild(el('p', { class: 'help', text: 'Break-even: ' + be.note }));
    if (isNum(ex.kept_value_cents) && ex.kept_value_cents !== 0) breakdown.appendChild(el('p', { class: 'help', text: 'Cards you keep are counted at ' + money(ex.kept_value_cents) + '.' }));

    var warns = Array.isArray(r.warnings) ? r.warnings.filter(Boolean) : [];
    if (warns.length) {
      var ul = el('ul', { class: 'warns' });
      warns.forEach(function (w) { ul.appendChild(el('li', {}, el('b', { text: 'Heads up: ' }), String(w))); });
      card.appendChild(ul);
    }
    var stats = r.stats && typeof r.stats === 'object' ? r.stats : {}, keys = Object.keys(stats).filter(function (k) { return stats[k] != null && typeof stats[k] !== 'object'; });
    if (keys.length) {
      var st = el('table', { class: 'tbl' }), sb = el('tbody');
      st.appendChild(sb);
      keys.forEach(function (k) { sb.appendChild(tr(STAT_LABELS[k] || (/^pulled: /.test(k) ? 'Pulled per show, average: ' + k.slice(8) : null) || words(k.replace(/_cents$|_bps$|_mean$/, '').replace(/^p_/, 'chance of ')), statValue(k, stats[k]))); });
      card.appendChild(el('h4', { text: 'More about this format' }));
      card.appendChild(st);
    }
    card.appendChild(el('p', { class: 'est', text: 'Estimate from ' + runs + ' simulated shows. Real shows vary, and nothing here is a promise.' }));
    return card;
  }

  /* ---------- card art (pictures saved on the PC by the server from YGOPRODeck) ---------- */
  var ART = {};   // set code -> { st: last answer, wait: [callbacks], polls: n }
  function rarityClass(r) {
    r = String(r || '').toLowerCase();
    if (/starlight/.test(r)) return 'r-starlight';
    if (/quarter century|platinum|ghost|collector|prismatic/.test(r)) return 'r-qcsr';
    if (/secret/.test(r)) return 'r-secret';
    if (/ultra|ultimate/.test(r)) return 'r-ultra';
    if (/super/.test(r)) return 'r-super';
    return '';
  }
  function shortRarity(r) {
    var t = String(r || '');
    var map = [[/starlight/i, 'STARLIGHT'], [/quarter century/i, 'QCSR'], [/platinum/i, 'PLAT'], [/ghost/i, 'GHOST'], [/collector/i, 'CR'],
      [/prismatic/i, 'PRISM'], [/ultimate/i, 'ULTIMATE'], [/secret/i, 'SECRET'], [/ultra/i, 'ULTRA'], [/super/i, 'SUPER']];
    for (var i = 0; i < map.length; i++) if (map[i][0].test(t)) return map[i][1];
    return t.toUpperCase().slice(0, 9);
  }
  function safeArt(u) { return typeof u === 'string' && /^\/art\/[A-Za-z0-9-]+\.jpg$/.test(u) ? u : null; }
  // Calls back with the art answer for a set now and again when a download in progress finishes. Never throws.
  function loadArt(code, cb) {
    if (!code || MOCK) { cb(null); return; }
    var a = ART[code];
    if (a && a.st && a.st.state !== 'fetching') { cb(a.st); return; }
    if (!a) a = ART[code] = { st: null, wait: [], polls: 0, busy: false };
    if (a.st) cb(a.st);
    a.wait.push(cb);
    if (a.busy) return;
    a.busy = true;
    (function ask() {
      api('GET', '/api/art/' + encodeURIComponent(code)).then(function (st) {
        a.st = st || null;
        var again = st && st.state === 'fetching' && ++a.polls < 40;
        var w = again ? a.wait.slice() : a.wait.splice(0);
        w.forEach(function (f) { try { f(a.st); } catch (e) { /* a screen that went away */ } });
        if (again) setTimeout(ask, 2500); else a.busy = false;
      }, function () { a.busy = false; var w = a.wait.splice(0); w.forEach(function (f) { try { f(a.st); } catch (e) { /* ignore */ } }); });
    })();
  }
  function artCards(st) { return st && Array.isArray(st.cards) ? st.cards.filter(function (c) { return c && safeArt(c.img); }) : []; }
  function miniCard(c, big) {
    return el('div', { class: 'mini-card ' + rarityClass(c.rarity) + (big ? ' big' : ''), title: c.name + (c.rarity ? ' · ' + c.rarity : '') },
      el('img', { class: 'art', src: safeArt(c.img), alt: c.name || 'Card art', decoding: 'async' }),
      el('span', { class: 'nm', text: c.name || '' }),
      c.rarity ? el('span', { class: 'rr', text: shortRarity(c.rarity) }) : null,
      isNum(c.market_cents) ? el('span', { class: 'pr', text: moneyShort(c.market_cents) }) : null);
  }
  function chaseStrip(st, big) {
    var row = el('div', { class: 'chase', role: 'list', 'aria-label': 'Chase cards' });
    artCards(st).forEach(function (c) { var m = miniCard(c, big); m.setAttribute('role', 'listitem'); row.appendChild(m); });
    return row;
  }
  // Decorative artwork only. Never put a different set's cards in a product list or a pull.
  function mural(host, cards) {
    var art = el('div', { class: 'mural', 'aria-hidden': 'true' });
    host.prepend(art);
    function paint(list, fallback) {
      if (!art.parentNode) return;
      if (!list.length) {
        clear(art);
        if (fallback) fallback();
        return;
      }
      var card = list[0];
      var image = el('img', { alt: '', decoding: 'async', onerror: function () {
        if (art.firstChild === image) paint(list.slice(1), fallback);
      } });
      art.replaceChildren(image);
      image.src = card.img;
    }
    paint(cards, function () {
      loadArt('MAMO', function (st) {
        var pool = artCards(st);
        // Dark Magician, the Pharaoh's Servant. The local cache can be re-ranked by market price.
        pool.sort(function (a, b) { return Number(b.id === 88570003) - Number(a.id === 88570003); });
        if (!pool.length) {
          Object.keys(ART).some(function (code) {
            pool = artCards(ART[code].st);
            return pool.length > 0;
          });
        }
        paint(pool);
      });
    });
  }
  function artHead(code) {
    var head = el('div', { class: 'art-head' });
    loadArt(code, function (st) {
      var img = safeArt(st && st.set_image), cards = artCards(st);
      clear(head);
      head.style.backgroundImage = img ? 'url("' + img + '")' : '';
      if (cards.length) head.appendChild(chaseStrip(st));
      if (!img && !cards.length) mural(head, []);
    });
    return head;
  }
  // The hit burst on the Live screen: a chase card of that rarity (or any) flips in and fades. Never blocks a tap.
  function hitFx(rarity, code) {
    var fx = $('#fx');
    if (!fx || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var st = code && ART[code] ? ART[code].st : null, all = artCards(st);
    var same = all.filter(function (c) { return rarityClass(c.rarity) && rarityClass(c.rarity) === rarityClass(rarity); });
    var pool = same.length ? same : all, c = pool.length ? pool[Math.floor(Math.random() * pool.length)] : null;
    var card = c
      ? el('div', { class: 'fx-card ' + rarityClass(rarity) }, el('img', { src: safeArt(c.img), alt: '' }), el('span', { class: 'nm', text: c.name }))
      : el('div', { class: 'fx-card noart ' + rarityClass(rarity) }, el('span', { class: 'nm', text: rarity || 'Hit' }));
    clear(fx).appendChild(el('div', { class: 'burst' }));
    fx.appendChild(el('div', { class: 'fx-wrap' }, el('div', { class: 'fx-title', text: 'Hit!' }), card,
      c ? el('div', { class: 'fx-sub', text: rarity }) : null));
    fx.hidden = false;
    clearTimeout(hitFx.t);
    hitFx.t = setTimeout(function () { fx.hidden = true; clear(fx); }, 1650);
    try { if (navigator.vibrate) navigator.vibrate(40); } catch (e) { /* not on iPhone */ }
  }

  /* Navigation and quick jump use the same destinations on both devices. */
  var pages = {
    home: ['Home', 'M3 10 12 3 21 10V21H15V14H9V21H3Z'],
    inventory: ['Inventory', 'M3 7 12 3 21 7V17L12 21 3 17Z M3 7 12 11 21 7 M12 11V21 M7.5 5 16.5 9'],
    plan: ['Plan a rip', 'M5 3H19V21H5Z M9 8H15 M9 12H15 M9 16H12'],
    compare: ['Compare', 'M3 21H21 M5 17V10H8V17 M11 17V4H14V17 M17 17V8H20V17'],
    surprise: ['Surprise Sets', 'M3 10H21V6H3Z M5 10V21H19V10 M12 6V21 M12 6C4 7 5 0 9 2Q11 3 12 6C20 7 19 0 15 2Q13 3 12 6'],
    party: ['Party Purchase', 'M4 21 9 8 17 16Z M9 8 6.5 14.5 M14 3V6 M12.5 4.5H15.5 M19 8V10 M18 9H20 M18 3 16 5 M21 13 19 14'],
    live: ['Live show', 'M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M7 7Q2 12 7 17 M17 7Q22 12 17 17 M4 4Q-3 12 4 20 M20 4Q27 12 20 20'],
    pulls: ['Pulls', 'M8 3H21V19H8Z M4 6V22H17 M14.5 6 16 9.5 19 11 16 12.5 14.5 16 13 12.5 10 11 13 9.5Z'],
    history: ['History', 'M3 11A9 9 0 1 1 4.5 17 M3 5V11H9 M12 7V12L16 14'],
    settings: ['Settings', 'M3 6H7M11 6H21 M3 12H14M18 12H21 M3 18H7M11 18H21 M7 4H11V8H7Z M14 10H18V14H14Z M7 16H11V20H7Z'],
    help: ['Help', 'M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0 M9 9a3 3 0 1 1 4 2.8Q12 12 12 14 M12 17V17.3']
  };
  var symbols = {
    more: 'M3 6H21 M3 12H21 M3 18H21', plus: 'M4 12H20 M12 4V20',
    arrow: 'M4 12H20 M13 5 20 12 13 19', close: 'M6 6 18 18 M6 18 18 6',
    search: 'M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0 M15 15 21 21'
  };
  function icon(name) {
    return svg('svg', { viewBox: '0 0 24 24', class: 'glyph', 'aria-hidden': 'true' },
      svg('path', { d: symbols[name] || pages[name][1] }));
  }
  function action(label, name, fn, cls) {
    return el('button', { type: 'button', class: cls || 'btn', onclick: fn }, name && icon(name), el('span', { text: label }));
  }
  function to(tab, label, cls) {
    return el('a', { href: '#' + tab, class: cls || 'btn' }, icon(tab), el('span', { text: label || pages[tab][0] }));
  }
  function focusOn(node) {
    if (!node) return;
    var section = node.closest('details');
    if (section) section.open = true;
    if (node.tabIndex < 0) node.tabIndex = -1;
    node.focus({ preventScroll: true });
    node.scrollIntoView({ block: 'start' });
  }
  // Some jump targets, such as a past show, arrive after the screen opens.
  var destination = null;
  function jumpTo(tab, selector) {
    destination = selector ? { tab: tab, selector: selector } : null;
    go(tab);
  }
  function reach(tab) {
    var dest = destination;
    destination = null;
    if (!dest || dest.tab !== tab) return;
    var panel = $('#tab-' + tab);
    function find() {
      if (S.tab !== tab) return true;
      var node = $(dest.selector, panel);
      if (!node) return false;
      if (node.matches('button.fmt')) { node.click(); return true; }
      if (dest.selector === '#add-batch') node.click();
      focusOn(dest.selector === '#add-batch' ? $('#bset') : node);
      return true;
    }
    if (find()) return;
    var observer = new MutationObserver(function () { if (find()) observer.disconnect(); });
    observer.observe(panel, { childList: true, subtree: true });
    setTimeout(function () { observer.disconnect(); }, 5000);
  }
  function planBatch(b) {
    S.plan.batchId = b.id;
    store('plan.batch', b.id);
    go('plan');
  }
  var tools = [
    ['Add a batch', 'inventory', '#add-batch'], ['Find a format', 'compare', '#tab-compare > .suggest'],
    ['Hold or sell?', 'compare', '.hold'], ['Update prices', 'settings', '#price-set'],
    ['Type a price yourself', 'settings', '#market summary'], ['Compare pulls with cost', 'pulls', '.totals'],
    ['Add bulk or a custom card', 'pulls', '.pulls-add summary'], ['Sold cards', 'pulls', '.sold-list'],
    ['How the total is worked out', 'pulls', '.holdings details.more summary'],
    ['Pull rates', 'settings', '#odds'], ['Phone setup', 'settings', '#phone-setup'],
    ['Whatnot fees', 'settings', '#fees'], ['Find a card', 'pulls', '.pulls-add'],
    ['Add to a Surprise Set', 'surprise', '#set-add'], ['Build from a starting price', 'surprise', '#set-build'],
    ['Plan a Party Purchase', 'party', '#party-items'], ['Suggest party rewards', 'party', '#party-idea'],
    ['Session details and CSV', 'history'], ['Giveaways and refunds', 'live']
  ];
  function dialog(title, done) {
    var d = $('#palette');
    clear(d);
    var x = el('button', { type: 'button', title: 'Close', 'aria-label': 'Close', class: 'dismiss', onclick: function () { d.close(); } }, icon('close'));
    add(d, el('div', { class: 'dialog-head' }, el('h2', { id: 'palette-title', text: title }), x));
    d.onclose = done || null;
    d.onclick = function (e) {
      var r = d.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) {
        if (e.target === d) d.close();
      }
    };
    d.onkeydown = null;
    return d;
  }
  function openJump(menu) {
    var d = dialog(menu ? 'All screens' : 'Find a tool or batch');
    var input = el('input', { type: 'search', placeholder: 'Search screens, tools and batches', 'aria-label': 'Search' });
    var list = el('div', { class: 'jump-list' });
    function draw() {
      clear(list);
      var term = input.value.trim().toLowerCase();
      function item(name, tab, fn, note) {
        if ((name + ' ' + pages[tab][0] + ' ' + (note || '')).toLowerCase().indexOf(term) < 0) return;
        var row = action(name, tab, function () { d.close(); fn(); }, 'jump-row');
        if (note) add(row, el('small', { text: note }));
        list.appendChild(row);
      }
      TABS.forEach(function (key) { item(pages[key][0], key, function () { go(key); }); });
      tools.forEach(function (t) { item(t[0], t[1], function () { jumpTo(t[1], t[2]); }, pages[t[1]][0]); });
      formats().filter(function (f) { return f.allowed !== false; }).forEach(function (f, i) {
        item(f.name, 'plan', function () { jumpTo('plan', 'button.fmt:nth-child(' + (i + 1) + ')'); }, 'Plan a rip');
      });
      batches().forEach(function (b) { item(b.name, 'inventory', function () { planBatch(b); }, (b.set_code || '') + ' · Plan'); });
      if (!list.children.length) add(list, el('p', { class: 'muted pad', text: 'No matches. Try a set code or a shorter name.' }));
    }
    add(d, [input, list]);
    input.oninput = draw;
    d.onkeydown = function (e) {
      var rows = Array.from(list.children), at = rows.indexOf(document.activeElement);
      if (e.key === 'Enter' && e.target === input && $('button', list)) { e.preventDefault(); $('button', list).click(); }
      if (/^Arrow(Up|Down)$/.test(e.key)) {
        e.preventDefault();
        (rows[at + (e.key === 'ArrowDown' ? 1 : -1)] || input).focus();
      }
    };
    draw();
    d.showModal();
    if (!menu) input.focus();
  }
  function setupNav() {
    var nav = $('#tabs'), phone = { home: 'Home', plan: 'Plan', live: 'Live', pulls: 'Pulls' };
    var groups = { inventory: 'Prepare', live: 'On stream', history: 'Review' };
    TABS.forEach(function (name) {
      if (groups[name]) add(nav, el('small', { text: groups[name] }));
      var a = to(name, null, phone[name] ? 'dock' : 'wide');
      a.dataset.tab = name;
      if (phone[name]) add(a, el('span', { class: 'short', text: phone[name] }));
      nav.appendChild(a);
    });
    add(nav, action('More', 'more', function () { openJump(true); }, 'more-nav'));
    $('#jump').prepend(icon('search'));
    $('#jump').onclick = function () { openJump(false); };
    $('#guide').prepend(icon('help'));
    $('.skip').onclick = function (e) { e.preventDefault(); $('#main').focus(); };
    document.addEventListener('keydown', function (e) {
      if (e.defaultPrevented || e.isComposing || e.repeat || !$('#sheet').hidden || $('#palette').open) return;
      var editing = e.target.matches('input,select,textarea,[contenteditable]');
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openJump(false); }
      else if (e.ctrlKey && e.key === 'Enter' && S.tab === 'plan' && $('#calculate')) { e.preventDefault(); $('#calculate').click(); }
      else if (!editing && e.altKey && /^[1-9]$/.test(e.key)) { e.preventDefault(); go(KEYS[+e.key - 1]); }
      else if (!editing && e.key === '?') { e.preventDefault(); go('help'); }
    });
    function pauseEffects() { document.body.classList.toggle('paused', document.hidden); }
    pauseEffects();
    document.addEventListener('visibilitychange', pauseEffects);
    document.addEventListener('error', function (e) {
      if (!(e.target instanceof HTMLImageElement)) return;
      e.target.classList.add('missing-art');
      var foil = e.target.closest('.foil');
      if (foil) foil.remove();
      if (e.target.closest('.thumb')) e.target.remove();
    }, true);
  }

  var steps = [
    ['Record your purchase', 'Add the boxes, packs or tins in Inventory. Include tax and shipping so you can see what each pack cost.'],
    ['Check the risk', 'Choose a batch and a format in Plan a rip. Press Work it out to see your expected profit, break-even price and chance of a loss. Compare shows other ways to sell the same batch.'],
    ['Track your show', 'Start a session from a plan. In Live, log each sale and hit as it happens. Undo reverses the last entry. End the session to review your results in History.']
  ];
  function tour() {
    var d = dialog('Welcome to YGOMath', function () { store('tourSeen', true); });
    var panel = el('div', { class: 'tour', 'aria-live': 'polite' });
    function page(i) {
      clear(panel);
      add(panel, [icon(['inventory', 'plan', 'live'][i]), el('small', { class: 'eyebrow', text: 'Step ' + (i + 1) + ' of 3' }),
        el('h3', { text: steps[i][0] }), el('p', { text: steps[i][1] }),
        el('div', { class: 'row' }, action('Skip tour', null, function () { d.close(); }),
          i > 0 ? action('Back', null, function () { page(i - 1); }) : null,
          action(i === 2 ? 'Done' : 'Next', null, function () { if (i === 2) d.close(); else page(i + 1); }, 'btn primary'))]);
      if (d.open) $('.primary', panel).focus();
    }
    add(d, panel); page(0); d.showModal();
  }
  function renderHelp() {
    var root = clear($('#tab-help'));
    add(root, [el('h2', { text: 'Help' }), el('p', { class: 'lead', text: 'Plan a Yu-Gi-Oh! sale and see what you could keep after Whatnot fees.' }),
      action('Take the tour', 'help', tour, 'btn primary')]);
    var guide = el('div', { class: 'grid' });
    steps.forEach(function (s, i) {
      add(guide, el('div', { class: 'card' }, el('h3', { text: s[0] }), el('p', { text: s[1] }), to(['inventory', 'plan', 'live'][i])));
    });
    var shortcuts = el('div', { class: 'card' }, el('h3', { text: 'Keyboard shortcuts' }));
    [['Ctrl + K','Find a tool or batch'], ['Ctrl + Enter','Work out a plan'], ['?','Open Help'], ['Esc','Close a dialog']]
      .concat(KEYS.map(function (t,i) { return ['Alt + ' + (i+1), pages[t][0]]; }))
      .forEach(function (pair) { add(shortcuts, el('div', { class: 'key-row' }, pair[1], el('kbd', { text: pair[0] }))); });
    add(root, [guide, el('div', { class: 'help-grid' }, el('div', { class: 'card' },
      el('h3', { text: 'Reading a result' }),
      el('p', { text: 'Expected profit is the average after fees and costs. A real show can lose money even when the average is positive.' }),
      el('p', { text: 'On Plan, the range covers the middle 80% of simulated shows. The chance of a loss is the share of shows that finished below zero.' }),
      el('p', { text: 'Break-even is the price that covers costs on average. For singles it’s a share of market value.' }),
      el('h3', { text: 'Using an iPhone' }), el('p', { text: 'On the PC, open Settings and find Phone. With Tailscale on, follow the setup steps there. Keep the PC running during the show.' }),
      to('settings')), shortcuts)]);
  }

  /* Home uses only the existing inventory, artwork and show summaries. */
  function stockMeter(b) {
    return el('progress', { max: Math.max(1, b.packs), value: b.packs_left, 'aria-label': 'Packs remaining in ' + b.name });
  }
  function retry(box, error, fn) {
    add(clear(box), [el('p', { class: 'err', role: 'alert', text: errText(error) }), action('Try again', null, fn, 'btn small')]);
  }
  function renderHome() {
    var root = clear($('#tab-home')), stock = batches();
    var feature = batchById(S.plan.batchId || store('plan.batch')) || stock[0];
    var art = el('div', { class: 'vault-art', 'aria-hidden': 'true' });
    var headline = el('h2', { text: stock.length ? 'Plan your next rip' : 'What did you buy?' });
    var intro = el('p', { text: stock.length ? 'See what you could earn after Whatnot fees and how often a show could lose money.' : 'Add what you paid for your Yu-Gi-Oh! packs, boxes or tins. Then compare ways to sell them on Whatnot.' });
    var buttons = el('div', { class: 'row' });
    function addBatch() { jumpTo('inventory', '#add-batch'); }
    add(buttons, stock.length ? [to('plan', 'Plan a rip', 'btn primary'), to('compare', 'Compare formats')] :
      [action('Add your first batch', 'plus', addBatch, 'btn primary'), action('Take the tour', 'help', tour)]);
    var label = el('div', { class: 'eyebrow' }, 'Yu-Gi-Oh!  /  Whatnot');
    var stage = el('div', { class: 'stage' }, art, el('div', { class: 'stage-text' }, label, headline, intro, buttons));
    var shortcuts = el('div', { class: 'quick-grid' });
    [['inventory','Add a batch','Record a purchase'], ['compare','Compare','Check profit and risk'],
      ['pulls','Log pulls','Track cards and sales'], ['surprise','Surprise Sets','Set a price per pull']].forEach(function (t) {
      var node = action(t[1], t[0], t[0] === 'inventory' ? addBatch : function () { go(t[0]); }, 'quick');
      add($('span', node), el('small', { text: t[2] }));
      add(node, icon('arrow')); add(shortcuts, node);
    });
    function group(name, tab) {
      return el('div', { class: 'card home-list' }, el('div', { class: 'list-title' }, el('h3', { text: name }), el('a', { href: '#' + tab }, 'View all', icon('arrow'))));
    }
    var items = group('Inventory', 'inventory'), shows = group('Recent shows', 'history');
    var log = el('div', { class: 'loading', text: 'Checking for open shows…' });
    add(shows, log);
    stock.slice(0, 4).forEach(function (b) {
      var pic = el('div', { class: 'thumb' });
      loadArt(b.set_code, function (st) {
        var img = safeArt(st && st.set_image) || (artCards(st)[0] || {}).img;
        if (img) add(clear(pic), el('img', { src: img, alt: '' }));
      });
      add(items, el('button', { type: 'button', class: 'stock', title: 'Plan a rip with ' + b.name, onclick: function () { planBatch(b); } },
        pic, el('span', {}, el('b', { text: b.name }), el('small', { text: num(b.packs_left) + ' of ' + num(b.packs) + ' packs left' }), stockMeter(b)),
        el('span', {}, el('b', { text: money(b.cost_per_pack_cents) }), el('small', { text: 'per pack' }))));
    });
    if (!stock.length) add(items, el('p', { class: 'muted', text: 'Add a batch to track pack costs and remaining stock.' }));
    add(root, [stage, shortcuts, el('div', { class: 'home-grid' }, items, shows),
      el('h3', { text: 'More tools' }), el('div', { class: 'tools' }, TABS.slice(1).map(function (key) { return to(key); }))]);
    if (stock.some(function (b) { return !b.set_code; })) add(root, el('p', { class: 'help' }, 'Batches without a set code have no market prices or pull rates. ', el('a', { href: '#inventory', text: 'Review inventory' })));
    function showcase(batch) {
      var code = batch && batch.set_code || '';
      if (art.dataset.code === code) return;
      art.dataset.code = code;
      clear(art);
      loadArt(code, function (st) {
        if (art.dataset.code !== code) return;
        var cards = artCards(st);
        mural(clear(art), cards);
        if (!cards.length) return;
        var fan = el('div', { class: 'fan' });
        cards.slice(0, 3).forEach(function (c) {
          add(fan, el('div', { class: 'foil' }, el('img', { src: c.img, alt: '' }), el('span', { text: shortRarity(c.rarity) || code })));
        });
        add(art, fan);
      });
    }
    showcase(feature);
    listSessions().then(function (all) {
      if (!root.contains(log)) return;
      log.className = '';
      clear(log);
      all.sort(function (a, b) { return String(b.started).localeCompare(String(a.started)); });
      var active = all.filter(function (s) { return !s.ended; });
      function resume(s) {
        S.live.id = s.id;
        store('live.id', s.id);
        go('live');
      }
      if (active.length) {
        var current = active.find(function (s) { return s.id === (S.live.id || store('live.id')); }) || active[0];
        label.textContent = '●  Show in progress';
        label.classList.add('pos');
        headline.textContent = current.batch_name;
        intro.textContent = formatName(current.format) + ' · Started ' + when(current.started, true);
        add(clear(buttons), [action('Resume live show', 'live', function () { resume(current); }, 'btn primary'), to('plan')]);
        showcase(batchById(current.batch_id));
      }
      if (!all.length) add(log, el('p', { class: 'muted', text: 'Start a session from a plan to see how your sales compare with the estimate.' }));
      all.slice(0,4).forEach(function (s) {
        var row = el('button', { type: 'button', class: 'stock', onclick: function () {
          if (!s.ended) resume(s);
          else jumpTo('history', '[data-show="' + s.id + '"]');
        } }, icon(s.ended ? 'history' : 'live'), el('span', {}, el('b', { text: s.batch_name }), el('small', { text: when(s.started) + ' · ' + formatName(s.format) })),
        el('span', {}, el('b', { class: profitClass(s.real), text: money(s.real) }), el('small', { text: s.ended ? 'Final result' : 'Open show' })));
        add(log, row);
      });
    }, function (e) { log.className = ''; retry(log, e, renderHome); });
  }

  /* ---------- tabs ---------- */
  function showTab(name) {
    if (!S.state) return;
    if (TABS.indexOf(name) < 0) name = 'home';
    S.tab = name;
    hideTip();
    TABS.forEach(function (t) {
      $('#tab-' + t).hidden = t !== name;
      var a = $('#tabs a[data-tab="' + t + '"]');
      if (t === name) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    document.body.setAttribute('data-tab', name);
    document.title = pages[name][0] + ' · YGOMath';
    $('.more-nav').classList.toggle('selected', !!$('.wide[aria-current]', $('#tabs')));
    if ($('#palette').open) $('#palette').close();
    closeSheet();
    RENDER[name]();
    liveTimer();
    window.scrollTo(0, 0);
    reach(name);
  }
  function go(name) { if (location.hash === '#' + name) showTab(name); else location.hash = '#' + name; }
  function refreshState() {
    return api('GET', '/api/state').then(function (st) {
      S.state = st || {};
      rateCache = {};
      ((S.state.defaults || {}).hit_tiers || []).forEach(function (t) { if (t && typeof t.id === 'string' && t.name) CHOICE_WORDS[t.id] = String(t.name); });
      banner();
      return st;
    });
  }
  function banner() {
    var b = clear($('#banner')), st = S.state || {};
    if (!st.fees_warning) { b.hidden = true; return; }
    b.hidden = false;
    add(b, [el('span', { text: typeof st.fees_warning === 'string' ? st.fees_warning
      : 'Whatnot\'s fees were last checked ' + (isNum(st.fees_age_days) ? num(st.fees_age_days) + ' days ago' : 'a while ago') + '. Check them so the results stay right.' }),
    el('a', { href: '#settings', text: 'Open Settings' })]);
  }

  /* ---------- Inventory ---------- */
  function renderInventory(editId) {
    var root = clear($('#tab-inventory'));
    root.appendChild(el('h2', { text: 'Inventory' }));
    root.appendChild(el('p', { class: 'lead', text: 'What you bought. Each purchase is a batch; the app works out its cost per pack.' }));
    var formBox = el('div');
    root.appendChild(formBox);
    function openForm(b) {
      clear(formBox).appendChild(batchForm(b, function () { refreshState().then(function () { renderInventory(); }); }, function () { renderInventory(); }));
      addBtn.hidden = true;
    }
    var addBtn = el('button', { id: 'add-batch', class: 'btn primary big', type: 'button', text: 'Add a batch', onclick: function () { openForm(null); } });
    root.appendChild(addBtn);
    var list = el('div', { class: 'grid' });
    root.appendChild(list);
    if (!batches().length) list.appendChild(el('p', { class: 'muted', text: 'Nothing here yet. Add the boxes or packs you plan to rip.' }));
    batches().forEach(function (b) {
      var s = setByCode(b.set_code), del = el('button', { class: 'btn danger', type: 'button', text: 'Remove' }), armed = false;
      del.onclick = function () {
        if (!armed) { armed = true; del.textContent = 'Tap again to remove'; setTimeout(function () { armed = false; del.textContent = 'Remove'; }, 4000); return; }
        del.disabled = true;
        api('DELETE', '/api/batches/' + b.id).then(function () { toast('Batch removed. Its past sessions stay in History.'); return refreshState(); })
          .then(function () { renderInventory(); }, function (e) { del.disabled = false; toast(errText(e), true); });
      };
      list.appendChild(el('div', { class: 'card product' }, artHead(b.set_code), el('div', { class: 'body' },
        el('h3', { text: b.name || 'Batch' }), stockMeter(b),
        el('p', { class: 'muted', text: [s ? s.name : b.set_code, num(b.quantity) + ' × ' + words(b.kind || 'other').toLowerCase(), b.created ? 'added ' + when(b.created) : ''].filter(Boolean).join(' · ') }),
        el('div', { class: 'kv' },
          el('div', {}, el('span', { class: 'k', text: 'Cost per pack' }), el('span', { class: 'v', text: money(b.cost_per_pack_cents) })),
          el('div', {}, el('span', { class: 'k', text: 'Packs left' }), el('span', { class: 'v', text: num(b.packs_left) + ' of ' + num(b.packs) })),
          el('div', {}, el('span', { class: 'k', text: 'Total cost' }), el('span', { class: 'v', text: money(b.total_cost_cents) }))),
        el('div', { class: 'row' },
          el('button', { class: 'btn primary', type: 'button', text: 'Plan a rip', onclick: function () { S.plan.batchId = b.id; store('plan.batch', b.id); go('plan'); } }),
          el('button', { class: 'btn', type: 'button', text: 'Edit', onclick: function () { openForm(b); window.scrollTo(0, 0); } }), del))));
    });
    if (editId != null && batchById(editId)) openForm(batchById(editId));
  }
  function batchForm(b, done, cancel) {
    var isNew = !b;
    b = b || {};
    var setSel = el('select', { id: 'bset' });
    setSel.appendChild(el('option', { value: '', text: 'Not in the list' }));
    sets().forEach(function (s) { setSel.appendChild(el('option', { value: s.code, text: s.name + ' (' + s.code + ')' + (s.has_rates ? '' : ', no pull rates') })); });
    setSel.value = b.set_code || '';
    var nameIn = el('input', { id: 'bname', type: 'text', maxlength: '80', value: b.name || '', placeholder: 'e.g. Beyond the Brave, 2 boxes', autocomplete: 'off' });
    var nameErr = el('p', { class: 'err', role: 'alert' });
    var fKind = makeField({ key: 'kind', label: 'What it is', type: 'choice', choices: ['box', 'case', 'pack', 'tin', 'other'], default: 'box' }, b.kind);
    var fQty = makeField({ key: 'quantity', label: 'How many', help: 'Boxes, cases, tins or loose packs.', type: 'int', default: 1, min: 1 }, isNum(b.quantity) ? b.quantity : null);
    var fPpu = makeField({ key: 'packs_per_unit', label: 'Packs in each one', help: 'Filled in from the set for a box. For a case: packs in one whole case. For loose packs: 1.', type: 'int', default: 24, min: 1 }, isNum(b.packs_per_unit) ? b.packs_per_unit : null);
    var fPrice = makeField({ key: 'price_paid_cents', label: 'Price paid (whole purchase, before tax)', type: 'cents', required: true, min: 0 }, isNum(b.price_paid_cents) ? TYPES.cents.show(b.price_paid_cents) : null);
    var fTax = makeField({ key: 'tax_paid_cents', label: 'Sales tax paid', type: 'cents', default: 0, min: 0 }, isNum(b.tax_paid_cents) ? TYPES.cents.show(b.tax_paid_cents) : null);
    var fShip = makeField({ key: 'shipping_in_cents', label: 'Shipping you paid to get it', type: 'cents', default: 0, min: 0 }, isNum(b.shipping_in_cents) ? TYPES.cents.show(b.shipping_in_cents) : null);
    function fillPacks() {
      var s = setByCode(setSel.value), kind = fKind.raw();
      if (kind === 'pack') fPpu.set(1);
      else if (kind === 'box' && s && isNum(s.packs_per_box)) fPpu.set(s.packs_per_box);
      if (!nameIn.value && s) nameIn.value = s.name;
    }
    setSel.addEventListener('change', fillPacks);
    fKind.node.addEventListener('change', fillPacks);
    var err = el('p', { class: 'err', role: 'alert' });
    var save = el('button', { class: 'btn primary big', type: 'button', text: isNew ? 'Save batch' : 'Save changes', onclick: function () {
      err.textContent = '';
      nameErr.textContent = '';
      var body = { set_code: setSel.value || null, name: nameIn.value.trim() }, ok = true;
      if (!body.name) { nameErr.textContent = 'Give it a name you\'ll recognise.'; ok = false; }
      [fKind, fQty, fPpu, fPrice, fTax, fShip].forEach(function (f) {
        var r = f.read();
        if (!r.ok) ok = false; else if (!r.omit) body[f.key] = r.value;
      });
      if (!ok) { focusOn(!body.name ? nameIn : $('.field.bad', $('#tab-inventory'))); return; }
      save.disabled = true;
      api(isNew ? 'POST' : 'PUT', isNew ? '/api/batches' : '/api/batches/' + b.id, body).then(function () {
        toast('Batch saved.');
        done();
      }, function (e) { save.disabled = false; err.textContent = errText(e); });
    } });
    return el('div', { class: 'card form' },
      el('h3', { text: isNew ? 'Add a batch' : 'Edit batch' }),
      el('div', { class: 'fields' },
        el('div', { class: 'field' }, el('label', { 'for': 'bset', text: 'Set' }), setSel, el('p', { class: 'help', text: 'Picks the pull rates and prices.' })),
        el('div', { class: 'field' }, el('label', { 'for': 'bname', text: 'Name' }), nameIn, nameErr),
        fKind.node, fQty.node, fPpu.node, fPrice.node, fTax.node, fShip.node),
      err,
      el('div', { class: 'row2' }, el('button', { class: 'btn big', type: 'button', text: 'Cancel', onclick: cancel }), save));
  }

  /* ---------- Plan ---------- */
  function ruleParts(rule, source) {
    var text = '', url = typeof source === 'string' ? source : '';
    if (rule && typeof rule === 'object') { text = rule.quote || rule.text || ''; url = rule.source || rule.url || rule.source_url || ''; }
    else if (rule) { text = String(rule); }
    var m = /(https?:\/\/[^\s)"']+)/.exec(text);
    if (m) { if (!url) url = m[1]; text = text.replace(m[1], '').replace(/\(?\s*(source|see)?:?\s*\)?\s*$/i, '').trim(); }
    text = text.replace(/^Whatnot's\s+/, '');
    if (!/^https?:\/\//.test(url)) url = '';
    return { text: text, url: url };
  }
  function renderPlan() {
    var root = clear($('#tab-plan'));
    root.appendChild(el('h2', { text: 'Plan a rip' }));
    if (!batches().length) { root.appendChild(noBatches('Then you can plan a rip with it.')); return; }
    if (!batchById(S.plan.batchId)) S.plan.batchId = (batchById(store('plan.batch')) || batches()[0]).id;
    var allowed = formats().filter(function (f) { return f.allowed !== false; });
    if (!formatById(S.plan.formatId) || formatById(S.plan.formatId).allowed === false) {
      S.plan.formatId = (formatById(store('plan.format')) && formatById(store('plan.format')).allowed !== false ? store('plan.format') : (allowed[0] || {}).id) || null;
    }
    var batch = batchById(S.plan.batchId);
    var left = el('div', { class: 'col' }), right = el('div', { class: 'col', id: 'plan-out' });
    add(root, el('div', { class: 'tools steps-nav' },
      action('Batch', 'inventory', function () { focusOn($('.bigsel', left)); }, 'btn small'),
      action('Format', 'plan', function () { focusOn(fcard); }, 'btn small'),
      action('Numbers', 'settings', function () { focusOn(inputs); }, 'btn small'),
      action('Result', 'compare', function () { focusOn($('.result', right) ? right : $('#calculate') || formCard); }, 'btn small')));
    root.appendChild(el('div', { class: 'two' }, left, right));

    var info = el('p', { class: 'muted', text: batchLine(batch) });
    left.appendChild(el('div', { class: 'card' }, el('label', { class: 'label', text: '1. Which batch' }),
      batchPicker(batch.id, function (id) { S.plan.batchId = +id || id; store('plan.batch', S.plan.batchId); S.plan.result = null; renderPlan(); }), info));
    if (batch.set_code) {
      var pull = el('div', { class: 'card pull-card' });
      pull.hidden = true;
      left.appendChild(pull);
      loadArt(batch.set_code, function (st) {
        if (!pull.isConnected && pull.parentNode == null) return;
        clear(pull);
        var n = artCards(st).length;
        pull.hidden = !n && !(st && st.state === 'fetching');
        if (!n) { if (st && st.state === 'fetching') pull.appendChild(el('p', { class: 'muted', text: 'Fetching the card art for this set…' })); return; }
        pull.appendChild(el('span', { class: 'label', text: 'Chase cards in ' + (st.set_name || batch.set_code) }));
        pull.appendChild(chaseStrip(st, true));
        pull.appendChild(el('p', { class: 'art-note', text: 'Best pulls first' + (artCards(st).some(function (c) { return isNum(c.market_cents); }) ? ', with market prices.' : '.') + ' Card art: YGOPRODeck.' }));
      });
    }

    var fcard = el('div', { class: 'card format-panel' }, el('span', { class: 'label', text: '2. Which format' }));
    var flist = el('div', { class: 'formats', role: 'radiogroup', 'aria-label': 'Format' });
    allowed.forEach(function (f) {
      flist.appendChild(el('button', { type: 'button', class: 'fmt', role: 'radio', 'aria-checked': String(f.id === S.plan.formatId), onclick: function () {
        S.plan.formatId = f.id; store('plan.format', f.id); S.plan.result = null; renderPlan();
        var chosen = $('#tab-plan .fmt[aria-checked=true]');
        chosen.focus({ preventScroll: true });
        chosen.scrollIntoView({ block: 'nearest' });
      } }, el('b', { text: f.name }), f.summary ? el('span', { text: f.summary }) : null));
    });
    fcard.appendChild(flist);
    var banned = formats().filter(function (f) { return f.allowed === false; });
    if (banned.length) {
      var bl = el('div', { class: 'banned' }, el('span', { class: 'label', text: 'Not allowed on Whatnot (no calculator)' }));
      banned.forEach(function (f) {
        var r = ruleParts(f.rule, f.rule_source);
        bl.appendChild(el('div', { class: 'fmt off', 'aria-disabled': 'true' }, el('b', { text: f.name }),
          f.summary ? el('span', { text: f.summary }) : null,
          el('span', { class: 'rule' }, 'Whatnot\'s ' + (r.text || 'rules do not allow it.') + ' ',
            r.url ? el('a', { href: r.url, target: '_blank', rel: 'noopener noreferrer', text: 'Read the rule' }) : null)));
      });
      right.after(bl);
    }
    left.appendChild(fcard);

    var format = formatById(S.plan.formatId);
    if (!format) { left.appendChild(el('p', { class: 'muted', text: 'No formats are available.' })); return; }
    var inputs = el('div', { class: 'col inputs' });
    if (format.id === 'rip_singles') {
      inputs.appendChild(batch.set_code ? caseRatesCard(batch.set_code)
        : el('div', { class: 'card' }, el('p', { class: 'err', text: 'This batch has no set code, so YGOMath can\'t look up its card prices or pull rates. Add the set code to the batch on Inventory.' })));
    }
    var formCard = el('div', { class: 'card numbers' }, el('span', { class: 'label', text: '3. Your numbers for ' + format.name }), el('p', { class: 'muted', text: 'Loading…' }));
    right.before(inputs);
    inputs.appendChild(formCard);
    add(inputs, action('Back to formats', 'plan', function () { focusOn(fcard); }, 'btn small'));
    add(fcard, action('Go to your numbers', 'arrow', function () { focusOn(inputs); }, 'btn small'));
    var want = S.plan.batchId + '|' + format.id;
    loadRates(batch.set_code, function (e) { retry(formCard, e, renderPlan); }).then(function (rates) {
      if (!rates || S.tab !== 'plan' || want !== S.plan.batchId + '|' + S.plan.formatId) return;
      clear(formCard).appendChild(el('span', { class: 'label', text: '3. Your numbers for ' + format.name }));
      var form = buildForm(format, { rarities: rarityNames(rates), batchId: batch.id });
      S.plan.form = form;
      var hint = el('div');
      formCard.appendChild(hint);
      formCard.appendChild(form.node);
      suggestPrices(batch, form, hint);
      var err = el('p', { class: 'err', role: 'alert' });
      var goBtn = el('button', { id: 'calculate', class: 'btn primary big', type: 'button', text: 'Work it out', onclick: function () {
        err.textContent = '';
        var r = form.read();
        if (!r.ok) {
          err.textContent = 'Fix the marked fields above first.';
          focusOn($('.field.bad input', formCard));
          return;
        }
        goBtn.disabled = true;
        goBtn.textContent = 'Working it out…';
        api('POST', '/api/plan', { batch_id: batch.id, format: format.id, params: r.params }).then(function (res) {
          S.plan.result = { res: res, params: r.params, key: want, fresh: true };
          drawPlanResult(right, batch, format);
          if (right.isConnected && S.tab === 'plan') focusOn(right);
        }, function (e) {
          err.textContent = errText(e);
          var bad = e && e.field ? form.fields.filter(function (f) { return f.key === e.field; })[0] : null;
          if (bad) { markBad(bad, errText(e)); var dd = bad.node.closest('details'); if (dd) dd.open = true; bad.node.scrollIntoView({ block: 'center' }); }
        }).then(function () { goBtn.disabled = false; goBtn.textContent = 'Work it out'; });
      } });
      formCard.appendChild(err);
      formCard.appendChild(goBtn);
      add(formCard, el('p', { class: 'help', text: 'Work it out shows the estimate below. You can adjust your numbers and try again.' }));
    });
    drawPlanResult(right, batch, format);
  }
  function drawPlanResult(right, batch, format) {
    clear(right);
    var pr = S.plan.result;
    if (!pr || pr.key !== batch.id + '|' + format.id) return;
    var rc = resultCard(pr.res);
    if (pr.fresh) { rc.classList.add('reveal'); pr.fresh = false; }
    right.appendChild(rc);
    if (pr.res && pr.res.guide) right.appendChild(guideCard(pr.res.guide));
    var err = el('p', { class: 'err', role: 'alert' });
    var start = el('button', { class: 'btn go big', type: 'button', text: 'Start a live session with this plan', onclick: function () {
      start.disabled = true;
      api('POST', '/api/sessions', { batch_id: batch.id, format: format.id, params: pr.params }).then(function (d) {
        var s = normSession(d);
        S.live.id = s.id; S.live.data = null; S.live.sig = '';
        store('live.id', s.id);
        toast('Session started.');
        go('live');
      }, function (e) { start.disabled = false; err.textContent = errText(e); });
    } });
    right.appendChild(el('div', { class: 'card' },
      el('p', { class: 'help', text: 'Going live with this? A session saves this estimate and the current fee rates, then tracks your real sales against it.' }), err, start));
  }
  function suggestPrices(batch, form, hint) {
    var byKey = {};
    form.fields.forEach(function (f) { byKey[f.key] = f; });
    if (!batch.set_code || !byKey.price_typical_cents) return;
    api('GET', '/api/tuning?set_code=' + encodeURIComponent(batch.set_code)).then(function (t) {
      if (!t || !isNum(t.typical_cents) || !hint.isConnected) return;
      var src = isNum(t.n) && t.n >= 5 ? 'From your last ' + num(t.n) + ' real sales of this set'
        : (t.note || 'A starting guess, not Yu-Gi-Oh data. Your own History replaces it after 5 sales');
      hint.appendChild(el('div', { class: 'suggest' },
        el('p', { text: 'Suggested price per pack: low ' + money(t.low_cents) + ', typical ' + money(t.typical_cents) + ', high ' + money(t.high_cents) + '.' }),
        el('p', { class: 'help', text: src.replace(/\.$/, '') + '.' }),
        el('button', { class: 'btn', type: 'button', text: 'Use these prices', onclick: function () {
          if (byKey.price_low_cents && isNum(t.low_cents)) byKey.price_low_cents.set(t.low_cents);
          byKey.price_typical_cents.set(t.typical_cents);
          if (byKey.price_high_cents && isNum(t.high_cents)) byKey.price_high_cents.set(t.high_cents);
          form.remember();
        } })));
    }, function () { /* no suggestion: the fields still work */ });
  }


  /* ---------- hits per case (the rip-and-sell-singles format) ---------- */
  function wholeText(v) { return /^\d+$/.test(String(v).trim()); }
  function caseRatesCard(code) {
    var card = el('div', { class: 'card case-card' }, el('span', { class: 'label', text: 'Hits per case' }), el('p', { class: 'muted', text: 'Loading…' }));
    function draw(d) {
      clear(card);
      var rows = (d.rows || []).map(function (r) {
        var counts = !('chance' in r) && !('rest_of_foil' in r);
        return { r: r, own: r.source === 'Your own entry', edit: counts, changed: false, removed: false,
          min: counts ? String(r.min) : '', max: counts ? String(r.max) : '', per: r.per === 'box' ? 'box' : 'case' };
      });
      card.appendChild(el('span', { class: 'label', text: 'Hits per case in ' + (d.name || code) }));
      card.appendChild(el('p', { class: 'help', text: 'How many cards of each rarity a case gives' +
        (d.packs_per_case ? ' (here a case is ' + num(d.boxes_per_case) + ' boxes, ' + num(d.packs_per_case) + ' packs)' : '') +
        '. A number that changes from case to case gets a lowest and a highest: every simulated show picks one in between. ' +
        'Rarities in one row share the count, like 6 to 7 Starlight and Collector\'s Rares together.' }));
      var list = el('div', { class: 'case-rows' });
      card.appendChild(list);
      var err = el('p', { class: 'err', role: 'alert' });
      function perSelect(cur, label) {
        var s = el('select', { 'aria-label': label }, el('option', { value: 'case', text: 'per case' }), el('option', { value: 'box', text: 'per box' }));
        s.value = cur;
        return s;
      }
      function rowNode(o) {
        var r = o.r, label = r.rarities.join(' + '), node;
        var where = o.own ? 'your own numbers' : 'from the pull-rate research' + (r.confirmed ? ' (Konami)' : ', not confirmed');
        var priced = isNum(r.cards_priced) && r.cards_priced > 0
          ? num(r.cards_priced) + ' cards priced, best ' + money(r.top_cents) + ', average ' + money(r.average_cents)
          : (isNum(r.cards_priced) ? 'no card prices match this rarity' : 'saved after you press Save');
        var body;
        if (!o.edit) {
          body = el('span', { class: 'case-fixed', text: 'chance' in r ? trimZeros((r.chance * 100).toFixed(2)) + '% chance per pack'
            : 'the rest of the ' + num(r.rest_of_foil) + ' foil cards per box' });
        } else {
          var mi = el('input', { type: 'text', inputmode: 'numeric', value: o.min, 'aria-label': 'Lowest number of ' + label });
          var ma = el('input', { type: 'text', inputmode: 'numeric', value: o.max, 'aria-label': 'Highest number of ' + label });
          var per = perSelect(o.per, 'Per case or per box for ' + label);
          var upd = function () { o.min = mi.value.trim(); o.max = ma.value.trim(); o.per = per.value; o.changed = true; };
          mi.addEventListener('input', upd);
          ma.addEventListener('input', upd);
          per.addEventListener('change', upd);
          body = el('span', { class: 'case-edit' }, mi, el('span', { text: 'to' }), ma, per);
        }
        var rm = o.own ? el('button', { class: 'btn small', type: 'button', text: 'Remove', onclick: function () { o.removed = true; node.remove(); } }) : null;
        node = el('div', { class: 'case-row' }, el('div', { class: 'case-head' }, el('b', { class: 'case-name ' + rarityClass(label), text: label }), rm),
          body, el('p', { class: 'help', text: priced + ' · ' + where }));
        return node;
      }
      rows.forEach(function (o) { list.appendChild(rowNode(o)); });
      if ((d.unknown || []).length) {
        card.appendChild(el('p', { class: 'warn-line', text: 'No pull rate yet for ' + d.unknown.join(', ') + ': none of those are counted until you add a row for them.' }));
      }
      var add = el('details', { class: 'more' }, el('summary', { text: 'Add a row' }));
      var chips = el('div', { class: 'chips', role: 'group', 'aria-label': 'Rarities for the new row' });
      (d.priced_rarities || []).forEach(function (n) {
        chips.appendChild(el('label', { class: 'chip' }, el('input', { type: 'checkbox', value: n }), el('span', { text: n })));
      });
      var amin = el('input', { type: 'text', inputmode: 'numeric', placeholder: 'lowest', 'aria-label': 'Lowest number' });
      var amax = el('input', { type: 'text', inputmode: 'numeric', placeholder: 'highest', 'aria-label': 'Highest number' });
      var aper = perSelect('case', 'Per case or per box');
      add.appendChild(el('p', { class: 'help', text: 'Tick one rarity, or several that share one count.' }));
      add.appendChild(chips);
      add.appendChild(el('div', { class: 'case-edit' }, amin, el('span', { text: 'to' }), amax, aper));
      add.appendChild(el('button', { class: 'btn', type: 'button', text: 'Add this row', onclick: function () {
        err.textContent = '';
        var names = Array.prototype.filter.call(chips.querySelectorAll('input'), function (c) { return c.checked; }).map(function (c) { return c.value; });
        if (!names.length) { err.textContent = 'Tick one or more rarities for the new row.'; return; }
        var lo = amin.value.trim(), hi = amax.value.trim() || lo;
        if (!wholeText(lo) || !wholeText(hi)) { err.textContent = 'Type the lowest and highest as whole numbers, like 6 and 7.'; return; }
        var taken = rows.filter(function (o) { return !o.removed; }).map(function (o) { return o.r.rarities; }).reduce(function (a, b) { return a.concat(b); }, []);
        var dup = names.filter(function (n) { return taken.indexOf(n) >= 0; });
        if (dup.some(function (n) { return rows.some(function (o) { return o.own && !o.removed && o.r.rarities.indexOf(n) >= 0; }); })) {
          err.textContent = dup.join(', ') + ' is already in one of your rows. Remove that row first.'; return;
        }
        rows.forEach(function (o) {    // a rarity moves into the new row: drop the research row it was in
          if (!o.removed && !o.own && o.r.rarities.some(function (n) { return names.indexOf(n) >= 0; })) { o.removed = true; }
        });
        var o = { r: { rarities: names }, own: true, edit: true, changed: true, removed: false, min: lo, max: hi, per: aper.value };
        rows.push(o);
        clear(list);
        rows.forEach(function (x) { if (!x.removed) list.appendChild(rowNode(x)); });
        Array.prototype.forEach.call(chips.querySelectorAll('input'), function (c) { c.checked = false; });
        amin.value = amax.value = '';
        toast('Row added. Press Save to keep it.');
      } }));
      card.appendChild(add);
      var save = el('button', { class: 'btn primary', type: 'button', text: 'Save hits per case', onclick: function () {
        err.textContent = '';
        var send = [], bad = null;
        rows.forEach(function (o) {
          if (o.removed || !o.edit || !(o.own || o.changed)) return;
          if (!wholeText(o.min) || !wholeText(o.max)) { bad = bad || 'Type whole numbers for ' + o.r.rarities.join(' + ') + '.'; return; }
          send.push({ rarities: o.r.rarities, per: o.per, min: parseInt(o.min, 10), max: parseInt(o.max, 10) });
        });
        if (bad) { err.textContent = bad; return; }
        save.disabled = true;
        api('PUT', '/api/case-rates/' + encodeURIComponent(code), send.length ? { rows: send } : { reset: true }).then(function (nd) {
          toast('Hits per case saved.');
          draw(nd);
        }, function (e) { err.textContent = errText(e); save.disabled = false; });
      } });
      var reset = d.own ? el('button', { class: 'btn', type: 'button', text: 'Back to the research numbers', onclick: function () {
        if (!window.confirm('Remove your own hits per case for ' + (d.name || code) + '?')) return;
        api('PUT', '/api/case-rates/' + encodeURIComponent(code), { reset: true }).then(function (nd) { toast('Back to the research numbers.'); draw(nd); },
          function (e) { err.textContent = errText(e); });
      } }) : null;
      card.appendChild(err);
      card.appendChild(el('div', { class: 'btnrow' }, save, reset));
      var pr = d.prices || {};
      card.appendChild(el('p', { class: 'help', text: 'Card prices: ' + num(pr.count || 0) + ' cards' + (pr.source ? ' from ' + pr.source : '') +
        (pr.taken_at ? ', ' + String(pr.taken_at).slice(0, 10) : '') +
        (pr.presale ? '. Some are pre-release prices, which often drop after launch: press Update prices again then.' : '.') }));
    }
    api('GET', '/api/case-rates/' + encodeURIComponent(code)).then(draw, function (e) {
      retry(card, e, renderPlan);
    });
    return card;
  }

  /* ---------- Compare ---------- */
  var compareState = { batchId: null, out: null };
  function renderCompare() {
    var root = clear($('#tab-compare'));
    root.appendChild(el('h2', { text: 'Compare formats' }));
    if (!batches().length) { root.appendChild(noBatches('Then you can compare formats for it.')); return; }
    if (!batchById(compareState.batchId)) compareState.batchId = (batchById(store('compare.batch')) || batchById(S.plan.batchId) || batches()[0]).id;
    var batch = batchById(compareState.batchId);
    root.appendChild(el('p', { class: 'lead', text: 'The same batch in every format, side by side. Each format uses the numbers you last typed for it on the Plan tab.' }));
    add(root, el('div', { class: 'tools' },
      action('Format finder', 'search', function () { focusOn($('#tab-compare > .suggest')); }, 'btn small'),
      action('Price history', 'history', function () { focusOn($('.hold', root)); }, 'btn small')));
    var card = el('div', { class: 'card' }, el('label', { class: 'label', text: 'Batch' }),
      batchPicker(batch.id, function (id) { compareState.batchId = +id || id; store('compare.batch', compareState.batchId); compareState.out = null; renderCompare(); }),
      el('p', { class: 'muted', text: batchLine(batch) }));
    root.appendChild(card);
    var out = el('div');
    var listBox = el('div', { class: 'checks loading', text: 'Loading formats…' });
    card.appendChild(listBox);
    var err = el('p', { class: 'err', role: 'alert' });
    var btn = el('button', { class: 'btn primary big', type: 'button', text: 'Compare' });
    card.appendChild(err);
    btn.disabled = true;
    card.appendChild(btn);
    root.appendChild(out);
    root.appendChild(findCard(batch));
    root.appendChild(holdCard(batch));

    loadRates(batch.set_code, function (e) {
      listBox.classList.remove('loading');
      retry(listBox, e, renderCompare);
    }).then(function (rates) {
      if (!rates || S.tab !== 'compare') return;
      clear(listBox).classList.remove('loading');
      btn.disabled = false;
      var ready = [];
      // the ticks you left last time (saved on this device); the first time, every format that is ready
      var ticked = store('compare.ticked');
      function saveTicks() {
        var kept = (Array.isArray(ticked) ? ticked : []).filter(function (id) {
          return !ready.some(function (r) { return r.f.id === id; });   // a format not ready now keeps its tick
        });
        ready.forEach(function (r) { if (r.cb.checked) kept.push(r.f.id); });
        ticked = kept;
        store('compare.ticked', kept);
      }
      formats().filter(function (f) { return f.allowed !== false; }).forEach(function (f) {
        var has = !!store('form.' + f.id), read = buildForm(f, { rarities: rarityNames(rates), batchId: batch.id }).read();
        var on = read.ok && (Array.isArray(ticked) ? ticked.indexOf(f.id) !== -1 : true);
        var cb = el('input', { type: 'checkbox', checked: on, disabled: !read.ok, onchange: saveTicks });
        if (read.ok) ready.push({ f: f, cb: cb, params: read.params });
        listBox.appendChild(el('div', { class: 'checkrow' },
          el('label', { class: 'check' }, cb, el('span', { text: f.name })),
          read.ok ? el('span', { class: 'muted', text: has ? 'uses your numbers from Plan' : 'uses the usual settings and the starting-guess prices' })
            : el('button', { class: 'btn small', type: 'button', text: 'Fix its numbers on Plan', onclick: function () {
              S.plan.batchId = batch.id; S.plan.formatId = f.id; store('plan.format', f.id); S.plan.result = null; go('plan');
            } })));
      });
      btn.onclick = function () {
        err.textContent = '';
        var pbf = {}, n = 0;
        ready.forEach(function (r) { if (r.cb.checked) { pbf[r.f.id] = r.params; n++; } });
        if (n < 2) { err.textContent = 'Tick at least two formats.'; return; }
        btn.disabled = true;
        btn.textContent = 'Comparing…';
        api('POST', '/api/compare', { batch_id: batch.id, params_by_format: pbf }).then(function (d) {
          compareState.out = d;
          drawCompare(out, batch);
          if (S.tab === 'compare' && out.isConnected) focusOn(out);
        }, function (e) { err.textContent = errText(e); }).then(function () { btn.disabled = false; btn.textContent = 'Compare'; });
      };
    });
    if (compareState.out) drawCompare(out, batch);
  }
  // How to run a pack or type break: the money of one slot and the steps, as the maths module wrote them
  function guideCard(g) {
    var tb = el('tbody');
    (g.rows || []).forEach(function (row) {
      var v = row.text != null ? row.text : (isNum(row.cents) ? money(row.cents) : 'none found');
      tb.appendChild(tr(row.label, v, row.total ? 'head' : ''));
    });
    var ol = el('ol', { class: 'steps' });
    (g.steps || []).forEach(function (s) { ol.appendChild(el('li', { text: s })); });
    return el('div', { class: 'card guide' },
      el('h3', { text: g.title || 'How to run this break' }),
      el('h4', { text: 'The money of one ' + (g.unit || 'slot') + ', at the typical price' }),
      el('table', { class: 'tbl money' }, tb),
      el('h4', { text: 'Step by step' }), ol,
      el('p', { class: 'help', text: 'Whatnot can change its rules: read its Card Breaks Policy before your first break.' }));
  }
  // A suggestion's new prices go into that format's numbers on Plan, as if typed there
  function tryOnPlan(it, batch, every) {
    var f = formats().filter(function (x) { return x.id === it.format; })[0];
    if (!f) return;
    var saved = store('form.' + f.id) || {};
    (f.params || []).forEach(function (p) {
      var price = /_(low|typical|high)_cents$/.test(p.key), share = /^sell_(low|typical|high)_bps$/.test(p.key);
      if (!(price || share || every) || !it.params || it.params[p.key] == null) return;
      var v = it.params[p.key];
      if (p.type === 'mix') saved[p.key] = (v || []).map(function (m) { return { batch_id: m.batch_id, packs: String(m.packs) }; });
      else if (p.type === 'choice' || p.type === 'bool' || p.type === 'rarities' || Array.isArray(v)) saved[p.key] = v;
      else saved[p.key] = (TYPES[p.type] || TYPES.float).show(v);
    });
    store('form.' + f.id, saved);
    S.plan.batchId = batch.id; S.plan.formatId = f.id; store('plan.format', f.id); S.plan.result = null;
    toast(every ? 'The idea\'s numbers are in your Plan form. Press "Work it out".' : 'The suggested prices are in your Plan numbers. Press "Work it out".');
    go('plan');
  }
  function suggestCard(sg, batch) {
    var list = el('div', { class: 'sugs' });
    (sg.items || []).forEach(function (it) {
      list.appendChild(el('div', { class: 'sug' + (it.expected_cents >= 0 ? ' ok' : '') },
        el('p', { text: it.text }),
        el('button', { class: 'btn small', type: 'button', text: 'Try it on Plan', onclick: function () { tryOnPlan(it, batch); } })));
    });
    return el('div', { class: 'card suggest' },
      el('h3', { text: 'Every format loses money: what could help' }),
      el('p', { text: sg.note || '' }), list,
      el('p', { class: 'help', text: 'Each idea is worked out with the same maths as the cards below. A higher price only helps if buyers really pay it.' }));
  }
  // Format finder: many formats, sizes, prices and mixes tried at realistic prices, best per pack first
  var findState = { key: null, out: null };
  function findCard(batch) {
    var body = el('div'), err = el('p', { class: 'err', role: 'alert' });
    var btn = el('button', { class: 'btn', type: 'button', text: 'Find a format' });
    function draw(d) {
      clear(body);
      body.appendChild(el('p', { text: d.note || '' }));
      var list = el('div', { class: 'sugs' });
      (d.items || []).forEach(function (it) {
        list.appendChild(el('div', { class: 'sug' + (it.per_pack_cents >= 0 ? ' ok' : '') },
          el('p', { text: it.text }),
          el('button', { class: 'btn small', type: 'button', text: 'Try it on Plan', onclick: function () { tryOnPlan(it, batch, true); } })));
      });
      body.appendChild(list);
      body.appendChild(el('p', { class: 'help', text: d.price_cap || '' }));
    }
    btn.onclick = function () {
      err.textContent = ''; btn.disabled = true; btn.textContent = 'Trying formats…';
      api('POST', '/api/find', { batch_id: batch.id }).then(function (d) {
        findState = { key: batch.id, out: d }; draw(d);
      }, function (e) { err.textContent = errText(e); }).then(function () { btn.disabled = false; btn.textContent = 'Find a format'; });
    };
    if (findState.key === batch.id && findState.out) draw(findState.out);
    return el('div', { class: 'card suggest' },
      el('h3', { text: 'Find a format' }),
      el('p', { class: 'muted', text: 'Tries single packs, bundles of 2 to 10 packs, lots mixed with your other batches, pack breaks, singles and sealed, at prices from the market price up to the starting-guess top. Shows the best per pack.' }),
      btn, err, body);
  }

  // Hold or sell: how boxes like this set moved in price before, learned from TCGCSV's monthly price archives
  var holdState = { key: null, out: null, timer: null };
  function holdCard(batch) {
    var body = el('div'), err = el('p', { class: 'err', role: 'alert' });
    var btn = el('button', { class: 'btn', type: 'button', text: 'Hold or sell?' });
    var card = el('div', { class: 'card hold' }, el('h3', { text: 'Hold or sell?' }),
      el('p', { class: 'muted', text: 'Would this box likely be worth more in 3 to 12 months? Compared with how boxes of the same kind of set moved before, from monthly prices since February 2024.' }),
      btn, err, body);
    function learnBox(d) {
      var pr = d.progress || {}, st = d.status || {};
      if (!d.can_read_archives) return el('p', { class: 'err', text: 'This copy of YGOMath can\'t open the price archives (the py7zr add-on is missing), so it can\'t learn the history.' });
      var running = pr.state === 'running';
      var lb = el('button', { class: 'btn primary', type: 'button', text: running ? 'Learning…' : 'Learn from price history', disabled: running });
      lb.onclick = function () {
        lb.disabled = true;
        api('POST', '/api/history/learn', {}).then(function (v) { clear(body).appendChild(learnBox(v)); poll(); }, function (e) { err.textContent = errText(e); lb.disabled = false; });
      };
      return el('div', {},
        el('p', { text: running ? (pr.step || 'Working') + (pr.total ? ' (' + pr.done + ' of ' + pr.total + ')' : '') + '. This takes a few minutes the first time.'
          : 'The price history isn\'t learned yet. YGOMath downloads one TCGCSV price archive per month since February 2024 (about 4 MB each, 140 MB in all, kept on this PC and never downloaded twice), then checks once a day for a new month.' }),
        pr.state === 'error' ? el('p', { class: 'err', text: 'The last try stopped: ' + clean(pr.error || '') }) : null,
        st.archives ? el('p', { class: 'help', text: 'So far: ' + st.archives + ' months, ' + st.sets + ' sets.' }) : null,
        lb);
    }
    function poll() {
      if (holdState.timer) clearTimeout(holdState.timer);
      holdState.timer = setTimeout(function () {
        if (S.tab !== 'compare') return;
        api('GET', '/api/history').then(function (v) {
          if ((v.progress || {}).state === 'running') { clear(body).appendChild(learnBox(v)); poll(); }
          else ask();
        }, function () { poll(); });
      }, 3000);
    }
    function sealedRow(label, s) {
      if (!s) return null;
      return tr(label, money(s.expected_cents) + ' (range ' + money(s.p10_cents) + ' to ' + money(s.p90_cents) + ', ' + pctChance(s.p_loss) + ' chance of a loss)');
    }
    function draw(d) {
      clear(body);
      if (!d.learned) { body.appendChild(learnBox(d)); return; }
      var a = d.advice || {};
      var tag = a.verdict === 'hold' ? 'Hold about ' + a.best_months + ' months' : a.verdict === 'sell' ? 'Sell or rip soon' : 'No clear answer';
      body.appendChild(el('p', {}, el('span', { class: 'tag ' + (a.verdict === 'hold' ? 'best' : a.verdict === 'sell' ? 'warn' : 'safe'), text: tag })));
      body.appendChild(el('p', { text: a.text || '' }));
      var tb = el('tbody');
      tb.appendChild(tr('Box price now', money(d.box_now_cents) + ' (' + (d.box_now_from || '') + ')'));
      tb.appendChild(tr('Compared with', (a.kind === 'special' ? 'Special sets' : 'Core booster sets') + (isNum(a.age_months) ? (a.age_months ? ' (this one is ' + a.age_months + ' month' + (a.age_months === 1 ? '' : 's') + ' old)' : ' (this one is out this month)') : '')));
      (a.rows || []).forEach(function (r) {
        tb.appendChild(tr('In ' + r.months + ' months', money(r.price_median_cents) + ' (range ' + money(r.price_low_cents) + ' to ' + money(r.price_high_cents) + '), higher in ' + Math.round(r.share_up_bps / 100) + '% of ' + num(r.cases) + ' cases'));
      });
      body.appendChild(el('table', { class: 'tbl' }, tb));
      if (d.sealed_now || d.sealed_later) {
        body.appendChild(el('h4', { text: 'Selling it sealed: profit after fees' }));
        body.appendChild(el('table', { class: 'tbl' }, el('tbody', {},
          sealedRow('Now', d.sealed_now),
          sealedRow('In ' + (d.sealed_later || {}).months + ' months', d.sealed_later))));
      }
      if (d.sealed_note) body.appendChild(el('p', { class: 'help', text: d.sealed_note }));
      var h = a.history || {};
      if (a.tested_out) body.appendChild(el('p', { class: 'help', text: a.tested_out }));
      body.appendChild(el('p', { class: 'help', text: 'Learned from ' + num(h.sets) + ' booster sets, ' + num(h.cases) + ' past cases, monthly TCGplayer market prices from TCGCSV, ' + (h.from || '') + ' to ' + (h.to || '') + '. Waiting ties up your money, and "Find a format" above shows what ripping makes now.' }));
    }
    function ask() {
      err.textContent = ''; btn.disabled = true;
      api('POST', '/api/hold', { batch_id: batch.id }).then(function (d) {
        holdState.key = batch.id; holdState.out = d; draw(d);
        if (!d.learned && (d.progress || {}).state === 'running') poll();
      }, function (e) { err.textContent = errText(e); }).then(function () { btn.disabled = false; });
    }
    btn.onclick = ask;
    if (holdState.key === batch.id && holdState.out) draw(holdState.out);
    return card;
  }
  function pctChance(p) { return isNum(p) ? trimZeros((p * 100).toFixed(p < 0.1 && p > 0 ? 1 : 0)) + '%' : '?'; }

  function drawCompare(out, batch) {
    clear(out);
    var d = compareState.out || {}, results = Array.isArray(d.results) ? d.results : [];
    if (!results.length) { out.appendChild(el('p', { class: 'muted', text: 'Nothing to compare yet.' })); return; }
    if (d.suggestions && d.suggestions.all_lose) out.appendChild(suggestCard(d.suggestions, batch));
    var grid = el('div', { class: 'grid' });
    results.forEach(function (r) {
      if (!r) return;
      if (!r.expected || r.error) {
        grid.appendChild(el('div', { class: 'card cmp' }, el('h3', { text: formatName(r.format) }),
          el('p', { class: 'err', text: r.error || 'No result for this format.' }),
          el('button', { class: 'btn', type: 'button', text: 'Fix its numbers on Plan', onclick: function () {
            S.plan.batchId = batch.id; S.plan.formatId = r.format; store('plan.format', r.format); S.plan.result = null; go('plan');
          } })));
        return;
      }
      var ex = r.expected || {}, sim = r.sim || {}, be = r.break_even || {}, fees = ex.fees || {};
      var tags = el('div', { class: 'tags' });
      if (r.format === d.best_expected) tags.appendChild(el('span', { class: 'tag best', text: '★ Best expected profit' }));
      if (r.format === d.lowest_risk) tags.appendChild(el('span', { class: 'tag safe', text: '◆ Lowest risk' }));
      grid.appendChild(el('div', { class: 'card cmp' },
        el('h3', { text: formatName(r.format) }), tags,
        heroes(r),
        isNum(sim.p_loss) && r.format !== 'giveaway_plan' ? el('progress', { class: 'risk', 'aria-label': 'Chance of a loss', max: 1, value: sim.p_loss }) : null,
        el('table', { class: 'tbl' }, el('tbody', {},
          tr('Range (bad show to good show)', money(sim.p10_cents) + ' to ' + money(sim.p90_cents)),
          tr('Typical show', money(sim.p50_cents)),
          beRow(be, true),
          tr('Whatnot fees', money(fees.total_cents) + ' of ' + money(ex.money_in_cents)),
          tr('Profit per pack', money(ex.profit_per_pack_cents)))),
        (Array.isArray(r.warnings) && r.warnings.length) ? el('p', { class: 'help', text: 'Heads up: ' + r.warnings[0] }) : null,
        el('button', { class: 'btn', type: 'button', text: 'Open on Plan', onclick: function () {
          S.plan.batchId = batch.id; S.plan.formatId = r.format; store('plan.format', r.format);
          S.plan.result = { res: r, params: r.params || {}, key: batch.id + '|' + r.format };
          go('plan');
        } })));
    });
    out.appendChild(grid);
    var withSim = results.filter(function (r) { return r && r.sim && isNum(r.sim.runs); })[0];
    var runs = withSim ? num(withSim.sim.runs) : '10,000';
    out.appendChild(el('p', { class: 'est', text: 'Estimates from ' + runs + ' simulated shows each. "Lowest risk" is the smallest chance of a loss. Real shows vary.' }));
  }

  /* ---------- Pulls: cards already ripped, and what they'd bring as singles ---------- */
  var pullsState = { view: null, found: null, timer: null };
  function pullSets() {
    var seen = {}, out = [];
    batches().forEach(function (b) { if (b.set_code && !seen[b.set_code]) { seen[b.set_code] = 1; out.push({ code: b.set_code, name: b.name }); } });
    sets().forEach(function (s) { if (s.code && !seen[s.code]) { seen[s.code] = 1; out.push({ code: s.code, name: s.name || s.code }); } });
    return out;
  }
  function renderPulls() {
    var root = clear($('#tab-pulls'));
    root.appendChild(el('h2', { text: 'Pulls' }));
    root.appendChild(el('p', { class: 'lead', text: 'The cards you ripped and how many of each. The total is what they\'d bring sold one by one on Whatnot, after its fees. Saved here and on your phone.' }));
    add(root, el('div', { class: 'tools' },
      action('Find a card', 'search', function () { focusOn($('.pulls-add', root)); }, 'btn small'),
      action('Your pulls', 'pulls', function () { focusOn(listBox); }, 'btn small'),
      action('Sales', 'history', function () { focusOn($('.sold-list', root)); }, 'btn small')));
    var totalBox = el('div', { class: 'totals' }, el('p', { class: 'loading', text: 'Loading pulls…' })), listBox = el('div', { class: 'holdings' }), err = el('p', { class: 'err', role: 'alert' });
    var setsList = pullSets();
    var code = store('pulls.set');
    if (!setsList.some(function (s) { return s.code === code; })) code = setsList.length ? setsList[0].code : null;

    // add cards
    var addCard = el('div', { class: 'card pulls-add' });
    if (!setsList.length) {
      addCard.appendChild(el('p', { text: 'Add a batch with a set code on Inventory first, so YGOMath knows which set\'s cards to show.' }));
    } else {
      var pick = el('select', { 'aria-label': 'Set' });
      setsList.forEach(function (s) { pick.appendChild(el('option', { value: s.code, text: s.code + ' – ' + s.name, selected: s.code === code })); });
      var q = el('input', { type: 'text', enterkeyhint: 'search', placeholder: 'Card name, number or rarity', autocomplete: 'off', 'aria-label': 'Find a card' });
      var found = el('div', { class: 'pull-found' }), foundNote = el('p', { class: 'help' });
      pick.onchange = function () { code = pick.value; store('pulls.set', code); q.value = ''; search(); };
      q.addEventListener('input', function () { clearTimeout(pullsState.timer); pullsState.timer = setTimeout(search, 250); });
      function search() {
        var want = code + '|' + q.value;
        foundNote.textContent = 'Looking up cards…';
        api('GET', '/api/pulls/cards?set_code=' + encodeURIComponent(code) + '&q=' + encodeURIComponent(q.value)).then(function (d) {
          if (S.tab !== 'pulls' || want !== code + '|' + q.value) return;
          clear(found);
          (d.cards || []).forEach(function (c) {
            found.appendChild(el('button', { class: 'pick-card', type: 'button', onclick: function () { addPull({ set_code: code, number: c.number, name: c.name, rarity: c.rarity, qty: 1 }, c.name); } },
              el('span', { class: 'nm', text: c.name }),
              el('span', { class: 'meta', text: [c.rarity, c.number].filter(Boolean).join(' · ') }),
              el('span', { class: 'pr', text: isNum(c.market_cents) ? money(c.market_cents) : '?' })));
          });
          var p = d.prices || {};
          foundNote.textContent = q.value && !(d.cards || []).length ? 'No cards match. Try a shorter name, card number or rarity.' : d.count ? 'Tap a card to add one. Most valuable first. ' + num(d.count) + ' priced cards' + (p.source ? ', prices from ' + p.source : '') + (p.taken_at ? ' (' + String(p.taken_at).slice(0, 10) + ')' : '') + (p.old ? ', old: press Update prices on Settings' : '') + '.'
            : 'No card prices are saved for this set yet. Press Update prices on the Settings tab, or add a card by hand below.';
        }, function (e) { if (want === code + '|' + q.value) { clear(found); retry(foundNote, e, search); } });
      }
      var bulkN = el('input', { type: 'text', inputmode: 'numeric', value: '10', 'aria-label': 'Bulk cards to add', class: 'bulk-n' });
      var hn = el('input', { type: 'text', placeholder: 'Card name', 'aria-label': 'Card name' });
      var hr = el('input', { type: 'text', placeholder: 'Rarity (optional)', 'aria-label': 'Rarity' });
      var hp = el('input', { type: 'text', inputmode: 'decimal', placeholder: 'What it sells for, e.g. 12.50', 'aria-label': 'Price' });
      add(addCard, [
        el('span', { class: 'label', text: 'Set' }), pick,
        el('span', { class: 'label', text: 'Find a card' }), q, foundNote, found,
        el('div', { class: 'bulkrow' }, el('span', { text: 'Bulk (commons and cheap cards):' }), bulkN,
          el('button', { class: 'btn small', type: 'button', text: 'Add bulk', onclick: function () {
            var r = parseWhole(bulkN.value);
            if (r.msg || !(r.value > 0)) { err.textContent = 'Type how many bulk cards, like 10.'; return; }
            addPull({ set_code: code, bulk: true, qty: r.value }, r.value + ' bulk cards');
          } })),
        el('details', { class: 'more' }, el('summary', { text: 'A card that isn\'t in the list' }),
          el('div', { class: 'fields' }, hn, hr, hp,
            el('button', { class: 'btn small', type: 'button', text: 'Add this card', onclick: function () {
              var pr = parseMoney(hp.value);
              if (!hn.value.trim()) { err.textContent = 'Type the card\'s name.'; return; }
              if (pr.msg || !(pr.value > 0)) { err.textContent = 'Type what the card sells for, like 12.50.'; return; }
              addPull({ set_code: code, name: hn.value.trim(), rarity: hr.value.trim(), qty: 1, own_price_cents: pr.value }, hn.value.trim());
              hn.value = ''; hr.value = ''; hp.value = '';
            } }))),
        err]);
      search();
    }
    add(root, el('div', { class: 'binder' }, totalBox, el('div', {}, addCard, listBox)));

    function addPull(body, what) {
      err.textContent = '';
      api('POST', '/api/pulls', body).then(function (v) { pullsState.view = v; draw(); toast('Added ' + what + '.'); }, function (e) { err.textContent = errText(e); });
    }
    function change(id, body) {
      api('PUT', '/api/pulls/' + id, body).then(function (v) { pullsState.view = v; draw(); }, function (e) { toast(errText(e), true); });
    }
    function draw() {
      var v = pullsState.view || {}, t = v.totals || {}, rows = v.rows || [];
      clear(totalBox);
      var s = v.settings || {};
      var hero = el('div', { class: 'card pulls-total' },
        el('span', { class: 'label', text: 'The cards you still hold would bring about' }),
        el('div', { class: 'big', text: money(t.net_cents || 0) }),
        el('p', { class: 'muted', text: 'Range ' + money(t.net_low_cents || 0) + ' to ' + money(t.net_high_cents || 0) + ' (cards selling at ' + pct(s.sell_low_bps) + ' to ' + pct(s.sell_high_bps) + ' of market; typical ' + pct(s.sell_typical_bps) + '). An estimate, not a promise.' }),
        el('table', { class: 'tbl' }, el('tbody', {},
          tr('Cards', num(t.cards || 0) + (t.bulk_cards ? ' (' + num(t.bulk_cards) + ' bulk)' : '')),
          tr('Market value', money(t.market_cents || 0)),
          tr('Sold one by one', money(t.sale_cents || 0) + ' for ' + num(t.sold_cards || 0) + ' card' + (t.sold_cards === 1 ? '' : 's')),
          tr('Whatnot fees', '-' + money(t.fees_cents || 0)),
          t.shipping_cents ? tr('Your shipping and supplies', '-' + money(t.shipping_cents)) : null,
          t.bulk_cards ? tr('Bulk', money(t.bulk_value_cents || 0) + (s.bulk_cents ? '' : ' (bulk is set to $0 a card)')) : null,
          tr('Take home', money(t.net_cents || 0), 'head'),
          (v.sold && v.sold.cards) ? tr('Already sold', money(v.sold.net_cents)) : null)),
        (v.sold && v.sold.cards) ? el('p', { class: 'help', text: 'Already sold: ' + num(v.sold.cards) + ' card' + (v.sold.cards === 1 ? '' : 's') + ' for ' + money(v.sold.gross_cents) + ', ' + money(v.sold.fees_cents) + ' of it Whatnot fees and shipping, ' + money(v.sold.net_cents) + ' taken home. Not counted in the total above.' }) : null,
        t.unpriced_cards ? el('p', { class: 'err', text: num(t.unpriced_cards) + ' card' + (t.unpriced_cards === 1 ? ' has' : 's have') + ' no price and count as $0: give them your own price below.' }) : null);
      totalBox.appendChild(hero);
      (v.by_set || []).forEach(function (x) { totalBox.appendChild(paidCard(x)); });
      clear(listBox);
      var lc = el('div', { class: 'card' }, el('h3', { text: 'Your pulls' }));
      if (!rows.length) lc.appendChild(el('p', { class: 'muted', text: 'Nothing yet. Tap a card above each time you pull one.' }));
      rows.forEach(function (r) {
        var priceWords = r.kind === 'bulk' ? 'bulk, ' + money(r.price_cents) + ' each'
          : r.kind === 'unpriced' ? 'no price'
          : r.kind === 'to_bulk' ? 'sells for ' + money(r.price_cents) + ': under your cutoff, goes to bulk'
          : 'sells for ' + money(r.price_cents) + (r.source === 'yours' ? ' (your price)' : ' (' + pct(s.sell_typical_bps) + ' of ' + money(r.market_cents) + (r.market_from === 'last seen' ? ', last price seen' : '') + ')');
        var own = el('input', { type: 'text', inputmode: 'decimal', placeholder: 'Your price', value: isNum(r.own_price_cents) ? TYPES.cents.show(r.own_price_cents) : '', 'aria-label': 'Your own sale price for ' + r.name });
        var line = el('div', { class: 'pull-row' },
          el('div', { class: 'who' },
            el('span', { class: 'nm', text: r.name }),
            el('span', { class: 'meta', text: [r.set_code, r.rarity, r.number].filter(Boolean).join(' · ') }),
            el('span', { class: 'meta', text: priceWords })),
          el('div', { class: 'qty' },
            el('button', { class: 'btn small', type: 'button', text: '−', 'aria-label': 'One less ' + r.name, onclick: function () {
              if (r.qty === 1 && !window.confirm('Remove ' + r.name + ' from your pulls?')) return;
              change(r.id, { qty: r.qty - 1 });
            } }),
            el('span', { class: 'n', text: num(r.qty) }),
            el('button', { class: 'btn small', type: 'button', text: '+', 'aria-label': 'One more ' + r.name, onclick: function () { change(r.id, { qty: r.qty + 1 }); } })),
          el('div', { class: 'val', text: isNum(r.net_cents) ? money(r.net_cents) : '—' }));
        line.appendChild(soldForm(r));
        if (!r.bulk) {
          line.appendChild(el('details', { class: 'own' }, el('summary', { text: isNum(r.own_price_cents) ? 'Your price: ' + money(r.own_price_cents) : 'Set your own price' }),
            el('div', { class: 'bulkrow' }, own,
              el('button', { class: 'btn small', type: 'button', text: 'Save', onclick: function () {
                if (!own.value.trim()) { change(r.id, { own_price_cents: null }); return; }
                var pr = parseMoney(own.value);
                if (pr.msg || !(pr.value > 0)) { toast('Type a price like 12.50, or leave it empty to use the market price.', true); return; }
                change(r.id, { own_price_cents: pr.value });
              } }))));
        }
        lc.appendChild(line);
      });
      if (rows.length) {
        lc.appendChild(el('button', { class: 'btn', type: 'button', text: 'Clear all pulls', onclick: function () {
          if (!window.confirm('Remove every card from your pulls? This can\'t be undone.')) return;
          api('POST', '/api/pulls/clear', {}).then(function (v2) { pullsState.view = v2; draw(); }, function (e) { toast(errText(e), true); });
        } }));
      }
      listBox.appendChild(lc);
      listBox.appendChild(salesCard(v));
      listBox.appendChild(settingsCard(s));
    }
    function soldForm(r) {
      var q = el('input', { type: 'text', inputmode: 'numeric', value: '1', 'aria-label': 'How many sold', class: 'num-s' });
      var pr = el('input', { type: 'text', inputmode: 'decimal', value: isNum(r.price_cents) && r.kind !== 'bulk' ? TYPES.cents.show(r.price_cents) : '', placeholder: '0.00', 'aria-label': 'Price each', class: 'num-m' });
      var wn = el('input', { type: 'checkbox', checked: !r.bulk });
      var e = el('p', { class: 'err', role: 'alert' });
      return el('details', { class: 'own sold' }, el('summary', { text: 'Sold' }),
        el('div', { class: 'bulkrow' },
          el('label', { class: 'inl' }, el('span', { text: 'How many' }), q),
          el('label', { class: 'inl' }, el('span', { text: 'Price each $' }), pr),
          el('label', { class: 'check' }, wn, el('span', { text: 'On Whatnot (fees come off)' })),
          el('button', { class: 'btn small primary', type: 'button', text: 'Mark sold', onclick: function () {
            var n = parseWhole(q.value), p = parseMoney(pr.value || '0');
            if (n.msg || !(n.value >= 1) || n.value > r.qty) { e.textContent = 'How many: 1 to ' + r.qty + '.'; return; }
            if (p.msg) { e.textContent = 'Type the price each sold for, like 12.50.'; return; }
            api('POST', '/api/pulls/' + r.id + '/sold', { qty: n.value, price_cents: p.value, whatnot: wn.checked }).then(function (v2) {
              pullsState.view = v2; draw(); toast('Sold: ' + n.value + ' ' + r.name + '.');
            }, function (err2) { e.textContent = errText(err2); });
          } })), e);
    }
    function salesCard(v) {
      var sales = v.sales || [], c = el('div', { class: 'card sold-list' }, el('h3', { text: 'Sold' }));
      if (!sales.length) { c.appendChild(el('p', { class: 'muted', text: 'Nothing sold yet. Press Sold under a card when it sells.' })); return c; }
      sales.forEach(function (s) {
        c.appendChild(el('div', { class: 'pull-row' },
          el('div', { class: 'who' },
            el('span', { class: 'nm', text: s.name }),
            el('span', { class: 'meta', text: [s.set_code, s.rarity, String(s.sold_at || '').slice(0, 10)].filter(Boolean).join(' · ') }),
            el('span', { class: 'meta', text: num(s.qty) + ' x ' + money(s.price_cents) + (s.whatnot ? ', ' + money(s.fees_cents + s.shipping_cents) + ' fees' : ', not on Whatnot') })),
          el('button', { class: 'btn small', type: 'button', text: 'Undo', 'aria-label': 'Undo this sale of ' + s.name, onclick: function () {
            if (!window.confirm('Undo this sale? The ' + (s.qty === 1 ? 'card goes' : s.qty + ' cards go') + ' back to the cards you hold.')) return;
            api('DELETE', '/api/pulls/sales/' + s.id).then(function (v2) { pullsState.view = v2; draw(); }, function (e) { toast(errText(e), true); });
          } }),
          el('div', { class: 'val', text: money(s.net_cents) })));
      });
      if (v.sales_count > sales.length) c.appendChild(el('p', { class: 'help', text: 'The latest ' + sales.length + ' of ' + num(v.sales_count) + ' sales; the totals count them all.' }));
      c.appendChild(el('button', { class: 'btn', type: 'button', text: 'Clear the sold list', onclick: function () {
        if (!window.confirm('Remove every sale from the list? Your sold totals start again from $0. This can\'t be undone.')) return;
        api('POST', '/api/pulls/sales/clear', {}).then(function (v2) { pullsState.view = v2; draw(); }, function (e) { toast(errText(e), true); });
      } }));
      return c;
    }
    function paidCard(x) {
      var c = el('div', { class: 'card paid' }, el('h3', { text: x.set_code + ' – ' + x.name + ': compared with what you paid' }));
      var cmp = x.compare, cost = x.cost || {};
      if (cmp) {
        var tag = cmp.result_cents >= 0 ? 'best' : 'warn';
        c.appendChild(el('p', {}, el('span', { class: 'tag ' + tag, text: (cmp.result_cents >= 0 ? 'About ' + money(cmp.result_cents) + ' up' : 'About ' + money(-cmp.result_cents) + ' down') + ' if the rest sells' })));
        c.appendChild(el('p', { text: cmp.text }));
        c.appendChild(el('table', { class: 'tbl' }, el('tbody', {},
          tr('You paid', money(cmp.paid_cents)),
          tr('Sold, taken home', money(cmp.sold_cents)),
          tr('So far', money(cmp.result_so_far_cents)),
          tr('Still holding, worth', money(cmp.held_cents)),
          tr('If the rest sells', money(cmp.result_cents), 'head'))));
        c.appendChild(el('p', { class: 'help', text: 'You paid for ' + (cost.words || 'these cards') + '. Sales so far brought back ' + (isNum(cmp.back_bps) ? Math.round(cmp.back_bps / 100) + '% of that' : 'nothing yet') + '. The cards you still hold: ' + money(cmp.held_low_cents) + ' to ' + money(cmp.held_high_cents) + ', so the end result is ' + money(cmp.result_low_cents) + ' to ' + money(cmp.result_high_cents) + '. An estimate, not a promise.' }));
      } else {
        c.appendChild(el('p', { class: 'muted', text: cost.note || 'Tell YGOMath what these cards cost: the batch you ripped them from, or an amount.' }));
      }
      var bs = x.batches || [];
      var sel = el('select', { 'aria-label': 'Batch these cards came from' });
      sel.appendChild(el('option', { value: '', text: 'Pick the batch you ripped' }));
      bs.forEach(function (b) { sel.appendChild(el('option', { value: String(b.id), text: b.name + ' (' + num(b.packs) + ' packs, ' + money(b.total_cost_cents) + ')' + (b.archived ? ', archived' : ''), selected: cost.batch_id === b.id })); });
      sel.appendChild(el('option', { value: 'typed', text: 'Type an amount instead', selected: isNum(cost.cents) }));
      var packs = el('input', { type: 'text', inputmode: 'numeric', placeholder: 'all', value: cost.batch_id && cost.packs !== cost.packs_total ? String(cost.packs) : '', 'aria-label': 'Packs opened', class: 'num-m' });
      var amt = el('input', { type: 'text', inputmode: 'decimal', placeholder: '0.00', value: isNum(cost.cents) ? TYPES.cents.show(cost.cents) : '', 'aria-label': 'What you paid', class: 'num-m' });
      var packsRow = el('label', { class: 'inl' }, el('span', { text: 'Packs opened' }), packs);
      var amtRow = el('label', { class: 'inl' }, el('span', { text: 'You paid $' }), amt);
      function showRows() { packsRow.hidden = !(sel.value && sel.value !== 'typed'); amtRow.hidden = sel.value !== 'typed'; }
      sel.onchange = showRows;
      showRows();
      var e = el('p', { class: 'err', role: 'alert' });
      var save = el('button', { class: 'btn small', type: 'button', text: 'Save', onclick: function () {
        var body = { set_code: x.set_code };
        if (sel.value === 'typed') {
          var m = parseMoney(amt.value);
          if (m.msg) { e.textContent = 'Type what you paid, like 120.00.'; return; }
          body.cents = m.value;
        } else if (sel.value) {
          body.batch_id = +sel.value;
          if (packs.value.trim()) {
            var n = parseWhole(packs.value);
            if (n.msg || !(n.value >= 1)) { e.textContent = 'Packs opened: a whole number, or empty for all of them.'; return; }
            body.packs = n.value;
          }
        }
        api('PUT', '/api/pulls/cost', body).then(function (v2) { pullsState.view = v2; draw(); toast('Saved.'); }, function (err2) { e.textContent = errText(err2); });
      } });
      c.appendChild(el('details', { class: 'more', open: !cmp }, el('summary', { text: cmp ? 'Change what you paid' : 'What you paid' }),
        el('div', { class: 'bulkrow' }, sel, packsRow, amtRow, save), e,
        el('p', { class: 'help', text: 'Packs opened shares the batch\'s cost (with tax and shipping) evenly over its packs. Leave it empty if you opened the whole batch.' })));
      return c;
    }
    function settingsCard(s) {
      var specs = [
        { key: 'sell_low_bps', label: 'Low sale price (share of market)', type: 'bps' },
        { key: 'sell_typical_bps', label: 'Typical sale price (share of market)', type: 'bps' },
        { key: 'sell_high_bps', label: 'High sale price (share of market)', type: 'bps' },
        { key: 'min_single_cents', label: 'Cheapest card you sell on its own', type: 'cents', help: 'A card that would sell for less goes to bulk.' },
        { key: 'bulk_cents', label: 'What a bulk card is worth to you', type: 'cents', help: 'Per card. 0 if you don\'t sell bulk.' },
        { key: 'cards_per_buyer', label: 'Cards per buyer', type: 'int', help: 'How many cards one buyer wins in a show, on average: they share one shipping charge.' }];
      var fields = specs.map(function (p) { return makeField(p, (TYPES[p.type] || TYPES.float).show(s[p.key])); });
      var e2 = el('p', { class: 'err', role: 'alert' });
      var save = el('button', { class: 'btn small', type: 'button', text: 'Save', onclick: function () {
        var body = {}, ok = true;
        fields.forEach(function (f) { var r = f.read(); if (!r.ok) ok = false; else if (!r.omit) body[f.key] = r.value; });
        if (!ok) return;
        api('PUT', '/api/pulls/settings', body).then(function (v) { pullsState.view = v; draw(); toast('Saved.'); }, function (e) { e2.textContent = errText(e); });
      } });
      return el('details', { class: 'card more' }, el('summary', { text: 'How the total is worked out' }),
        el('p', { class: 'help', text: 'Each card sells at the typical share of its TCGplayer market price (or your own price), minus Whatnot\'s fees on that sale. The same starting guesses as Rip and sell singles: change them to what your singles really sell for.' }),
        el('div', { class: 'fields' }, fields.map(function (f) { return f.node; })), e2, save);
    }
    if (pullsState.view) draw();
    api('GET', '/api/pulls').then(function (v) { if (S.tab !== 'pulls') return; pullsState.view = v; draw(); }, function (e) { retry(totalBox, e, renderPulls); });
  }

  /* ---------- sessions: read whatever shape the server sends ---------- */
  function normEvent(row) {
    var ev = row && (row.event || row.json || row.data) || row || {};
    if (typeof ev === 'string') { try { ev = JSON.parse(ev); } catch (e) { ev = {}; } }
    var o = {}, k;
    for (k in ev) if (Object.prototype.hasOwnProperty.call(ev, k)) o[k] = ev[k];
    o.seq = row.seq != null ? row.seq : ev.seq;
    o.at = row.at || ev.at || '';
    return o;
  }
  function normSession(d) {
    d = d || {};
    var s = d.session || d, b = batchById(s.batch_id);
    var pred = s.prediction || d.prediction || null;
    if (typeof pred === 'string') { try { pred = JSON.parse(pred); } catch (e) { pred = null; } }
    var params = s.params;
    if (typeof params === 'string') { try { params = JSON.parse(params); } catch (e2) { params = {}; } }
    var sum = d.summary || d.live_summary || s.summary || s.live_summary || {};
    var predicted = isNum(s.predicted_profit_cents) ? s.predicted_profit_cents
      : pred && pred.expected && isNum(pred.expected.net_profit_cents) ? pred.expected.net_profit_cents : null;
    return {
      id: s.id, batch_id: s.batch_id, batch: b, batch_name: s.batch_name || (b ? b.name : 'Batch ' + clean(s.batch_id)),
      format: s.format, params: params || {}, prediction: pred,
      started: s.started || s.started_at || '', ended: s.ended || s.ended_at || null,
      summary: sum, predicted: predicted,
      real: isNum(s.real_profit_cents) ? s.real_profit_cents : isNum(sum.net_profit_cents) ? sum.net_profit_cents : null,
      events: (d.events || s.events || []).map(normEvent)
    };
  }
  function listSessions() {
    return api('GET', '/api/sessions').then(function (d) { return (Array.isArray(d) ? d : (d.sessions || [])).map(normSession); });
  }
  function describe(e) {
    switch (e.type) {
      case 'sale': return (isNum(e.packs) && e.packs > 1 ? num(e.packs) + ' packs sold ' : 'Sold ') + money(e.price_cents) + (e.new_buyer ? ' · new buyer' : ' · same buyer');
      case 'run': return 'Run sold ' + money(e.price_cents) + ' · ' + num(e.packs_opened) + ' packs opened' + (e.new_buyer ? ' · new buyer' : '');
      case 'hit': return 'Hit: ' + (e.rarity || 'a hit');
      case 'giveaway': return 'Giveaway, prize ' + money(e.prize_cents) + (e.shipped_alone ? ', ships alone' : ', ships with an order');
      case 'refund': return 'Refund ' + money(e.price_cents) + (e.new_buyer ? ' · new buyer' : '');
      case 'kept': return 'Kept ' + num(e.packs) + ' packs';
      case 'promo': return 'Promotion ' + money(e.cents);
      default: return words(e.type || 'entry');
    }
  }

  /* ---------- Live ---------- */
  function renderLive() {
    var root = $('#tab-live');
    if (S.live.id == null) S.live.id = store('live.id');
    if (S.live.id == null) { livePicker(root); return; }
    if (S.live.ui && S.live.ui.id === S.live.id && root.contains(S.live.ui.root)) { livePoll(true); return; }
    clear(root).appendChild(el('p', { class: 'muted pad', text: 'Opening the session…' }));
    api('GET', '/api/sessions/' + S.live.id).then(function (d) {
      var s = normSession(d);
      if (s.ended) { S.live.id = null; store('live.id', null); livePicker(root); return; }
      buildLive(root, s);
      applyLive(s, true);
    }, function (e) {
      if (e.status === 404 || e.status === 400) { S.live.id = null; store('live.id', null); livePicker(root); return; }
      clear(root).appendChild(el('div', { class: 'card empty' }, el('p', { class: 'err', text: errText(e) }),
        el('button', { class: 'btn primary big', type: 'button', text: 'Try again', onclick: renderLive })));
    });
  }
  function livePicker(root) {
    S.live.ui = null;
    clear(root).appendChild(el('h2', { text: 'Live' }));
    var box = el('div');
    root.appendChild(box);
    box.appendChild(el('p', { class: 'muted', text: 'Looking for open sessions…' }));
    listSessions().then(function (all) {
      clear(box);
      var open = all.filter(function (s) { return !s.ended; });
      if (open.length) {
        box.appendChild(el('p', { class: 'lead', text: 'Pick the session you are streaming.' }));
        open.forEach(function (s) {
          box.appendChild(el('button', { class: 'btn big pick', type: 'button', onclick: function () { S.live.id = s.id; store('live.id', s.id); renderLive(); } },
            el('b', { text: s.batch_name }), el('span', { text: formatName(s.format) + (s.started ? ' · started ' + when(s.started, true) : '') })));
        });
      }
      box.appendChild(el('div', { class: 'card empty' },
        el('p', { text: open.length ? 'Or start a new one: plan the rip, then press "Start a live session with this plan".'
          : 'No session is open. Plan the rip first, then press "Start a live session with this plan".' }),
        el('a', { class: 'btn primary big', href: '#plan', text: 'Go to Plan' })));
    }, function (e) {
      clear(box).appendChild(el('p', { class: 'err', text: errText(e) }));
      box.appendChild(el('button', { class: 'btn primary big', type: 'button', text: 'Try again', onclick: function () { livePicker(root); } }));
    });
  }
  function buildLive(root, s) {
    var isRun = s.format === 'rtyh_one_price';
    var unit = isRun ? 'Run' : s.format === 'pack_break' ? 'Slot' : s.format === 'type_break' ? 'Spot' : 'Pack';
    var ui = { id: s.id, isRun: isRun, unit: unit, rows: {} };
    S.live.ui = ui;

    ui.profit = el('div', { class: 'big-num', text: '—' });
    ui.vs = el('div', { class: 'vs', text: '' });
    ui.conn = el('span', { class: 'conn', text: '' });
    var head = el('div', { class: 'live-head' },
      el('div', { class: 'live-title' }, el('h2', { text: 'Live show' }), el('b', { text: s.batch_name }), el('span', { text: formatName(s.format) })),
      el('button', { class: 'btn small', type: 'button', text: 'Switch', onclick: function () { S.live.id = null; store('live.id', null); livePicker(root); } }));
    var liveSet = (s.batch || {}).set_code || '';
    var heroBg = el('div', { class: 'bg', 'aria-hidden': 'true' });
    var hero = el('div', { class: 'card live-hero' }, heroBg, ui.profitLabel = el('span', { class: 'k', text: 'Profit so far' }), ui.profit, ui.vs);
    loadArt(liveSet, function (st) {
      var c = artCards(st)[0], img = c ? safeArt(c.img) : st ? safeArt(st.set_image) : null;
      clear(heroBg);
      if (img) heroBg.style.backgroundImage = 'url("' + img + '")';
      else mural(heroBg, []);
    });

    // the sale row
    var lastPrice = store('live.price');
    ui.price = el('input', { type: 'text', inputmode: 'decimal', autocomplete: 'off', id: 'lprice', value: lastPrice || '', placeholder: '0.00', 'aria-label': unit + ' price' });
    ui.price.addEventListener('focus', function () { try { ui.price.select(); } catch (e) { /* older Safari */ } });
    ui.priceErr = el('p', { class: 'err', role: 'alert' });
    ui.newBuyer = true;
    var buyerBtn = el('button', { class: 'btn toggle', type: 'button', 'aria-pressed': 'true', onclick: function () {
      ui.newBuyer = !ui.newBuyer;
      buyerBtn.setAttribute('aria-pressed', String(ui.newBuyer));
      buyerBtn.textContent = ui.newBuyer ? 'New buyer' : 'Same buyer';
    }, text: 'New buyer' });
    ui.packsOpened = isRun ? el('input', { type: 'text', inputmode: 'numeric', autocomplete: 'off', id: 'lopened', value: '', placeholder: '0', 'aria-label': 'Packs opened in this run' }) : null;
    ui.sold = el('button', { class: 'btn go huge', type: 'button', text: unit + ' sold', onclick: function () {
      ui.priceErr.textContent = '';
      var p = parseMoney(ui.price.value);
      if (p.empty) { ui.priceErr.textContent = 'Type the price first, like 5.00'; ui.price.focus(); return; }
      if (p.msg) { ui.priceErr.textContent = p.msg; return; }
      if (p.value < 1) { ui.priceErr.textContent = 'The price must be at least $0.01.'; return; }
      var ev;
      if (isRun) {
        var n = parseWhole(ui.packsOpened.value);
        if (n.empty || n.msg || n.value < 1) { ui.priceErr.textContent = 'Type how many packs you opened in this run.'; ui.packsOpened.focus(); return; }
        ev = { type: 'run', price_cents: p.value, new_buyer: ui.newBuyer, packs_opened: n.value };
      } else {
        ev = { type: 'sale', price_cents: p.value, new_buyer: ui.newBuyer, packs: 1 };
      }
      store('live.price', ui.price.value);
      postEvent(ev, function () { if (isRun) ui.packsOpened.value = ''; }).catch(setSaleError);
    } });
    function setSaleError(e) { ui.priceErr.textContent = errText(e) + ' Check the latest entries before trying again.'; }
    var saleCard = el('div', { class: 'card live-sale' },
      el('div', { class: 'sale-row' + (isRun ? ' run' : '') },
        el('div', { class: 'inwrap price' }, el('span', { class: 'adorn', text: '$' }), ui.price),
        isRun ? el('div', { class: 'inwrap opened' }, ui.packsOpened, el('span', { class: 'adorn', text: 'packs' })) : null,
        buyerBtn),
      ui.priceErr, ui.sold,
      el('p', { class: 'help', text: 'The price stays for the next ' + unit.toLowerCase() + '. "Same buyer" means it ships with their earlier order.' }));

    // hits
    var rar = Array.isArray(s.params.hit_rarities) ? s.params.hit_rarities.filter(function (x) { return typeof x === 'string' && x; }) : [];
    if (!rar.length) {
      var tier = ((S.state.defaults || {}).hit_tiers || []).filter(function (t) { return t && t.id === s.params.hit_tier; })[0];
      var setInfo = setByCode((s.batch || {}).set_code), have = setInfo && Array.isArray(setInfo.rarities) ? rarityNames(setInfo.rarities) : [];
      if (tier && Array.isArray(tier.rarities)) rar = have.filter(function (x) { return tier.rarities.indexOf(x) >= 0; });
      if (!rar.length) rar = have.filter(function (x) { return !/^(common|rare|super rare)$/i.test(x); });
      rar = rar.slice(0, 5);
    }
    if (!rar.length) rar = ['Ultra Rare', 'Secret Rare', 'Starlight Rare'];
    var hitRow = el('div', { class: 'hit-row' });
    rar.concat(['Other hit']).forEach(function (r) {
      hitRow.appendChild(el('button', { class: 'btn hit ' + rarityClass(r), type: 'button', text: r, onclick: function () { hitFx(r, liveSet); postEvent({ type: 'hit', rarity: r }).catch(setSaleError); } }));
    });
    var hitCard = el('div', { class: 'card' }, el('span', { class: 'label', text: 'Hit! Tap the rarity' }), hitRow);

    // giveaway, refund, undo
    ui.undo = el('button', { class: 'btn undo', type: 'button', text: 'Undo', disabled: true, onclick: undoLast });
    var actions = el('div', { class: 'card' }, el('div', { class: 'row3' },
      el('button', { class: 'btn give', type: 'button', text: 'Giveaway', onclick: function () { giveawaySheet(s); } }),
      el('button', { class: 'btn refund', type: 'button', text: 'Refund', onclick: refundSheet }),
      ui.undo),
      ui.undoWhat = el('p', { class: 'help', text: '' }));

    ui.stats = {};
    var statBox = el('div', { class: 'kv live-stats' });
    [['packs_used', 'Packs used'], ['hits', 'Hits'], ['orders', 'Orders'], ['shipments', 'Shipments'],
      ['money_in_cents', 'Money in'], ['fees_cents', 'Fees'], ['costs_cents', 'Costs'], ['avg_sale_cents', 'Average sale']].forEach(function (k) {
      ui.stats[k[0]] = el('span', { class: 'v', text: '—' });
      statBox.appendChild(el('div', {}, el('span', { class: 'k', text: k[1] }), ui.stats[k[0]]));
    });
    ui.list = el('ol', { class: 'events' });
    ui.none = el('p', { class: 'muted', text: 'Nothing logged yet.' });

    var endBtn = el('button', { class: 'btn danger', type: 'button', text: 'End session' }), armed = false;
    endBtn.onclick = function () {
      if (!armed) { armed = true; endBtn.textContent = 'Tap again to end the session'; setTimeout(function () { armed = false; endBtn.textContent = 'End session'; }, 4000); return; }
      endBtn.disabled = true;
      api('POST', '/api/sessions/' + s.id + '/end', {}).then(function () {
        S.live.id = null; store('live.id', null); S.live.ui = null;
        toast('Session ended. It is saved in History.');
        refreshState().then(function () { go('history'); }, function () { go('history'); });
      }, function (e) { endBtn.disabled = false; toast(errText(e), true); });
    };

    ui.root = el('div', { class: 'live' }, head, hero, saleCard, hitCard, actions,
      el('div', { class: 'card' }, statBox, el('p', { class: 'est', text: 'The estimate is from simulated shows, so expect to run above or below it.' }), ui.conn),
      el('div', { class: 'card' }, el('span', { class: 'label', text: 'Latest first' }), ui.none, ui.list),
      el('div', { class: 'pad' }, endBtn));
    clear(root).appendChild(ui.root);
  }
  function applyLive(s, force) {
    var ui = S.live.ui;
    if (!ui || ui.id !== s.id) return;
    if (s.ended) { S.live.id = null; store('live.id', null); toast('This session was ended on another device.'); livePicker($('#tab-live')); return; }
    var sum = s.summary || {}, sig = JSON.stringify([sum, s.events.map(function (e) { return e.seq; })]);
    setConn(true);
    if (!force && sig === S.live.sig) return;
    S.live.sig = sig;
    S.live.data = s;
    ui.profit.textContent = money(sum.net_profit_cents);
    ui.profitLabel.textContent = isNum(sum.net_profit_cents) && sum.net_profit_cents < 0 ? 'Loss so far' : 'Profit so far';
    ui.profit.className = 'big-num ' + profitClass(sum.net_profit_cents);
    var diff = sum.difference_cents, est = sum.predicted_profit_so_far_cents;
    ui.vs.textContent = !isNum(est) ? 'No estimate saved for this session.'
      : 'Estimate by now ' + money(est) + (isNum(diff) ? (diff === 0 ? ' · right on it' : diff > 0 ? ' · ▲ ' + money(diff) + ' ahead' : ' · ▼ ' + money(-diff) + ' behind') : '');
    ui.vs.className = 'vs ' + (isNum(diff) && diff < 0 ? 'neg' : isNum(diff) && diff > 0 ? 'pos' : '');
    Object.keys(ui.stats).forEach(function (k) { ui.stats[k].textContent = /_cents$/.test(k) ? money(sum[k]) : num(sum[k]); });
    // the list: add new rows, drop undone ones, never rebuild what is already there
    var seen = {};
    s.events.forEach(function (e) {
      var key = String(e.seq);
      seen[key] = true;
      if (!ui.rows[key]) {
        ui.rows[key] = el('li', { class: 'ev ' + clean(e.type) }, el('span', { class: 't', text: clock(e.at) }), el('span', { text: describe(e) }));
        ui.list.insertBefore(ui.rows[key], ui.list.firstChild);
      }
    });
    Object.keys(ui.rows).forEach(function (key) { if (!seen[key]) { ui.list.removeChild(ui.rows[key]); delete ui.rows[key]; } });
    var last = s.events.length ? s.events[s.events.length - 1] : null;
    ui.none.hidden = !!last;
    ui.undo.disabled = !last;
    ui.undoWhat.textContent = last ? 'Undo removes the last entry: ' + describe(last) + '.' : '';
  }
  function setConn(ok) {
    var ui = S.live.ui;
    if (!ui) return;
    ui.conn.textContent = ok ? '● Saved on the PC' : '● No connection. Trying again…';
    ui.conn.className = 'conn ' + (ok ? 'ok' : 'off');
  }
  function busy(on) {
    S.live.posting = on;
    var ui = S.live.ui;
    if (ui) ui.root.classList.toggle('busy', on);
  }
  function postEvent(ev, after) {
    var ui = S.live.ui;
    if (!ui || S.live.posting) return Promise.resolve();
    busy(true);
    S.live.gen++;
    return api('POST', '/api/sessions/' + ui.id + '/events', { event: ev }).then(function (d) {
      ui.priceErr.textContent = '';
      toast('Saved: ' + describe(ev));
      if (navigator.vibrate) { try { navigator.vibrate(30); } catch (e) { /* not supported */ } }
      if (after) after();
      return reloadLive(d);
    }).then(function () { busy(false); }, function (e) { busy(false); toast('Not saved. ' + errText(e), true); throw e; });
  }
  // After a change the server may answer with the whole session or just "ok": use it or fetch.
  function reloadLive(d) {
    var ui = S.live.ui;
    if (!ui) return Promise.resolve();
    if (d && (d.events || (d.session && d.session.events)) && (d.summary || d.live_summary)) { applyLive(normSession(d), true); return Promise.resolve(); }
    return api('GET', '/api/sessions/' + ui.id).then(function (x) { applyLive(normSession(x), true); });
  }
  function undoLast() {
    var ui = S.live.ui, s = S.live.data;
    if (!ui || !s || !s.events.length || S.live.posting) return;
    var last = s.events[s.events.length - 1];
    busy(true);
    S.live.gen++;
    api('DELETE', '/api/sessions/' + ui.id + '/events/' + last.seq).then(function (d) {
      toast('Removed: ' + describe(last));
      return reloadLive(d);
    }).then(function () { busy(false); }, function (e) { busy(false); toast('Not removed. ' + errText(e), true); });
  }
  function giveawaySheet(s) {
    var b = s.batch || batchById(s.batch_id) || {};
    var prize = makeField({ key: 'prize', label: 'What the prize cost you', help: 'Starts at your cost per pack.', type: 'cents', required: true, min: 0 },
      isNum(b.cost_per_pack_cents) ? TYPES.cents.show(b.cost_per_pack_cents) : null);
    var alone = makeField({ key: 'alone', label: 'How it ships', type: 'choice', choices: [{ value: true, label: 'Alone (you pay a label)' }, { value: false, label: 'With their order' }], default: true }, null);
    openSheet('Giveaway', el('div', { class: 'fields one' }, prize.node, alone.node), 'Save giveaway', function () {
      var p = prize.read();
      if (!p.ok) return null;
      return postEvent({ type: 'giveaway', prize_cents: p.value, shipped_alone: alone.raw() === true });
    });
  }
  function refundSheet() {
    var ui = S.live.ui;
    var amt = makeField({ key: 'amt', label: 'Amount you gave back', type: 'cents', required: true, min: 1 }, ui && ui.price.value ? ui.price.value : null);
    var first = makeField({ key: 'new_buyer', label: 'New buyer (first purchase)', help: 'Tick it if this was the buyer\'s first purchase of the show: their shipping goes back to them too.', type: 'bool', default: false }, null);
    openSheet('Refund', el('div', { class: 'fields one' }, amt.node, first.node), 'Save refund', function () {
      var p = amt.read();
      if (!p.ok) return null;
      return postEvent({ type: 'refund', price_cents: p.value, new_buyer: first.raw() === true });
    });
  }
  function livePoll(force) {
    var ui = S.live.ui;
    if (S.tab !== 'live' || !ui || S.live.posting || document.hidden) return;
    var gen = S.live.gen;
    api('GET', '/api/sessions/' + ui.id).then(function (d) {
      if (gen !== S.live.gen || S.live.posting || S.live.ui !== ui) return; // something changed while we asked: the newer answer wins
      applyLive(normSession(d), !!force);
    }, function () { setConn(false); });
  }
  function liveTimer() {
    clearInterval(S.live.timer);
    S.live.timer = null;
    if (S.tab === 'live') S.live.timer = setInterval(livePoll, 3000);
  }

  /* ---------- History ---------- */
  function renderHistory() {
    var root = clear($('#tab-history'));
    root.appendChild(el('h2', { text: 'History' }));
    root.appendChild(el('p', { class: 'lead', text: 'Every session: what the estimate said and what really happened.' }));
    var box = el('div', {}, el('p', { class: 'muted', text: 'Loading…' }));
    var detail = el('div');
    root.appendChild(box);
    root.appendChild(detail);
    listSessions().then(function (all) {
      clear(box);
      if (!all.length) { box.appendChild(el('div', { class: 'card empty' }, el('p', { class: 'muted', text: 'No sessions yet. Start one from the Plan tab when you go live.' }))); return; }
      all.sort(function (a, b) { return String(b.started).localeCompare(String(a.started)); });
      var grid = el('div', { class: 'grid' });
      all.forEach(function (s) {
        var sum = s.summary || {};
        grid.appendChild(el('div', { class: 'card', 'data-show': s.id },
          el('h3', { text: s.batch_name }),
          el('p', { class: 'muted', text: formatName(s.format) + ' · ' + (when(s.started, true) || 'no date') + (s.ended ? '' : ' · still open') }),
          el('div', { class: 'kv' },
            el('div', {}, el('span', { class: 'k', text: 'Estimate (whole plan)' }), el('span', { class: 'v', text: money(s.predicted) })),
            el('div', {}, el('span', { class: 'k', text: 'Real profit' }), el('span', { class: 'v ' + profitClass(s.real), text: profitWords(s.real) })),
            isNum(sum.difference_cents) ? el('div', {}, el('span', { class: 'k', text: 'Against the estimate for the packs used' }),
              el('span', { class: 'v', text: sum.difference_cents >= 0 ? money(sum.difference_cents) + ' ahead' : money(-sum.difference_cents) + ' behind' })) : null),
          el('div', { class: 'row' },
            el('button', { class: 'btn', type: 'button', text: 'Details', onclick: function () { sessionDetail(detail, s.id); } }),
            MOCK ? null : el('a', { class: 'btn', href: '/api/sessions/' + encodeURIComponent(s.id) + '/csv', download: 'ygomath-session-' + s.id + '.csv', text: 'Export CSV' }),
            s.ended ? null : el('button', { class: 'btn primary', type: 'button', text: 'Open in Live', onclick: function () { S.live.id = s.id; store('live.id', s.id); go('live'); } }))));
      });
      box.appendChild(grid);
    }, function (e) { retry(box, e, renderHistory); });

    var codes = [];
    batches().forEach(function (b) { if (b.set_code && codes.indexOf(b.set_code) < 0) codes.push(b.set_code); });
    if (codes.length) {
      var tune = el('div', { class: 'card' }, el('h3', { text: 'What your packs really sell for' }),
        el('p', { class: 'help', text: 'After 5 real sales of a set, your own prices replace the starting guess on the Plan tab.' }));
      root.appendChild(tune);
      codes.forEach(function (code) {
        var line = el('p', { text: (setByCode(code) ? setByCode(code).name : code) + ': …' });
        tune.appendChild(line);
        api('GET', '/api/tuning?set_code=' + encodeURIComponent(code)).then(function (t) {
          var name = setByCode(code) ? setByCode(code).name : code;
          t = t || {};
          line.textContent = isNum(t.typical_cents) && isNum(t.n) && t.n >= 5
            ? name + ': low ' + money(t.low_cents) + ', typical ' + money(t.typical_cents) + ', high ' + money(t.high_cents) + ' per pack, from ' + num(t.n) + ' sales.'
            : name + ': ' + clean(t.reason || 'not enough real sales yet (needs 5).');
        }, function () { line.textContent = (setByCode(code) ? setByCode(code).name : code) + ': could not load.'; });
      });
    }
  }
  function sessionDetail(box, id) {
    clear(box).appendChild(el('p', { class: 'muted', text: 'Loading…' }));
    api('GET', '/api/sessions/' + id).then(function (d) {
      var s = normSession(d), sum = s.summary || {};
      var ol = el('ol', { class: 'events' });
      s.events.forEach(function (e) { ol.appendChild(el('li', { class: 'ev' }, el('span', { class: 't', text: clock(e.at) }), el('span', { text: describe(e) }))); });
      clear(box).appendChild(el('div', { class: 'card' },
        el('h3', { text: s.batch_name + ', ' + formatName(s.format) }),
        el('table', { class: 'tbl' }, el('tbody', {},
          tr('Money in', money(sum.money_in_cents)), tr('Whatnot fees', money(sum.fees_cents)), tr('Costs', money(sum.costs_cents)),
          tr('Real profit', profitWords(sum.net_profit_cents), 'head total'),
          tr('Estimate for the packs used', money(sum.predicted_profit_so_far_cents)),
          tr('Packs used', num(sum.packs_used)), tr('Hits', num(sum.hits)), tr('Orders', num(sum.orders)), tr('Average sale', money(sum.avg_sale_cents)))),
        s.prediction && s.prediction.summary ? el('p', { class: 'help', text: 'The estimate at the start: ' + s.prediction.summary }) : null,
        el('p', { class: 'help', text: 'Worked out with the fee rates saved when this session started.' }),
        s.events.length ? ol : el('p', { class: 'muted', text: 'Nothing was logged.' })));
      focusOn(box);
    }, function (e) { retry(box, e, function () { sessionDetail(box, id); }); });
  }

  /* ---------- Settings ---------- */
  var HELP = 'https://help.whatnot.com/hc/en-us/articles/';
  var FEE_FIELDS = [
    { key: 'commission_bps', label: 'Whatnot commission', help: 'Taken from the item price. 8% is the standard card tier.', type: 'bps', min: 0, max: 10000, src: HELP + '4847069165965-Whatnot-seller-fees' },
    { key: 'commission_cap_cents', label: 'No commission above this much on one order', help: '0 = no limit.', type: 'cents', min: 0, src: HELP + '27912945518733-Reduced-Commission-on-High-Value-Orders' },
    { key: 'processing_bps', label: 'Payment processing', help: 'On everything the buyer paid: item, shipping and tax.', type: 'bps', min: 0, max: 10000, src: HELP + '4847069165965-Whatnot-seller-fees' },
    { key: 'processing_fixed_cents', label: 'Processing fixed fee', help: 'The flat part of the processing fee.', type: 'cents', min: 0, src: HELP + '4847069165965-Whatnot-seller-fees' },
    { key: 'fixed_fee_mode', label: 'The fixed fee is charged', help: 'Whatnot\'s pages point to every pack won. Check two orders from one buyer in Seller Hub to be sure.', type: 'choice', choices: ['per_order', 'per_buyer'], src: HELP + '36772664621837-Seller-Weekly-Orders-Report' },
    { key: 'fee_tax_bps', label: 'Sales tax on the processing fee', help: 'Texas: your local rate × 0.8 (Houston 8.25% gives 6.6%).', type: 'bps', min: 0, max: 10000, src: HELP + '32083195713421-Taxes-on-Whatnot-commissions-and-fees' },
    { key: 'buyer_tax_bps', label: 'Buyer\'s sales tax', help: 'Only moves the processing fee by a few cents.', type: 'bps', min: 0, max: 10000, src: HELP + '4847069165965-Whatnot-seller-fees' },
    { key: 'buyer_shipping_cents', label: 'Shipping the buyer pays on their first purchase', help: 'Ground Advantage under 4 oz is $4.47.', type: 'cents', min: 0, src: HELP + '46768886074765-Shipping-for-sellers-in-the-US' },
    { key: 'seller_shipping_cents', label: 'Shipping you pay per shipment', help: '0 unless you run free-shipping shows.', type: 'cents', min: 0, src: HELP + '46768886074765-Shipping-for-sellers-in-the-US' },
    { key: 'supplies_cents', label: 'Your supplies per shipment', help: 'Top loader, envelope, tape.', type: 'cents', min: 0 },
    { key: 'giveaway_label_cents', label: 'Label for a giveaway that ships alone', help: 'You pay this label. The exact price is not confirmed by Whatnot.', type: 'cents', min: 0, src: HELP + '11329417780365-About-giveaways-on-Whatnot' }
  ];
  function renderSettings() {
    var root = clear($('#tab-settings')), st = S.state || {}, fees = st.fees || {}, settings = st.settings || {};
    root.appendChild(el('h2', { text: 'Settings' }));

    // fees
    var sources = (st.defaults && st.defaults.fees) || st.fee_sources || {};
    var card = el('div', { class: 'card', id: 'fees' }, el('h3', { text: 'Whatnot fees' }));
    if (st.fees_warning) {
      card.appendChild(el('p', { class: 'warnbox', text: '⚠ These fees were last checked ' + (isNum(st.fees_age_days) ? num(st.fees_age_days) + ' days ago' : 'a while ago') + '. Open the source links, compare, then press the button below.' }));
    }
    card.appendChild(el('p', { class: 'muted', text: 'Last checked: ' + (fees.checked_on ? when(fees.checked_on) : 'never') + (isNum(st.fees_age_days) ? ' (' + num(st.fees_age_days) + ' days ago)' : '') + '. Old sessions keep the rates they started with.' }));
    var fields = [], grid = el('div', { class: 'fields' });
    FEE_FIELDS.forEach(function (p) {
      var spec = Object.assign({}, p, { default: fees[p.key] != null ? fees[p.key] : (p.type === 'choice' ? 'per_order' : 0) });
      var f = makeField(spec, null);
      var so = sources[p.key], url = so && typeof so === 'object' ? (so.url || so.source) : (typeof so === 'string' ? so : p.src);
      var date = so && typeof so === 'object' && (so.date || so.read_on) ? so.date || so.read_on : fees.checked_on;
      var unsure = so && typeof so === 'object' && so.confirmed === false;
      if (url && /^https?:\/\//.test(url)) {
        f.node.appendChild(el('p', { class: 'src' }, el('a', { href: url, target: '_blank', rel: 'noopener noreferrer', text: 'Source: Whatnot help page' }),
          (date ? ', read ' + when(date) : '') + (unsure ? '. Whatnot does not state this exact number.' : '')));
      } else {
        f.node.appendChild(el('p', { class: 'src', text: 'Your own number.' }));
      }
      fields.push(f);
      grid.appendChild(f.node);
    });
    Object.keys(fees).forEach(function (k) {
      if (fields.some(function (f) { return f.key === k; }) || k === 'fee_check_days' || k === 'checked_on') return;
      var d = sources[k], type = /_bps$/.test(k) ? 'bps' : /_cents$/.test(k) ? 'cents' : null;
      if (!type || !isNum(fees[k])) return;
      var f = makeField({ key: k, label: (d && d.label) || words(k.replace(/_bps$|_cents$/, '')), help: d && d.help, type: type, min: 0, max: type === 'bps' ? 10000 : undefined, default: fees[k] }, null);
      if (d && typeof d.source === 'string' && /^https?:\/\//.test(d.source)) {
        f.node.appendChild(el('p', { class: 'src' }, el('a', { href: d.source, target: '_blank', rel: 'noopener noreferrer', text: 'Source: Whatnot help page' }), d.read_on ? ', read ' + when(d.read_on) : ''));
      }
      fields.push(f);
      grid.appendChild(f.node);
    });
    var days = makeField({ key: 'fee_check_days', label: 'Remind me to re-check fees after this many days', type: 'int', min: 1, max: 3650,
      default: isNum(settings.fee_check_days) ? settings.fee_check_days : isNum(fees.fee_check_days) ? fees.fee_check_days : 30 }, null);
    grid.appendChild(days.node);
    card.appendChild(grid);
    var err = el('p', { class: 'err', role: 'alert' });
    var save = el('button', { class: 'btn primary big', type: 'button', text: 'Save fees', onclick: function () {
      err.textContent = '';
      var out = {}, ok = true, k;
      for (k in fees) if (Object.prototype.hasOwnProperty.call(fees, k)) out[k] = fees[k];
      fields.forEach(function (f) { var r = f.read(); if (!r.ok) ok = false; else if (!r.omit) out[f.key] = r.value; });
      var d = days.read();
      if (!ok || !d.ok) { err.textContent = 'Fix the marked fields first.'; return; }
      out.fee_check_days = d.value;
      save.disabled = true;
      api('PUT', '/api/settings', { fees: out, fee_check_days: d.value }).then(function () { toast('Fees saved. New plans and sessions use them.'); return refreshState(); })
        .then(function () { renderSettings(); }, function (e) { save.disabled = false; err.textContent = errText(e); });
    } });
    var checked = el('button', { class: 'btn big', type: 'button', text: 'Mark fees as checked', onclick: function () {
      checked.disabled = true;
      api('POST', '/api/settings/fees-checked', {}).then(function () { toast('Thanks. The reminder is reset.'); return refreshState(); })
        .then(function () { renderSettings(); }, function (e) { checked.disabled = false; err.textContent = errText(e); });
    } });
    card.appendChild(err);
    card.appendChild(el('div', { class: 'row2' }, checked, save));
    root.appendChild(card);

    // per-set: prices and pull rates
    if (sets().length) {
      var pick = el('select', { class: 'bigsel', 'aria-label': 'Set' });
      sets().forEach(function (s) { pick.appendChild(el('option', { value: s.code, text: s.name + ' (' + s.code + ')' })); });
      var keep = store('settings.set');
      if (keep && setByCode(keep)) pick.value = keep;
      var priceBox = el('div', { id: 'market' }), rateBox = el('div', { id: 'odds' });
      pick.onchange = function () { store('settings.set', pick.value); drawPrices(priceBox, pick.value); drawRates(rateBox, pick.value); };
      root.appendChild(el('div', { class: 'card', id: 'price-set' }, el('h3', { text: 'Prices and pull rates' }), el('label', { class: 'label', text: 'Set' }), pick));
      root.appendChild(priceBox);
      root.appendChild(rateBox);
      drawPrices(priceBox, pick.value);
      drawRates(rateBox, pick.value);
    }

    // phone
    var phone = settings.phone || st.phone || null;
    if (phone && typeof phone === 'object') {
      var pcard = el('div', { class: 'card', id: 'phone-setup' }, el('h3', { text: 'Phone' }));
      var purl = phone.url || '';
      if (purl) {
        pcard.appendChild(el('p', {}, 'On your iPhone, with Tailscale on, open in Safari: ', el('b', { class: 'addr', text: purl })));
        pcard.appendChild(el('p', { class: 'help', text: 'Then tap Share, then "Add to Home Screen": YGOMath opens like an app, full screen, with its own icon.' }));
      } else {
        pcard.appendChild(el('p', { class: 'muted', text: phone.note || 'The phone page is off. It needs Tailscale running on this PC.' }));
      }
      if (phone.pin) {
        pcard.appendChild(el('p', {}, 'PIN: ', el('b', { class: 'pin', text: phone.pin })));
        var perr = el('p', { class: 'err', role: 'alert' }), parmed = false;
        var pbtn = el('button', { class: 'btn', type: 'button', text: 'Make a new PIN' });
        pbtn.onclick = function () {
          if (!parmed) { parmed = true; pbtn.textContent = 'Tap again: every phone must log in again'; setTimeout(function () { parmed = false; pbtn.textContent = 'Make a new PIN'; }, 4000); return; }
          pbtn.disabled = true;
          api('POST', '/api/settings/new-pin', {}).then(function () { toast('New PIN made.'); return refreshState(); })
            .then(function () { renderSettings(); }, function (e) { pbtn.disabled = false; perr.textContent = errText(e); });
        };
        pcard.appendChild(perr);
        pcard.appendChild(pbtn);
      } else if (settings.client === 'phone') {
        pcard.appendChild(el('p', { class: 'muted', text: 'The PIN is only shown on the PC.' }));
      }
      root.appendChild(pcard);
    }
    var sections = el('div', { class: 'tools settings-links' });
    [['Fees', '#fees'], ['Prices', '#price-set'], ['Pull rates', '#odds'], ['Phone', '#phone-setup']].forEach(function (pair) {
      if ($(pair[1], root)) add(sections, action(pair[0], null, function () { focusOn($(pair[1], root)); }, 'btn small'));
    });
    $('h2', root).after(sections);
    root.appendChild(el('p', { class: 'muted pad', text: 'YGOMath ' + clean(st.version || '') + (MOCK ? ' · test data (mock mode)' : '') }));
  }
  function drawPrices(box, code) {
    clear(box);
    var card = el('div', { class: 'card' }, el('h3', { text: 'Prices' }), el('p', { class: 'muted', text: 'Loading…' }));
    box.appendChild(card);
    function fill(d, note) {
      var list = Array.isArray(d) ? d : (d && d.prices) || [];
      clear(card).appendChild(el('h3', { text: 'Prices' }));
      card.appendChild(el('p', { class: 'help', text: 'Market prices from TCGplayer through TCGCSV (a free daily copy), or typed by you. Each has its date.' }));
      if (note) card.appendChild(el('p', { class: note.bad ? 'err' : 'muted', text: note.text }));
      if (!list.length) card.appendChild(el('p', { class: 'muted', text: 'No prices saved for this set yet.' }));
      else {
        var tb = el('tbody');
        list.forEach(function (p) {
          tb.appendChild(el('tr', {}, el('th', { scope: 'row' }, p.name || p.product || words(p.kind || 'item'), el('span', { class: 'sub', text: [p.kind ? words(p.kind) : '', p.source || '', when(p.taken_at)].filter(Boolean).join(' · ') })),
            el('td', { class: 'n', text: money(p.market_cents) })));
        });
        card.appendChild(el('table', { class: 'tbl' }, el('thead', {}, el('tr', {}, el('th', { text: 'Product' }), el('th', { class: 'n', text: 'Market price' }))), tb));
      }
      var upd = el('button', { class: 'btn', type: 'button', text: 'Update prices', onclick: function () {
        upd.disabled = true;
        upd.textContent = 'Updating…';
        api('POST', '/api/prices/update', { set_code: code }).then(function (r) {
          toast('Prices are up to date.');
          return r && (r.prices || Array.isArray(r)) ? fill(r) : load();
        }, function (e) { load({ bad: true, text: errText(e) }); });
      } });
      var name = el('input', { type: 'text', maxlength: '80', placeholder: 'e.g. Booster pack', 'aria-label': 'Product name' });
      var kind = el('select', { 'aria-label': 'Kind' });
      ['pack', 'box', 'case', 'tin', 'other'].forEach(function (k) { kind.appendChild(el('option', { value: k, text: words(k) })); });
      var price = makeField({ key: 'market_cents', label: 'Price', type: 'cents', required: true, min: 0 }, null);
      var merr = el('p', { class: 'err', role: 'alert' });
      var addBtn = el('button', { class: 'btn', type: 'button', text: 'Save my price', onclick: function () {
        merr.textContent = '';
        var p = price.read();
        if (!name.value.trim()) { merr.textContent = 'Type the product name.'; return; }
        if (!p.ok) return;
        addBtn.disabled = true;
        api('PUT', '/api/prices/manual', { set_code: code, kind: kind.value, name: name.value.trim(), market_cents: p.value }).then(function () { toast('Price saved.'); load(); },
          function (e) { addBtn.disabled = false; merr.textContent = errText(e); });
      } });
      card.appendChild(el('div', { class: 'row' }, upd));
      card.appendChild(el('details', { class: 'more' }, el('summary', { text: 'Type a price yourself' }),
        el('div', { class: 'fields' }, el('div', { class: 'field' }, el('span', { class: 'label', text: 'Product' }), name), el('div', { class: 'field' }, el('span', { class: 'label', text: 'Kind' }), kind), price.node),
        merr, addBtn));
    }
    function load(note) {
      return api('GET', '/api/prices?set_code=' + encodeURIComponent(code)).then(function (d) { fill(d, note); },
        function (e) { retry(card, e, function () { drawPrices(box, code); }); });
    }
    load();
  }
  function drawRates(box, code) {
    clear(box);
    var card = el('div', { class: 'card' }, el('h3', { text: 'Pull rates' }), el('p', { class: 'muted', text: 'Loading…' }));
    box.appendChild(card);
    delete rateCache[code];
    loadRates(code, function (e) {
      retry(card, e, function () { drawRates(box, code); });
    }).then(function (list) {
      if (!list) return;
      clear(card).appendChild(el('h3', { text: 'Pull rates · ' + code }));
      card.appendChild(el('p', { class: 'help', text: 'How often each rarity shows up. A count per box (for hits that come a steady number per box), a chance per pack (for rare chases), or both. Konami publishes no odds for core sets, so most of these come from box tallies.' }));
      var rows = [], wrap = el('div', { class: 'rates' });
      function addRow(r) {
        r = r || { rarity: '', per_pack: null, per_box: null, source: 'typed by you', confirmed: false };
        var nameIn = el('input', { type: 'text', maxlength: '60', value: r.rarity || '', placeholder: 'Rarity name', 'aria-label': 'Rarity' });
        var perBox = makeField({ key: 'per_box', label: 'Per box', type: 'float', min: 0 }, isNum(r.per_box) ? TYPES.float.show(r.per_box) : null);
        var perPack = makeField({ key: 'per_pack', label: 'Chance per pack', type: 'prob' }, isNum(r.per_pack) ? TYPES.prob.show(r.per_pack) : null);
        var src = r.source && /^https?:\/\//.test(r.source) ? el('a', { href: r.source, target: '_blank', rel: 'noopener noreferrer', text: 'Source' }) : el('span', { text: r.source ? 'Source: ' + r.source : 'No source' });
        var row = el('div', { class: 'rate' },
          el('div', { class: 'field' }, el('span', { class: 'label', text: 'Rarity' }), nameIn), perBox.node, perPack.node,
          el('p', { class: 'src' }, el('span', { class: 'flag ' + (r.confirmed ? 'yes' : 'no'), text: r.confirmed ? '✓ Official odds' : '? Community tally, not confirmed' }), ' · ', src, r.text ? ' · ' + r.text : ''));
        rows.push({ orig: r, nameIn: nameIn, perBox: perBox, perPack: perPack });
        wrap.appendChild(row);
      }
      list.forEach(addRow);
      if (!list.length) card.appendChild(el('p', { class: 'warnbox', text: 'No pull rates are saved for this set. Rip til you hit will ask for your own hit chance, or add rarities here.' }));
      card.appendChild(wrap);
      var err = el('p', { class: 'err', role: 'alert' });
      var save = el('button', { class: 'btn primary', type: 'button', text: 'Save pull rates', onclick: function () {
        err.textContent = '';
        var out = [], ok = true;
        rows.forEach(function (rw) {
          var name = rw.nameIn.value.trim(), b = rw.perBox.read(), p = rw.perPack.read();
          if (!b.ok || !p.ok) { ok = false; return; }
          if (!name) return; // an empty name removes the row
          var o = {}, k;
          for (k in rw.orig) if (Object.prototype.hasOwnProperty.call(rw.orig, k)) o[k] = rw.orig[k];
          o.rarity = name;
          var nb = b.omit ? null : b.value, np = p.omit ? null : p.value;
          // keep the saved number unless it was really retyped (the box shows it rounded)
          var sameB = same(nb, rw.orig.per_box, 1e-4), sameP = same(np, rw.orig.per_pack, 1e-6);
          o.per_box = sameB ? (rw.orig.per_box == null ? null : rw.orig.per_box) : nb;
          o.per_pack = sameP ? (rw.orig.per_pack == null ? null : rw.orig.per_pack) : np;
          if ((!sameB || !sameP) && rw.orig.rarity) { o.source = 'changed by you'; o.confirmed = false; }
          out.push(o);
        });
        if (!ok) { err.textContent = 'Fix the marked fields first.'; return; }
        save.disabled = true;
        api('PUT', '/api/pullrates/' + encodeURIComponent(code), { rarities: out }).then(function () { toast('Pull rates saved.'); delete rateCache[code]; return refreshState(); })
          .then(function () { drawRates(box, code); }, function (e) { save.disabled = false; err.textContent = errText(e); });
      } });
      card.appendChild(err);
      var back = el('button', { class: 'btn', type: 'button', text: 'Back to the built-in rates' }), barmed = false;
      back.onclick = function () {
        if (!barmed) { barmed = true; back.textContent = 'Tap again to drop your changes'; setTimeout(function () { barmed = false; back.textContent = 'Back to the built-in rates'; }, 4000); return; }
        back.disabled = true;
        api('PUT', '/api/pullrates/' + encodeURIComponent(code), { reset: true }).then(function () { toast('Built-in rates are back.'); return refreshState(); })
          .then(function () { drawRates(box, code); }, function (e) { back.disabled = false; err.textContent = errText(e); });
      };
      var sInfo = setByCode(code);
      card.appendChild(el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', text: 'Add a rarity', onclick: function () { addRow(null); } }), save,
        sInfo && (sInfo.overridden || sInfo.override_updated) ? back : null));
    });
  }

  // ---- Surprise: price a Surprise Set from what its items cost
  var surpriseState = { view: null };
  function renderSurprise() {
    var root = clear($('#tab-surprise'));
    root.appendChild(el('h2', { text: 'Surprise set' }));
    root.appendChild(el('p', { class: 'lead', text: 'List what goes in the set and what each item cost you. YGOMath works out the price per pull after Whatnot\'s fees, and shows what each item does to your result.' }));
    add(root, el('div', { class: 'tools' },
      action('Add items', 'plus', function () { focusOn($('#set-add')); }, 'btn small'),
      action('Build from a price', 'surprise', function () { focusOn($('#set-build')); }, 'btn small')));
    var box = el('div', { class: 'set-layout' }, el('p', { class: 'loading', text: 'Opening your set…' })), err = el('p', { class: 'err', role: 'alert' });
    root.appendChild(err);
    root.appendChild(box);

    function save(change, done) {
      api('PUT', '/api/surprise', change).then(function (v) { surpriseState.view = v; draw(); if (done) done(); }, function (e) { toast(errText(e), true); });
    }
    function items() { return (surpriseState.view.set.items || []).map(function (x) { return { name: x.name, qty: x.qty, paid_cents: x.paid_cents, market_cents: x.market_cents }; }); }
    function addItem(it, done) {
      var list = items(), same = null;
      list.forEach(function (x) { if (x.name === it.name && x.paid_cents === it.paid_cents && x.market_cents === it.market_cents) same = x; });
      if (same) same.qty += it.qty; else list.push(it);
      save({ items: list }, function () { toast('Added ' + it.qty + ' x ' + it.name + '.'); if (done) done(); });
    }
    function signed(c) { return (c > 0 ? '+' : '') + money(c); }
    function numIn(cls, label, value, mode, ph) { return el('input', { type: 'text', inputmode: mode || 'decimal', class: cls, 'aria-label': label, value: value == null ? '' : value, placeholder: ph || '' }); }
    function inl(label, input) { return el('label', { class: 'inl' }, el('span', { text: label }), input); }

    function draw() {
      clear(box);
      var v = surpriseState.view, st = v.set, r = v.result;
      if (r.pulls) box.appendChild(priceCard(st, r));
      else box.appendChild(el('div', { class: 'card empty' }, icon('surprise'), el('h3', { text: 'Your set is empty' }),
        el('p', { text: 'Add packs, cards or other items to see a price per pull. Or start with a price to work out the mix.' }),
        action('Add the first item', 'plus', function () { focusOn($('#set-add')); }, 'btn primary')));
      box.appendChild(builderCard(v));
      box.appendChild(addCard(v));
      if (r.pulls) {
        box.appendChild(itemsCard(st, r));
        if ((r.partial || []).length) box.appendChild(partialCard(r));
        if (r.private) box.appendChild(privateCard(r));
        box.appendChild(checklistCard(st));
      }
      box.appendChild(rulesCard(r));
    }

    function priceCard(st, r) {
      var c = el('div', { class: 'card pulls-total' },
        el('span', { class: 'label', text: r.price_from === 'yours' ? 'Your price per pull' : 'Price per pull' }),
        el('div', { class: 'big', text: r.price_cents == null ? 'none' : money(r.price_cents) }),
        el('p', { class: 'sset-text', text: r.text }));
      (r.warnings || []).forEach(function (w) { c.appendChild(el('p', { class: 'warn-line', text: w })); });
      if (r.price_cents == null) return c;
      var pp = r.per_pull, so = r.sold_out, goalPct = Math.round(r.settings.target_bps / 100);
      c.appendChild(el('table', { class: 'tbl' }, el('tbody', {},
        tr('Pulls in the set', num(r.pulls)),
        tr('The set cost you', money(r.cost_cents) + ' (' + money(pp.cost_cents) + ' a pull)'),
        tr('Break-even price', r.break_even_cents == null ? 'none' : money(r.break_even_cents)),
        tr('Price for ' + goalPct + '% profit', r.target_cents == null ? 'none' : money(r.target_cents)),
        tr('Whatnot fees a pull', '-' + money(pp.fees_cents)),
        pp.shipping_cents ? tr('Your shipping a pull', '-' + money(pp.shipping_cents)) : null,
        tr('You keep a pull', money(pp.net_cents)),
        tr('Sold out: sales', money(so.sales_cents)),
        tr('Sold out: profit', signed(so.profit_cents) + (isNum(so.profit_bps) ? ' (' + Math.round(so.profit_bps / 100) + '% of cost)' : ''), 'head'))));
      if (r.pulls_to_cover != null) c.appendChild(el('p', { class: 'help', text: 'The whole set is paid for once ' + num(r.pulls_to_cover) + ' of ' + num(r.pulls) + ' pulls sell.' }));
      if (r.price_from === 'suggested') c.appendChild(el('p', { class: 'help', text: 'Suggested: the ' + goalPct + '% price rounded up to a whole dollar.' }));
      var own = numIn('num-m', 'Your price per pull', st.price_cents != null ? TYPES.cents.show(st.price_cents) : '', 'decimal', TYPES.cents.show(r.suggested_cents || 0));
      var goal = numIn('num-s', 'Profit you want in percent', String(goalPct), 'numeric');
      var per = numIn('num-s', 'Pulls per buyer', String(r.settings.pulls_per_buyer), 'decimal');
      var e = el('p', { class: 'err', role: 'alert' });
      c.appendChild(el('div', { class: 'bulkrow' }, inl('Your price $', own), inl('Profit you want %', goal), inl('Pulls per buyer', per),
        el('button', { class: 'btn small primary', type: 'button', text: 'Work it out', onclick: function () {
          var body = { price_cents: null };
          if (own.value.trim()) { var m = parseMoney(own.value); if (m.msg || !(m.value >= 1)) { e.textContent = 'Type a price like 5.00, or leave it empty for the suggested price.'; return; } body.price_cents = m.value; }
          var g = parseWhole(goal.value); if (g.msg || g.value > 1000) { e.textContent = 'Profit you want: a whole percent, 0 to 1000.'; return; }
          var pb = parseFloat(per.value); if (!(pb >= 1)) { e.textContent = 'Pulls per buyer: 1 or more (1.5 is fine).'; return; }
          body.target_bps = g.value * 100; body.pulls_per_buyer = pb;
          save(body);
        } })));
      c.appendChild(e);
      c.appendChild(el('p', { class: 'help', text: 'Leave your price empty to get the suggested one. Pulls per buyer: someone who takes several pays shipping once, so Whatnot\'s cut per pull is a little lower.' }));
      return c;
    }

    function builderCard(v) {
      var bs = v.sources.batches || [], goalPct = Math.round(v.result.settings.target_bps / 100);
      var c = el('div', { class: 'card pulls-add sset-add', id: 'set-build' }, el('h3', { text: 'Build it from a starting price' }));
      c.appendChild(el('p', { class: 'help', text: 'Say what a pull starts at, the big item and what the other pulls are. YGOMath works out how many of the others it takes per big item, like 30 packs to 1 box.' }));
      var price = numIn('num-m', 'Starting price per pull', store('surprise.start') || '5.00', 'decimal', '5.00');
      var top = el('select', { 'aria-label': 'The big item' }), fil = el('select', { 'aria-label': 'The other pulls' });
      bs.forEach(function (b) { if (b.unit) top.appendChild(el('option', { value: String(b.id), text: b.name + ' ' + b.unit + ' (' + num(b.packs_per_box) + ' packs, cost you ' + money(b.cost_per_box_cents) + ')' })); });
      top.appendChild(el('option', { value: 'other', text: 'Something else' }));
      if (bs.length > 1) fil.appendChild(el('option', { value: 'all', text: 'Compare the packs of all my batches' }));
      bs.forEach(function (b) { fil.appendChild(el('option', { value: String(b.id), text: b.name + ' pack (cost you ' + money(b.cost_per_pack_cents) + ')' })); });
      fil.appendChild(el('option', { value: 'other', text: 'Something else' }));
      var tn = el('input', { type: 'text', placeholder: 'Big item, like a sealed tin', 'aria-label': 'Big item name' }), tc = numIn('num-m', 'What the big item cost you', '', 'decimal', '0.00');
      var fn = el('input', { type: 'text', placeholder: 'Other pulls, like a holo card', 'aria-label': 'Other pulls name' }), fc = numIn('num-m', 'What one of them cost you', '', 'decimal', '0.00');
      var tq = numIn('num-s', 'How many big items', '1', 'numeric');
      var topOther = el('div', {}, tn, el('div', { class: 'bulkrow' }, inl('Cost you $', tc)));
      var filOther = el('div', {}, fn, el('div', { class: 'bulkrow' }, inl('Cost you each $', fc)));
      function show() { topOther.hidden = top.value !== 'other'; filOther.hidden = fil.value !== 'other'; }
      top.onchange = fil.onchange = show;
      var out = el('div'), e = el('p', { class: 'err', role: 'alert' });
      function batch(id) { return bs.filter(function (b) { return String(b.id) === id; })[0]; }
      function typed(nameEl, costEl, what) {
        var m = parseMoney(costEl.value);
        if (!nameEl.value.trim()) { e.textContent = 'Give ' + what + ' a name.'; return null; }
        if (!costEl.value.trim() || m.msg) { e.textContent = 'Type what ' + what + ' cost you, like 2.50.'; return null; }
        return { name: nameEl.value.trim(), paid_cents: m.value, market_cents: null };
      }
      function packOf(b) { return { name: b.name + ' pack', paid_cents: b.cost_per_pack_cents, market_cents: isNum(b.market_pack_cents) ? b.market_pack_cents : null }; }
      c.appendChild(el('div', { class: 'bulkrow' }, inl('A pull starts at $', price), inl('Big items', tq)));
      c.appendChild(el('span', { class: 'label', text: 'The big item' }));
      c.appendChild(top); c.appendChild(topOther);
      c.appendChild(el('span', { class: 'label', text: 'The other pulls' }));
      c.appendChild(fil); c.appendChild(filOther);
      c.appendChild(el('button', { class: 'btn primary', type: 'button', text: 'Work out the rate', onclick: function () {
        e.textContent = '';
        var pm = parseMoney(price.value), q = parseWhole(tq.value), t, fs;
        if (!price.value.trim() || pm.msg || !(pm.value >= 1)) { e.textContent = 'Type the starting price, like 5.00.'; return; }
        if (q.msg || !(q.value >= 1) || q.value > 50) { e.textContent = 'Big items: 1 to 50.'; return; }
        if (top.value === 'other') t = typed(tn, tc, 'the big item');
        else { var tb = batch(top.value); t = { name: tb.name + ' ' + tb.unit, paid_cents: tb.cost_per_box_cents, market_cents: isNum(tb.market_box_cents) ? tb.market_box_cents : null }; }
        if (!t) return;
        if (fil.value === 'other') { var one = typed(fn, fc, 'the other pulls'); if (!one) return; fs = [one]; }
        else if (fil.value === 'all') fs = bs.map(packOf);
        else fs = [packOf(batch(fil.value))];
        store('surprise.start', price.value.trim());
        clear(out).appendChild(el('p', { class: 'loading', text: 'Working out the mix…' }));
        api('POST', '/api/surprise/suggest', { price_cents: pm.value, top: t, top_qty: q.value, fillers: fs }).then(function (res) { showRates(res, pm.value); }, function (err2) { clear(out); e.textContent = errText(err2); });
      } }));
      c.appendChild(e);
      c.appendChild(out);
      show();
      function showRates(res, startCents) {
        clear(out);
        (res.rows || []).forEach(function (row, i) {
          out.appendChild(el('h4', { text: (res.rows.length > 1 ? (i + 1) + '. ' : '') + row.filler.name }));
          out.appendChild(el('p', { class: row.possible ? 'sset-text' : 'warn-line', text: row.text }));
          (row.options || []).forEach(function (o) {
            var label = o.goal_bps === 0 ? 'Break even' : Math.round(o.goal_bps / 100) + '% profit' + (o.goal_bps === res.target_bps ? ' (your goal)' : '');
            if (!o.fillers) { if (row.possible) out.appendChild(el('p', { class: 'help', text: label + ': not reachable at this price with this filler.' })); return; }
            out.appendChild(el('div', { class: 'pull-row' },
              el('div', { class: 'who' },
                el('span', { class: 'nm', text: label + ': ' + num(o.fillers) + ' to ' + row.top_qty }),
                el('span', { class: 'meta', text: num(o.pulls) + ' pulls, cost you ' + money(o.cost_cents) + ', paid for after ' + num(o.pulls_to_cover) + ' sell' }),
                el('span', { class: 'meta', text: 'big item: ' + row.top_qty + ' in ' + num(o.pulls) + ' pulls' })),
              el('button', { class: 'btn small', type: 'button', text: 'Use this', 'aria-label': 'Use ' + label + ' with ' + row.filler.name, onclick: function () {
                if ((surpriseState.view.set.items || []).length && !window.confirm('Replace the set you have now with this one?')) return;
                save({ items: o.items, price_cents: startCents }, function () { toast('Set built: ' + num(o.pulls) + ' pulls at ' + money(startCents) + '.'); window.scrollTo(0, 0); });
              } }),
              el('div', { class: 'val', text: signed(o.profit_cents) })));
          });
        });
        out.appendChild(el('p', { class: 'help', text: 'Profit is for the set sold out at the starting price. Bids above the start are extra; pulls that don\'t sell are the risk. You can\'t tell buyers these odds as a floor, ceiling or average, and the big item can\'t be called a prize: list every item in the checklist instead.' }));
      }
      return c;
    }

    function addCard(v) {
      var c = el('div', { class: 'card pulls-add sset-add', id: 'set-add' }, el('h3', { text: 'Add to the set' }));
      var bs = v.sources.batches || [], cs = v.sources.pulls || [];
      // packs from a batch
      if (bs.length) {
        var bsel = el('select', { 'aria-label': 'Batch' });
        bs.forEach(function (b) { bsel.appendChild(el('option', { value: String(b.id), text: b.name + ' pack (cost you ' + money(b.cost_per_pack_cents) + ')' })); });
        var bq = numIn('num-s', 'How many packs', '1', 'numeric');
        c.appendChild(el('span', { class: 'label', text: 'Packs from a batch' }));
        c.appendChild(bsel);
        c.appendChild(el('div', { class: 'bulkrow' }, inl('How many', bq), el('button', { class: 'btn small', type: 'button', text: 'Add packs', onclick: function () {
          var b = bs.filter(function (x) { return String(x.id) === bsel.value; })[0], n = parseWhole(bq.value);
          if (!b || n.msg || !(n.value >= 1)) { toast('How many packs: a whole number.', true); return; }
          addItem({ name: b.name + ' pack', qty: n.value, paid_cents: b.cost_per_pack_cents, market_cents: isNum(b.market_pack_cents) ? b.market_pack_cents : null });
        } })));
      }
      // a card from Pulls
      if (cs.length) {
        var csel = el('select', { 'aria-label': 'Card you pulled' });
        cs.forEach(function (x, i) { csel.appendChild(el('option', { value: String(i), text: x.name + (x.rarity ? ' (' + x.rarity + ')' : '') + (isNum(x.market_cents) ? ', market ' + money(x.market_cents) : '') })); });
        var cq = numIn('num-s', 'How many', '1', 'numeric'), cp = numIn('num-m', 'What it cost you', '', 'decimal', '0.00');
        c.appendChild(el('span', { class: 'label', text: 'A card from your Pulls' }));
        c.appendChild(csel);
        c.appendChild(el('div', { class: 'bulkrow' }, inl('How many', cq), inl('Cost you $', cp), el('button', { class: 'btn small', type: 'button', text: 'Add card', onclick: function () {
          var x = cs[+csel.value], n = parseWhole(cq.value), m = parseMoney(cp.value);
          if (!x || n.msg || !(n.value >= 1)) { toast('How many: a whole number.', true); return; }
          if (!cp.value.trim() || m.msg) { toast('Type what the card cost you (its market value if you won\'t let it go for less).', true); return; }
          addItem({ name: x.name + (x.rarity ? ' (' + x.rarity + ')' : ''), qty: n.value, paid_cents: m.value, market_cents: isNum(x.market_cents) ? x.market_cents : null });
        } })));
        c.appendChild(el('p', { class: 'help', text: 'A card you pulled has no price tag. Type what it cost you, or its market value if you wouldn\'t let it go for less. The set stays a list of its own: Pulls is not changed.' }));
      }
      // anything else
      var nm = el('input', { type: 'text', placeholder: 'Name, like Blue-Eyes White Dragon (Ultra Rare, near mint)', 'aria-label': 'Item name' });
      var q = numIn('num-s', 'How many', '1', 'numeric'), paid = numIn('num-m', 'What you paid each', '', 'decimal', '0.00'), mk = numIn('num-m', 'Market value each', '', 'decimal', 'optional');
      c.appendChild(el('span', { class: 'label', text: bs.length || cs.length ? 'Anything else' : 'An item' }));
      c.appendChild(nm);
      c.appendChild(el('div', { class: 'bulkrow' }, inl('How many', q), inl('Paid each $', paid), inl('Market each $', mk), el('button', { class: 'btn small', type: 'button', text: 'Add item', onclick: function () {
        var n = parseWhole(q.value), p = parseMoney(paid.value), m = mk.value.trim() ? parseMoney(mk.value) : { value: null };
        if (!nm.value.trim()) { toast('Give the item a name.', true); return; }
        if (n.msg || !(n.value >= 1)) { toast('How many: a whole number.', true); return; }
        if (!paid.value.trim() || p.msg) { toast('Type what you paid for one, like 2.50 (0 if it was free).', true); return; }
        if (m.msg) { toast('Market value: an amount like 4.00, or leave it empty.', true); return; }
        addItem({ name: nm.value.trim(), qty: n.value, paid_cents: p.value, market_cents: m.value }, function () { nm.value = ''; });
      } })));
      return c;
    }

    function itemsCard(st, r) {
      var c = el('div', { class: 'card' }, el('h3', { text: 'In the set' }));
      c.appendChild(el('p', { class: 'help', text: 'Per item: how often it comes up, and your result on that pull at ' + money(r.price_cents) + ' (what you keep minus what the item cost you).' }));
      (r.items || []).forEach(function (x, i) {
        function setQty(n) { var list = items(); if (n < 1) list.splice(i, 1); else list[i].qty = n; save({ items: list }); }
        var paid = numIn('num-m', 'What you paid each', TYPES.cents.show(x.paid_cents)), mk = numIn('num-m', 'Market value each', isNum(x.market_cents) ? TYPES.cents.show(x.market_cents) : '', 'decimal', 'optional');
        c.appendChild(el('div', { class: 'pull-row' },
          el('div', { class: 'who' },
            el('span', { class: 'nm', text: x.name }),
            el('progress', { max: 10000, value: x.chance_bps, 'aria-label': 'Chance per pull' }),
            el('span', { class: 'meta', text: 'cost you ' + money(x.paid_cents) + (isNum(x.market_cents) ? ' · market ' + money(x.market_cents) : '') }),
            el('span', { class: 'meta', text: Math.round(x.chance_bps / 100) + '% of pulls (' + x.qty + ' of ' + r.pulls + ')' })),
          el('div', { class: 'qty' },
            el('button', { class: 'btn small', type: 'button', text: '−', 'aria-label': 'One fewer ' + x.name, onclick: function () { if (x.qty === 1 && !window.confirm('Take ' + x.name + ' out of the set?')) return; setQty(x.qty - 1); } }),
            el('b', { text: String(x.qty) }),
            el('button', { class: 'btn small', type: 'button', text: '+', 'aria-label': 'One more ' + x.name, onclick: function () { setQty(x.qty + 1); } })),
          el('div', { class: 'val' + (x.result_cents < 0 ? ' neg' : ''), text: signed(x.result_cents) }),
          el('details', { class: 'own' }, el('summary', { text: 'Change cost or market value' }),
            el('div', { class: 'bulkrow' }, inl('Paid each $', paid), inl('Market each $', mk),
              el('button', { class: 'btn small', type: 'button', text: 'Save', onclick: function () {
                var p = parseMoney(paid.value), m = mk.value.trim() ? parseMoney(mk.value) : { value: null };
                if (!paid.value.trim() || p.msg || m.msg) { toast('Type amounts like 2.50.', true); return; }
                var list = items(); list[i].paid_cents = p.value; list[i].market_cents = m.value; save({ items: list });
              } })))));
      });
      c.appendChild(el('button', { class: 'btn', type: 'button', text: 'Clear the set', onclick: function () {
        if (!window.confirm('Empty the set? This can\'t be undone.')) return;
        save({ items: [], price_cents: null });
      } }));
      return c;
    }

    function partialCard(r) {
      var c = el('div', { class: 'card' }, el('h3', { text: 'If it doesn\'t sell out' }));
      c.appendChild(el('p', { class: 'help', text: 'Which items leave first is luck. Result = what you keep from the pulls sold, minus what those items cost you. The unsold items are still yours.' }));
      var tb = el('tbody');
      r.partial.forEach(function (x) {
        tb.appendChild(tr(num(x.pulls) + ' of ' + num(r.pulls) + ' sell', signed(x.p50_cents), 'head'));
        tb.appendChild(tr('9 times in 10 between', money(x.p5_cents) + ' and ' + money(x.p95_cents)));
        tb.appendChild(tr('Chance of a loss', Math.round(x.loss_bps / 100) + '%'));
      });
      c.appendChild(el('table', { class: 'tbl' }, tb));
      c.appendChild(el('p', { class: 'help', text: 'An estimate from ' + num(2000) + ' shuffles of your set, not a promise.' }));
      return c;
    }

    function privateCard(r) {
      var pv = r.private, c = el('div', { class: 'card private' }, el('h3', { text: 'For your eyes only' }));
      c.appendChild(el('p', { class: 'warn-line', text: 'Whatnot doesn\'t let you tell buyers the floor, the ceiling or the average of a Surprise Set. These numbers are for pricing, not for the show.' }));
      if (!pv.market_known_pulls) { c.appendChild(el('p', { class: 'muted', text: 'Add a market value to the items to see what buyers get for the price.' })); return c; }
      c.appendChild(el('table', { class: 'tbl' }, el('tbody', {},
        tr('Market value of the set', money(pv.market_cents)),
        tr('Average pull is worth', money(pv.average_cents)),
        tr('Lowest pull', money(pv.lowest_cents)),
        tr('Highest pull', money(pv.highest_cents)),
        tr('Pulls worth less than the price', num(pv.under_price_pulls) + ' of ' + num(pv.market_known_pulls)),
        isNum(pv.sales_vs_market_bps) ? tr('Sold out, buyers pay', Math.round(pv.sales_vs_market_bps / 100) + '% of market') : null)));
      return c;
    }

    function checklistCard(st) {
      var lines = (st.items || []).map(function (x) { return x.qty + ' x ' + x.name; });
      var ta = el('textarea', { class: 'sset-list', readonly: true, rows: String(Math.min(12, Math.max(3, lines.length))), 'aria-label': 'Checklist for the listing' });
      ta.value = lines.join('\n');
      var c = el('div', { class: 'card' }, el('h3', { text: 'Checklist for the listing' }),
        el('p', { class: 'help', text: 'Whatnot wants the full list of items in the listing description. Add each card\'s condition before you post it.' }), ta,
        el('button', { class: 'btn small', type: 'button', text: 'Copy', onclick: function () {
          ta.select();
          if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(ta.value).then(function () { toast('Copied.'); }, function () { toast('Select the text and copy it by hand.', true); });
          else { try { document.execCommand('copy'); toast('Copied.'); } catch (e2) { toast('Select the text and copy it by hand.', true); } }
        } }));
      return c;
    }

    function rulesCard(r) {
      var c = el('div', { class: 'card' }, el('h3', { text: 'Whatnot\'s rules for Surprise Sets' }));
      var ul = el('ul', { class: 'sset-rules' });
      (r.rules || []).forEach(function (t) { ul.appendChild(el('li', { text: t })); });
      c.appendChild(ul);
      c.appendChild(el('p', { class: 'help' }, el('a', { href: r.policy_url, target: '_blank', rel: 'noopener', text: 'Surprise Sets Policy' }), document.createTextNode(' (read 2026-12-03). Rules change: read it again before a show.')));
      c.appendChild(el('div', { class: 'fmt off' }, el('b', { text: 'Wheel game' }), el('p', { class: 'rule', text: r.wheel_note })));
      return c;
    }

    api('GET', '/api/surprise').then(function (v) { if (S.tab !== 'surprise') return; surpriseState.view = v; draw(); }, function (e) { retry(box, e, renderSurprise); });
  }

  // ---- Party: a Party Purchase planned from what its items and rewards cost
  var partyState = { view: null, idea: null };
  function renderParty() {
    var root = clear($('#tab-party'));
    root.appendChild(el('h2', { text: 'Party Purchase' }));
    root.appendChild(el('p', { class: 'lead', text: 'List the Buy It Now items for the party and the rewards that unlock as sales add up. YGOMath shows your profit after Whatnot\'s fees wherever the party stops, so the rewards never cost more than the party earns.' }));
    add(root, el('div', { class: 'tools' },
      action('Add items', 'plus', function () { focusOn($('#party-items')); }, 'btn small'),
      action('Suggest a plan', 'party', function () { focusOn($('#party-idea')); }, 'btn small')));
    var box = el('div', { class: 'set-layout' }, el('p', { class: 'loading', text: 'Opening your party…' })), err = el('p', { class: 'err', role: 'alert' });
    root.appendChild(err);
    root.appendChild(box);

    function save(change, done) {
      api('PUT', '/api/party', change).then(function (v) { partyState.view = v; draw(); if (done) done(); }, function (e) { toast(errText(e), true); });
    }
    function items() { return (partyState.view.party.items || []).map(function (x) { return { name: x.name, qty: x.qty, paid_cents: x.paid_cents, price_cents: x.price_cents }; }); }
    function tiers() { return (partyState.view.party.tiers || []).map(function (t) { var o = {}; ['at', 'kind', 'bps', 'cents', 'name', 'cost_cents'].forEach(function (k) { if (t[k] != null) o[k] = t[k]; }); return o; }); }
    function signed(c) { return (c > 0 ? '+' : '') + money(c); }
    function numIn(cls, label, value, mode, ph) { return el('input', { type: 'text', inputmode: mode || 'decimal', class: cls, 'aria-label': label, value: value == null ? '' : value, placeholder: ph || '' }); }
    function inl(label, input) { return el('label', { class: 'inl' }, el('span', { text: label }), input); }
    function row(a, b, cls) { return el('tr', cls ? { class: cls } : {}, el('th', { text: a }), el('td', { class: 'n', text: b })); }
    function ruleWords(rule) { return rule === 'all' ? 'every party purchase gets the discount' : 'only purchases after it unlocks get the discount'; }

    function draw() {
      clear(box);
      var v = partyState.view, st = v.party, r = v.result;
      if ((r.items || []).length) box.appendChild(resultCard(r));
      else box.appendChild(el('div', { class: 'card empty' }, icon('party'), el('h3', { text: 'No party planned yet' }),
        el('p', { text: 'Add what you will sell, then the rewards. Or let YGOMath suggest prices and rewards from your inventory.' }),
        action('Add the first item', 'plus', function () { focusOn($('#party-items')); }, 'btn primary')));
      box.appendChild(itemsCard(v, r));
      box.appendChild(tiersCard(v, r));
      box.appendChild(ideaCard(v));
      box.appendChild(settingsCard(st));
      box.appendChild(notesCard(r));
    }

    function resultCard(r) {
      var res = r.result, oth = r.result_other;
      var c = el('div', { class: 'card pulls-total' },
        el('span', { class: 'label', text: 'All ' + num(r.sales_max) + ' sold' }),
        el('div', { class: 'big', text: signed(res.full_cents) }),
        el('p', { class: 'sset-text', text: r.text }));
      (r.warnings || []).forEach(function (w) { c.appendChild(el('p', { class: 'warn-line', text: w })); });
      var be = r.break_even || {};
      c.appendChild(el('table', { class: 'tbl' }, el('tbody', {},
        row('Range over every stopping point', money(res.worst_cents) + ' to ' + money(res.best_cents)),
        row('Lowest point', money(res.worst_cents) + ' at ' + num(res.worst_at) + (res.worst_at === 1 ? ' sale' : ' sales')),
        row('Stopping points that lose money', res.loss_stops ? num(res.loss_stops) + ' of ' + num(r.sales_max) : 'none'),
        row('One sale earns', money(r.per_sale.profit_cents) + ' (' + money(r.per_sale.profit_all_unlocked_cents) + ' with every discount unlocked)'),
        row('The rewards cost you', money(r.rewards_cost_full_cents) + (isNum(r.give_back_bps) ? ' (' + pct(r.give_back_bps) + ' of the profit)' : '')),
        row('Break-even: your prices at', be.bps == null ? 'none' : pct(be.bps) + ((be.prices_cents || []).length === 1 ? ' (' + money(be.prices_cents[0]) + ')' : '')),
        row('Never below zero: your prices at', be.safe_bps == null ? 'none' : pct(be.safe_bps) + ((be.safe_prices_cents || []).length === 1 ? ' (' + money(be.safe_prices_cents[0]) + ')' : '')),
        row('If ' + ruleWords(r.other_rule), signed(oth.full_cents) + ' sold out, lowest ' + money(oth.worst_cents), 'subrow'))));
      c.appendChild(el('p', { class: 'help', text: 'How many will buy is not known, so there is no chance of a loss to show: the table below is what you make if the party stops at that many sales.' }));
      var t = el('table', { class: 'tbl' }, el('thead', {}, el('tr', {}, el('th', { text: 'Party stops at' }), el('th', { class: 'n', text: 'Rewards cost' }), el('th', { class: 'n', text: 'Your profit' }))));
      var tb = el('tbody');
      (r.stops || []).forEach(function (s) {
        var tier = s.tier != null ? r.tiers[s.tier] : null;
        tb.appendChild(el('tr', tier ? { class: 'head' } : {},
          el('th', {}, num(s.sales) + (s.sales === 1 ? ' sale' : ' sales'), tier ? el('span', { class: 'sub', text: 'unlocks ' + tier.label }) : null),
          el('td', { class: 'n', text: s.rewards_cents ? '-' + money(s.rewards_cents) : '—' }),
          el('td', { class: 'n' + (s.profit_cents < 0 ? ' neg' : ''), text: signed(s.profit_cents) })));
      });
      t.appendChild(tb); c.appendChild(t);
      return c;
    }

    function itemsCard(v, r) {
      var bs = v.sources.batches || [], list = r.items || [];
      var c = el('div', { class: 'card pulls-add sset-add', id: 'party-items' }, el('h3', { text: 'Buy It Now items in the party' }));
      list.forEach(function (x, i) {
        c.appendChild(el('div', { class: 'bulkrow' }, el('span', { text: num(x.qty) + ' x ' + x.name + ': cost you ' + money(x.paid_cents) + ', Buy It Now ' + money(x.price_cents) }),
          el('button', { class: 'btn small', type: 'button', text: 'Remove', 'aria-label': 'Remove ' + x.name, onclick: function () { var l = items(); l.splice(i, 1); save({ items: l }); } })));
      });
      var src = el('select', { 'aria-label': 'What to sell' });
      bs.forEach(function (b) {
        src.appendChild(el('option', { value: 'p' + b.id, text: b.name + ' pack (cost you ' + money(b.cost_per_pack_cents) + ', ' + num(b.packs_left) + ' left)' }));
        if (b.unit) src.appendChild(el('option', { value: 'b' + b.id, text: b.name + ' ' + b.unit + ' (cost you ' + money(b.cost_per_box_cents) + ')' }));
      });
      src.appendChild(el('option', { value: 'other', text: 'Something else' }));
      var nm = el('input', { type: 'text', placeholder: 'Name, like a single card or a bundle', 'aria-label': 'Item name' }), paid = numIn('num-m', 'What one cost you', '', 'decimal', '0.00');
      var other = el('div', {}, nm, el('div', { class: 'bulkrow' }, inl('Cost you each $', paid)));
      var q = numIn('num-s', 'How many on offer', '20', 'numeric'), pr = numIn('num-m', 'Buy It Now price', '', 'decimal', '0.00');
      function show() { other.hidden = src.value !== 'other'; }
      src.onchange = show;
      c.appendChild(el('span', { class: 'label', text: list.length ? 'Add another' : 'What will you sell?' }));
      c.appendChild(src); c.appendChild(other);
      c.appendChild(el('div', { class: 'bulkrow' }, inl('How many', q), inl('Buy It Now $', pr), el('button', { class: 'btn small', type: 'button', text: 'Add item', onclick: function () {
        var it = pickItem(bs, src, nm, paid); if (!it) return;
        var n = parseWhole(q.value), p = parseMoney(pr.value);
        if (n.msg || !(n.value >= 1)) { toast('How many: a whole number.', true); return; }
        if (!pr.value.trim() || p.msg || !(p.value >= 1)) { toast('Type the Buy It Now price, like 5.00. Not sure? Use Suggest a plan below.', true); return; }
        var l = items(); l.push({ name: it.name, qty: n.value, paid_cents: it.paid_cents, price_cents: p.value });
        save({ items: l }, function () { toast('Added ' + n.value + ' x ' + it.name + '.'); });
      } })));
      show();
      return c;
    }
    function pickItem(bs, src, nm, paid) {
      if (src.value === 'other') {
        var m = parseMoney(paid.value);
        if (!nm.value.trim()) { toast('Give the item a name.', true); return null; }
        if (!paid.value.trim() || m.msg) { toast('Type what one cost you, like 2.50 (0 if it was free).', true); return null; }
        return { name: nm.value.trim(), paid_cents: m.value };
      }
      var b = bs.filter(function (x) { return String(x.id) === src.value.slice(1); })[0];
      if (!b) return null;
      return src.value.charAt(0) === 'b' ? { name: b.name + ' ' + b.unit, paid_cents: b.cost_per_box_cents } : { name: b.name + ' pack', paid_cents: b.cost_per_pack_cents };
    }

    function tiersCard(v, r) {
      var bs = v.sources.batches || [], list = r.tiers || [];
      var c = el('div', { class: 'card pulls-add sset-add', id: 'party-tiers' }, el('h3', { text: 'Rewards' }));
      if (!list.length) c.appendChild(el('p', { class: 'help', text: 'No rewards yet. Whatnot suggests an easy first one, so the party gets going.' }));
      list.forEach(function (t, i) {
        c.appendChild(el('div', { class: 'bulkrow' }, el('span', { text: 'At ' + num(t.at) + ' sales: ' + t.label + (t.kind === 'giveaway' ? ' (cost you ' + money(t.cost_cents) + ')' : '') }),
          el('button', { class: 'btn small', type: 'button', text: 'Remove', 'aria-label': 'Remove the reward at ' + t.at + ' sales', onclick: function () { var l = tiers(); l.splice(i, 1); save({ tiers: l }); } })));
      });
      var at = numIn('num-s', 'Sales that unlock it', '', 'numeric', '10');
      var kind = el('select', { 'aria-label': 'Kind of reward' });
      [['percent', 'Percent off'], ['dollars', 'Dollars off'], ['coupon', 'Coupon for later'], ['giveaway', 'Giveaway']].forEach(function (k) { kind.appendChild(el('option', { value: k[0], text: k[1] })); });
      var val = numIn('num-m', 'Amount', '', 'decimal', '5'), valLab = el('span', { text: 'Percent' });
      var prize = el('select', { 'aria-label': 'Prize' });
      bs.forEach(function (b) {
        prize.appendChild(el('option', { value: 'p' + b.id, text: b.name + ' pack (cost you ' + money(b.cost_per_pack_cents) + ')' }));
        if (b.unit) prize.appendChild(el('option', { value: 'b' + b.id, text: b.name + ' ' + b.unit + ' (cost you ' + money(b.cost_per_box_cents) + ')' }));
      });
      prize.appendChild(el('option', { value: 'other', text: 'Something else' }));
      var pn = el('input', { type: 'text', placeholder: 'Prize, like a holo card', 'aria-label': 'Prize name' }), pc = numIn('num-m', 'What the prize cost you', '', 'decimal', '0.00');
      var pOther = el('div', {}, pn, el('div', { class: 'bulkrow' }, inl('Cost you $', pc)));
      var valRow = el('label', { class: 'inl' }, valLab, val), prizeBox = el('div', {}, prize, pOther);
      function show() {
        var g = kind.value === 'giveaway';
        valRow.hidden = g; prizeBox.hidden = !g; pOther.hidden = prize.value !== 'other';
        valLab.textContent = kind.value === 'percent' ? 'Percent' : 'Amount $';
        val.placeholder = kind.value === 'percent' ? '5' : '1.00';
      }
      kind.onchange = prize.onchange = show;
      c.appendChild(el('span', { class: 'label', text: 'Add a reward' }));
      c.appendChild(el('div', { class: 'bulkrow' }, inl('Unlocks at sale', at), kind, valRow));
      c.appendChild(prizeBox);
      c.appendChild(el('button', { class: 'btn small', type: 'button', text: 'Add reward', onclick: function () {
        var n = parseWhole(at.value), t = { kind: kind.value };
        if (n.msg || !(n.value >= 1)) { toast('Type the number of sales that unlocks it, like 10.', true); return; }
        t.at = n.value;
        if (kind.value === 'percent') {
          var p = parseFloat(val.value); if (!(p > 0 && p <= 90)) { toast('Percent off: a number from 1 to 90.', true); return; }
          t.bps = Math.round(p * 100);
        } else if (kind.value === 'giveaway') {
          var it = pickItem(bs, prize, pn, pc); if (!it) return;
          t.name = it.name; t.cost_cents = it.paid_cents;
        } else {
          var m = parseMoney(val.value); if (!val.value.trim() || m.msg || !(m.value >= 1)) { toast('Type the amount, like 1.00.', true); return; }
          t.cents = m.value;
        }
        var l = tiers(); l.push(t);
        save({ tiers: l }, function () { toast('Reward added.'); });
      } }));
      c.appendChild(el('p', { class: 'help', text: 'A giveaway is run with Whatnot\'s own giveaway tool when its number is reached. It costs you the prize and its shipping label.' }));
      if (list.length) {
        c.appendChild(el('span', { class: 'label', text: 'On stream' }));
        c.appendChild(el('button', { class: 'btn small', type: 'button', text: 'Send to the stream', onclick: function () {
          api('POST', '/api/party/send', {}).then(function (r) { toast(r.sent + (r.sent === 1 ? ' reward' : ' rewards') + ' sent to the party scene.'); }, function (e) { toast(errText(e), true); });
        } }));
        c.appendChild(el('p', { class: 'help', text: 'Puts these rewards in the stream overlay\'s party scene on this PC, so you type them once. Only the unlock numbers and the reward names go over, never what anything cost you. A party already running keeps its rewards.' }));
      }
      show();
      return c;
    }

    function ideaCard(v) {
      var bs = v.sources.batches || [], st = v.party;
      var c = el('div', { class: 'card pulls-add sset-add', id: 'party-idea' }, el('h3', { text: 'Suggest prices and rewards' }));
      c.appendChild(el('p', { class: 'help', text: 'YGOMath prices the item for the profit you want, then builds a ladder of rewards that gives back the share of the profit you choose. No giveaway costs more than the party earned since the reward before it.' }));
      var src = el('select', { 'aria-label': 'What to sell' });
      if ((st.items || []).length) src.appendChild(el('option', { value: 'mine', text: 'The items above, at my prices' }));
      bs.forEach(function (b) { src.appendChild(el('option', { value: 'p' + b.id, text: b.name + ' packs (cost you ' + money(b.cost_per_pack_cents) + ' each)' })); });
      var q = numIn('num-s', 'How many on offer', '30', 'numeric'), goal = numIn('num-s', 'Sales you hope for', st.goal || '', 'numeric', '30');
      var want = numIn('num-s', 'Profit you want, percent of cost', String(Math.round(st.target_bps / 100)), 'numeric'), back = numIn('num-s', 'Share of the profit to give back, percent', String(Math.round(st.give_back_bps / 100)), 'numeric');
      var qRow = inl('How many', q);
      src.onchange = function () { qRow.hidden = src.value === 'mine'; };
      src.onchange();
      c.appendChild(src);
      c.appendChild(el('div', { class: 'bulkrow' }, qRow, inl('Sales you hope for', goal)));
      c.appendChild(el('div', { class: 'bulkrow' }, inl('Profit wanted %', want), inl('Give back %', back)));
      c.appendChild(el('span', { class: 'label', text: 'Prizes you could give away' }));
      var checks = [];
      bs.forEach(function (b) {
        [['pack', b.cost_per_pack_cents, true], [b.unit, b.cost_per_box_cents, false]].forEach(function (k) {
          if (!k[0] || !isNum(k[1])) return;
          var cb = el('input', { type: 'checkbox' }); cb.checked = k[2];
          checks.push({ cb: cb, name: b.name + ' ' + k[0], cost: k[1] });
          c.appendChild(el('label', { class: 'inl' }, cb, el('span', { text: b.name + ' ' + k[0] + ' (cost you ' + money(k[1]) + ')' })));
        });
      });
      if (!checks.length) c.appendChild(el('p', { class: 'help', text: 'Add a batch in Inventory to pick prizes from it.' }));
      var out = el('div'), e = el('p', { class: 'err', role: 'alert' });
      c.appendChild(el('button', { class: 'btn primary', type: 'button', text: 'Suggest a plan', onclick: function () {
        e.textContent = '';
        var w = parseWhole(want.value), g = parseWhole(back.value), gl = goal.value.trim() ? parseWhole(goal.value) : { value: null }, its;
        if (w.msg || w.empty || w.value > 1000) { e.textContent = 'Profit wanted: a whole percent, 0 to 1000.'; return; }
        if (g.msg || g.empty || g.value > 100) { e.textContent = 'Give back: a whole percent, 0 to 100.'; return; }
        if (gl.msg || (gl.value != null && gl.value < 2)) { e.textContent = 'Sales you hope for: 2 or more, or leave it empty.'; return; }
        if (src.value === 'mine') its = items();
        else {
          var n = parseWhole(q.value); if (n.msg || !(n.value >= 1)) { e.textContent = 'How many: a whole number.'; return; }
          var b = bs.filter(function (x) { return String(x.id) === src.value.slice(1); })[0];
          if (!b) { e.textContent = 'Pick what to sell.'; return; }
          its = [{ name: b.name + ' pack', qty: n.value, paid_cents: b.cost_per_pack_cents }];
        }
        var prizes = checks.filter(function (k) { return k.cb.checked; }).map(function (k) { return { name: k.name, cost_cents: k.cost }; });
        clear(out).appendChild(el('p', { class: 'loading', text: 'Working it out…' }));
        api('POST', '/api/party/suggest', { items: its, prizes: prizes, target_bps: w.value * 100, give_back_bps: g.value * 100, goal: gl.value }).then(showIdea, function (er) { clear(out); e.textContent = errText(er); });
      } }));
      c.appendChild(e); c.appendChild(out);
      function showIdea(res) {
        clear(out);
        var tb = el('tbody');
        res.items.forEach(function (x) { tb.appendChild(row(num(x.qty) + ' x ' + x.name, 'Buy It Now ' + money(x.price_cents) + (x.price_from === 'suggested' ? ' (suggested)' : ''))); });
        res.tiers.forEach(function (t) { tb.appendChild(row('At ' + num(t.at) + ' sales', t.label + (t.kind === 'giveaway' ? ' (' + money(t.cost_cents) + ')' : ''))); });
        tb.appendChild(row('Earned at ' + num(res.goal) + ' sales with no rewards', money(res.earned_without_rewards_cents)));
        tb.appendChild(row('Budget for rewards', money(res.budget_cents)));
        out.appendChild(el('table', { class: 'tbl' }, tb));
        out.appendChild(el('p', { class: 'sset-text', text: res.plan.text }));
        (res.notes || []).concat(res.plan.warnings || []).forEach(function (n) { out.appendChild(el('p', { class: 'warn-line', text: n })); });
        out.appendChild(el('button', { class: 'btn small', type: 'button', text: 'Use this plan', onclick: function () {
          if ((partyState.view.party.items || []).length && src.value !== 'mine' && !window.confirm('Replace the party you have now with this one?')) return;
          save({ items: res.items.map(function (x) { return { name: x.name, qty: x.qty, paid_cents: x.paid_cents, price_cents: x.price_cents }; }),
            tiers: res.tiers.map(function (t) { var o = {}; ['at', 'kind', 'bps', 'cents', 'name', 'cost_cents'].forEach(function (k) { if (t[k] != null) o[k] = t[k]; }); return o; }),
            target_bps: res.settings.target_bps, give_back_bps: res.settings.give_back_bps, goal: res.settings.goal }, function () { toast('Plan saved.'); window.scrollTo(0, 0); });
        } }));
      }
      return c;
    }

    function settingsCard(st) {
      var c = el('div', { class: 'card pulls-add sset-add' }, el('h3', { text: 'How it is counted' }));
      var rule = el('select', { 'aria-label': 'Who gets a discount' });
      [['later', 'Only purchases after it unlocks'], ['all', 'Every party purchase']].forEach(function (k) { rule.appendChild(el('option', { value: k[0], text: k[1] })); });
      rule.value = st.discount_rule;
      var per = numIn('num-s', 'Purchases per buyer', String(st.sales_per_buyer), 'decimal'), use = numIn('num-s', 'Share of coupons used, percent', String(Math.round(st.coupon_use_bps / 100)), 'numeric');
      var alone = el('input', { type: 'checkbox' }); alone.checked = !!st.giveaway_ships_alone;
      var e = el('p', { class: 'err', role: 'alert' });
      c.appendChild(el('span', { class: 'label', text: 'Who gets a discount' })); c.appendChild(rule);
      c.appendChild(el('div', { class: 'bulkrow' }, inl('Purchases per buyer', per), inl('Coupons used %', use)));
      c.appendChild(el('label', { class: 'inl' }, alone, el('span', { text: 'A giveaway prize ships alone (you pay its label)' })));
      c.appendChild(el('button', { class: 'btn small', type: 'button', text: 'Save', onclick: function () {
        e.textContent = '';
        var pb = parseFloat(per.value), u = parseWhole(use.value);
        if (!(pb >= 1)) { e.textContent = 'Purchases per buyer: 1 or more (1.5 is fine).'; return; }
        if (u.msg || u.empty || u.value > 100) { e.textContent = 'Coupons used: a whole percent, 0 to 100.'; return; }
        save({ discount_rule: rule.value, sales_per_buyer: pb, coupon_use_bps: u.value * 100, giveaway_ships_alone: alone.checked }, function () { toast('Saved.'); });
      } }));
      c.appendChild(e);
      c.appendChild(el('p', { class: 'help', text: 'Whatnot has not said whether a discount also goes to buyers from before it unlocked, so the result shows the other case too. A buyer who takes several pays shipping once, so Whatnot\'s cut per sale is a little lower.' }));
      return c;
    }

    function notesCard(r) {
      var c = el('div', { class: 'card' }, el('h3', { text: 'What is known about Party Purchase' }));
      var ul = el('ul', { class: 'sset-rules' });
      (r.notes || []).forEach(function (n) { ul.appendChild(el('li', { text: n })); });
      c.appendChild(ul);
      c.appendChild(el('p', { class: 'help' }, el('a', { href: r.help_url, target: '_blank', rel: 'noopener', text: 'How Party Purchase works' }), ' and ',
        el('a', { href: r.terms_url, target: '_blank', rel: 'noopener', text: 'its terms' }), ' on Whatnot\'s help site.'));
      return c;
    }

    if (partyState.view) draw();
    api('GET', '/api/party').then(function (v) { if (S.tab !== 'party') return; partyState.view = v; draw(); }, function (e) { clear(box); err.textContent = errText(e); });
  }

  var RENDER = { home: renderHome, help: renderHelp, surprise: renderSurprise, party: renderParty, inventory: function () { renderInventory(); }, plan: renderPlan, compare: renderCompare, live: renderLive, pulls: renderPulls, history: renderHistory, settings: renderSettings };

  /* ---------- local add-ons ---------- */
  // Screens kept on this PC only (the server's add-on hook). A copy without any shows none; the phone never does.
  // An add-on's page.js is a module that calls window.YGOMathAddon({name, title, icon, before, show(section, kit)}).
  var addonDefs = [];
  window.YGOMathAddon = function (def) { if (def && typeof def.show === 'function') addonDefs.push(def); };
  function loadAddons() {
    if (MOCK) return Promise.resolve();
    return api('GET', '/api/addons').then(function (res) {
      return Promise.all(((res && res.addons) || []).map(function (a) {
        return new Promise(function (done) {
          if (a.style) document.head.appendChild(el('link', { rel: 'stylesheet', href: a.style }));
          var sc = document.createElement('script');
          sc.type = 'module';
          sc.src = a.script;
          sc.onload = sc.onerror = done;
          document.head.appendChild(sc);
          setTimeout(done, 4000);
        });
      }));
    }).then(function () {
      addonDefs.forEach(function (d) {
        var key = String(d.name || ''), at = TABS.indexOf(d.before);
        if (!/^[a-z][a-z0-9_]{0,30}$/.test(key) || TABS.indexOf(key) >= 0) return;
        TABS.splice(at < 0 ? TABS.indexOf('help') : at, 0, key);
        pages[key] = [String(d.title || key), String(d.icon || pages.help[1])];
        var section = el('section', { id: 'tab-' + key, class: 'tab', hidden: true });
        $('#main').insertBefore(section, $('#boot'));
        RENDER[key] = function () { d.show(section, { toast: toast, go: go }); };
      });
    }, function () { /* the app works without them */ });
  }

  /* ---------- start ---------- */
  function boot() {
    window.addEventListener('hashchange', function () { showTab(location.hash.slice(1)); });
    document.addEventListener('visibilitychange', function () { if (!document.hidden) livePoll(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { closeSheet(); hideTip(); } });
    window.addEventListener('scroll', hideTip, { passive: true });
    if (!MOCK && 'serviceWorker' in navigator && (location.protocol === 'https:' || /^(127\.0\.0\.1|localhost)$/.test(location.hostname))) {
      // A new version of the page: the new service worker takes over and the page reloads once, so a phone never
      // keeps running old code against a newer PC (it used to show the old page until the second start).
      var hadController = !!navigator.serviceWorker.controller, reloading = false;
      navigator.serviceWorker.addEventListener('controllerchange', function () {
        if (!hadController || reloading) { hadController = true; return; }
        reloading = true;
        location.reload();
      });
      navigator.serviceWorker.register('/sw.js').then(function (reg) {
        // a home-screen app can stay open for days: look for a new version each time it comes back to the front
        document.addEventListener('visibilitychange', function () { if (!document.hidden) reg.update().catch(function () {}); });
      }).catch(function () { /* the app works without it */ });
    }
    refreshState().then(loadAddons).then(function () {
      $('#boot').hidden = true;
      var want = location.hash.slice(1);
      if (!want && store('live.id') != null) want = 'live';
      setupNav();
      showTab(want || 'home');
      if (!want && !store('tourSeen')) tour();
    }, function (e) {
      var b = clear($('#boot'));
      b.className = 'card empty boot-error';
      add(b, el('h2', { text: 'Can’t open YGOMath' }));
      b.appendChild(el('p', { class: 'err', text: errText(e) }));
      b.appendChild(el('button', { class: 'btn primary big', type: 'button', text: 'Try again', onclick: function () { location.reload(); } }));
    });
  }
  if (MOCK) {
    var sc = document.createElement('script');
    sc.src = 'mock.js';
    sc.onload = boot;
    sc.onerror = function () { $('#boot').textContent = 'mock.js is missing.'; };
    document.head.appendChild(sc);
  } else {
    boot();
  }
})();
