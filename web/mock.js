/* YGOMath mock API: canned answers for ?mock=1 (UI testing without the server).
   Shapes follow CONTRACT.md 1.6 and 2. The numbers are made up; nothing here is real maths. */
(function () {
  'use strict';

  var EXTRAS = [
    { key: 'giveaways', label: 'Giveaways', help: 'How many packs you give away for free in this show.', type: 'int', default: 0, min: 0 },
    { key: 'giveaway_prize_cents', label: 'Cost of each giveaway prize', help: 'Leave empty to use your cost per pack.', type: 'cents', default: null, min: 0 },
    { key: 'giveaway_bundled_bps', label: 'Giveaway winners who also bought', help: 'Their prize ships with their order, so no extra label.', type: 'bps', default: 5000, min: 0, max: 10000 },
    { key: 'refund_bps', label: 'Orders you end up refunding', help: 'Share of sales you give back.', type: 'bps', default: 0, min: 0, max: 10000 },
    { key: 'promo_cents', label: 'Promotion spend', help: 'What you pay Whatnot to promote this show.', type: 'cents', default: 0, min: 0 }
  ];
  var RARS = ['Ultra Rare', 'Secret Rare', 'Starlight Rare'];
  var PULL = [
    { key: 'hit_rarities', label: 'What counts as a hit', help: 'The run ends when one of these shows up.', type: 'list', default: ['Secret Rare', 'Starlight Rare'], choices: RARS },
    { key: 'manual_per_pack', label: 'Your own hit chance per pack', help: 'Only needed when the set has no pull-rate data.', type: 'prob', default: null }
  ];

  var FORMATS = [
    { id: 'single_packs', name: 'Single packs', allowed: true, summary: 'Sell packs one at a time, by auction or at a fixed price.',
      params: [
        { key: 'packs', label: 'Packs to sell', help: 'How many packs from this batch.', type: 'int', default: 24, min: 1 },
        { key: 'mode', label: 'How you sell', help: 'Auction: bids decide the price. Buy it now: your fixed price.', type: 'choice', default: 'auction', choices: ['auction', 'bin'] },
        { key: 'price_low_cents', label: 'Lowest price a pack goes for', help: 'A slow moment in the show.', type: 'cents', default: null, min: 1 },
        { key: 'price_typical_cents', label: 'Typical price per pack', help: 'What most packs go for.', type: 'cents', default: null, min: 1 },
        { key: 'price_high_cents', label: 'Highest price a pack goes for', help: 'When bidding gets hot.', type: 'cents', default: null, min: 1 },
        { key: 'sell_through_bps', label: 'Chance a listed pack sells', help: 'Buy it now only. Unsold packs are kept.', type: 'bps', default: 10000, min: 0, max: 10000 },
        { key: 'packs_per_buyer', label: 'Average packs per buyer', help: 'Packs from one buyer ship together.', type: 'int', default: 2, min: 1 },
        { key: 'kept_packs', label: 'Packs you keep', help: 'Not sold in this show.', type: 'int', default: 0, min: 0 }
      ].concat(EXTRAS) },
    { id: 'rtyh_one_price', name: 'Rip til you hit, one price', allowed: true, summary: 'The buyer pays one price. You open packs until a hit.',
      params: [
        { key: 'run_price_low_cents', label: 'Lowest price for a run', help: '', type: 'cents', default: null, min: 1 },
        { key: 'run_price_typical_cents', label: 'Typical price for a run', help: '', type: 'cents', default: null, min: 1 },
        { key: 'run_price_high_cents', label: 'Highest price for a run', help: '', type: 'cents', default: null, min: 1 }
      ].concat(PULL, [
        { key: 'target_hits', label: 'Hits per run', help: 'The run ends after this many hits.', type: 'int', default: 1, min: 1 },
        { key: 'pack_min', label: 'Pack minimum', help: 'Open at least this many packs. 0 = none.', type: 'int', default: 0, min: 0 },
        { key: 'pack_max', label: 'Pack maximum', help: 'Stop here even with no hit. 0 = no limit.', type: 'int', default: 0, min: 0 },
        { key: 'runs', label: 'Runs to sell', help: '0 = keep selling until the product runs out.', type: 'int', default: 0, min: 0 },
        { key: 'out_of_stock', label: 'If you run out before a hit', help: 'Refund the buyer, or open more product.', type: 'choice', default: 'refund', choices: ['refund', 'open_more'] },
        { key: 'extra_pack_cents', label: 'Cost of an extra pack', help: 'Leave empty to use your cost per pack.', type: 'cents', default: null, min: 0 },
        { key: 'runs_per_buyer', label: 'Average runs per buyer', help: '', type: 'int', default: 1, min: 1 },
        { key: 'seller_keeps_value_cents', label: 'Value per pack of cards you keep', help: '0 when the buyer keeps everything.', type: 'cents', default: 0, min: 0 }
      ], EXTRAS) },
    { id: 'rtyh_per_pack', name: 'Rip til you hit, per pack', allowed: true, summary: 'The buyer pays for each pack and keeps going until a hit.',
      params: [
        { key: 'packs', label: 'Packs to use', help: '', type: 'int', default: 24, min: 1 },
        { key: 'price_low_cents', label: 'Lowest price per pack', help: '', type: 'cents', default: null, min: 1 },
        { key: 'price_typical_cents', label: 'Typical price per pack', help: '', type: 'cents', default: null, min: 1 },
        { key: 'price_high_cents', label: 'Highest price per pack', help: '', type: 'cents', default: null, min: 1 }
      ].concat(PULL, EXTRAS) },
    { id: 'pack_break', name: 'Pack break (slots)', allowed: true, summary: 'A box sold as numbered slots. Each buyer gets one pack.',
      params: [
        { key: 'slots', label: 'Slots', help: 'Leave empty to use every pack.', type: 'int', default: null, min: 1 },
        { key: 'slot_price_low_cents', label: 'Lowest slot price', help: '', type: 'cents', default: null, min: 1 },
        { key: 'slot_price_typical_cents', label: 'Typical slot price', help: '', type: 'cents', default: null, min: 1 },
        { key: 'slot_price_high_cents', label: 'Highest slot price', help: '', type: 'cents', default: null, min: 1 },
        { key: 'mode', label: 'How slots are given', help: '', type: 'choice', default: 'random', choices: ['random', 'pick'] },
        { key: 'sell_through_bps', label: 'Chance a slot sells', help: '', type: 'bps', default: 10000, min: 0, max: 10000 },
        { key: 'unsold', label: 'Unsold slots', help: 'Keep the packs, or cancel the break.', type: 'choice', default: 'keep', choices: ['keep', 'cancel'] },
        { key: 'slots_per_buyer', label: 'Average slots per buyer', help: '', type: 'int', default: 2, min: 1 }
      ].concat(EXTRAS) },
    { id: 'type_break', name: 'Attribute / type / archetype break', allowed: true, summary: 'Spots like DARK or Dragon. Matching cards go to that spot.',
      params: [
        { key: 'spots', label: 'Spots', help: '', type: 'int', default: 7, min: 1 },
        { key: 'spot_price_low_cents', label: 'Lowest spot price', help: '', type: 'cents', default: null, min: 1 },
        { key: 'spot_price_typical_cents', label: 'Typical spot price', help: '', type: 'cents', default: null, min: 1 },
        { key: 'spot_price_high_cents', label: 'Highest spot price', help: '', type: 'cents', default: null, min: 1 },
        { key: 'sell_through_bps', label: 'Chance a spot sells', help: '', type: 'bps', default: 10000, min: 0, max: 10000 },
        { key: 'unsold_value_cents', label: 'Value of an unsold spot', help: '', type: 'cents', default: 0, min: 0 },
        { key: 'spots_per_buyer', label: 'Average spots per buyer', help: '', type: 'int', default: 1, min: 1 }
      ].concat(EXTRAS) },
    { id: 'giveaway_plan', name: 'Giveaways only', allowed: true, summary: 'What a number of giveaways costs you in a show.',
      params: EXTRAS.slice(0, 3) },
    { id: 'pack_battle', name: 'Pack battles', allowed: false, summary: 'Buyers compete with their pulls for a prize.',
      rule: { quote: '"Wars" or "Product wars" are not allowed.', source: 'https://help.whatnot.com/hc/en-us/articles/4410443596813-Gambling-and-Purchase-Based-Prize-Policy' }, params: [] },
    { id: 'hit_or_refund', name: 'Hit or refund', allowed: false, summary: 'A refund or prize tied to what the pack holds.',
      rule: 'Purchase-based prizes and break guarantees are not allowed. Source: https://help.whatnot.com/hc/en-us/articles/34107485220237-Card-Breaks-Policy', params: [] }
  ];

  var FEES = {
    commission_bps: 800, commission_cap_cents: 150000, processing_bps: 290, processing_fixed_cents: 30,
    fixed_fee_mode: 'per_order', fee_tax_bps: 660, buyer_tax_bps: 825, buyer_shipping_cents: 447,
    seller_shipping_cents: 0, supplies_cents: 0, giveaway_label_cents: 447, checked_on: '2026-12-02', fee_check_days: 30
  };

  var db = {
    nextBatch: 3, nextSession: 3,
    feesWarning: /warn=1/.test(location.search),
    batches: [
      { id: 1, name: 'Beyond the Brave, 2 boxes', set_code: 'BETB', kind: 'box', quantity: 2, packs_per_unit: 24,
        price_paid_cents: 10042, tax_paid_cents: 828, shipping_in_cents: 0, created: '2026-12-01', packs_left: 48,
        total_cost_cents: 10870, packs: 48, cost_per_pack_cents: 226 },
      { id: 2, name: 'Rarity Collection V box', set_code: 'RA05', kind: 'box', quantity: 1, packs_per_unit: 24,
        price_paid_cents: 9500, tax_paid_cents: 784, shipping_in_cents: 600, created: '2026-11-20', packs_left: 10,
        total_cost_cents: 10884, packs: 24, cost_per_pack_cents: 454 }
    ],
    sets: [
      { code: 'BETB', name: 'Beyond the Brave', product: 'Core booster box', packs_per_box: 24, has_rates: true },
      { code: 'RA05', name: 'Rarity Collection V', product: 'Booster box', packs_per_box: 24, has_rates: true },
      { code: 'GLVI', name: 'Glorious Victors', product: 'Booster box', packs_per_box: 24, has_rates: false }
    ],
    rates: {
      BETB: [
        { rarity: 'Super Rare', per_pack: null, per_box: 18, text: '18 per box', source: 'https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates', confirmed: false },
        { rarity: 'Ultra Rare', per_pack: null, per_box: 4, text: '4 per box', source: 'https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates', confirmed: false },
        { rarity: 'Secret Rare', per_pack: null, per_box: 2, text: '2 per box', source: 'https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates', confirmed: false },
        { rarity: 'Starlight Rare', per_pack: 0.0145, per_box: null, text: 'about 1 pack in 69', source: 'https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates', confirmed: false }
      ],
      RA05: [
        { rarity: 'Platinum Secret Rare', per_pack: 0.25, per_box: null, text: '1 in 4 packs', source: 'https://www.yugioh-card.com/eu/product/rarity-collection-5/', confirmed: true }
      ],
      GLVI: []
    },
    prices: {
      BETB: [
        { set_code: 'BETB', kind: 'box', name: 'Beyond the Brave Booster Box', market_cents: 5021, low_cents: 4899, taken_at: '2026-12-02', source: 'TCGCSV' },
        { set_code: 'BETB', kind: 'pack', name: 'Beyond the Brave Booster Pack', market_cents: 220, low_cents: 199, taken_at: '2026-12-02', source: 'TCGCSV' }
      ]
    },
    sessions: [
      { id: 1, batch_id: 2, batch_name: 'Rarity Collection V box', format: 'single_packs', params: { packs: 14 },
        started: '2026-11-22T19:02:00', ended: '2026-11-22T20:31:00', events: [] },
      { id: 2, batch_id: 1, batch_name: 'Beyond the Brave, 2 boxes', format: 'single_packs', params: { packs: 24, hit_rarities: ['Secret Rare', 'Starlight Rare'] },
        started: '2026-12-03T18:00:00', ended: null,
        events: [
          { seq: 1, at: '2026-12-03T18:04:10', event: { type: 'sale', price_cents: 500, new_buyer: true, packs: 1 } },
          { seq: 2, at: '2026-12-03T18:05:02', event: { type: 'sale', price_cents: 400, new_buyer: false, packs: 1 } },
          { seq: 3, at: '2026-12-03T18:05:40', event: { type: 'hit', rarity: 'Secret Rare' } },
          { seq: 4, at: '2026-12-03T18:07:15', event: { type: 'giveaway', prize_cents: 226, shipped_alone: true } }
        ] }
    ]
  };

  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  function fail(msg) { var e = new Error(msg); e.mockStatus = 400; throw e; }

  // A canned result. "tilt" just moves the picture so each format looks different.
  function fakeResult(format, params, batch, tilt) {
    var spec = FORMATS.filter(function (f) { return f.id === format; })[0];
    if (!spec) fail('Unknown format.');
    if (!spec.allowed) return { format: format, allowed: false, label: spec.name, summary: 'Not allowed on Whatnot.', warnings: [] };
    var typicalKey = Object.keys(params).filter(function (k) { return /typical_cents$/.test(k); })[0];
    var hasPrices = spec.params.some(function (p) { return /typical_cents$/.test(p.key); });
    if (hasPrices && !typicalKey) fail('Typical price is missing. Type what a pack usually goes for.');
    var lowKey = typicalKey && typicalKey.replace('typical', 'low'), highKey = typicalKey && typicalKey.replace('typical', 'high');
    if (typicalKey && (params[lowKey] > params[typicalKey] || params[typicalKey] > params[highKey])) {
      fail('Lowest price must not be above the typical price, and typical not above the highest.');
    }
    var base = 2400 + tilt * 900;
    var bins = [], counts = [40, 90, 180, 330, 520, 760, 980, 1150, 1210, 1160, 1010, 840, 650, 470, 310, 180, 70, 30, 14, 6];
    var from = -1800 + tilt * 300, width = 620;
    for (var i = 0; i < 20; i++) bins.push({ from_cents: from + i * width, to_cents: from + (i + 1) * width, count: counts[i] });
    var isRtyh = format.indexOf('rtyh') === 0;
    var noRates = isRtyh && batch.set_code === 'GLVI' && params.manual_per_pack == null;
    return {
      format: format, allowed: true, label: spec.name + ', ' + batch.name, params: params,
      expected: {
        money_in_cents: 12000 + tilt * 500,
        fees: { commission_cents: 960, processing_cents: 1068, fee_tax_cents: 70, total_cents: 2098 },
        costs: { product_cents: 5424, shipping_cents: 0, supplies_cents: 0, giveaways_cents: 673, promo_cents: 0, refunds_cents: 0, total_cents: 6097 },
        net_profit_cents: base, profit_per_pack_cents: Math.round(base / 24), margin_bps: 2010 + tilt * 300, packs_used: 24
      },
      exact: null,
      break_even: { price_cents: 372, unit: isRtyh && format === 'rtyh_one_price' ? 'per run' : format === 'pack_break' ? 'per slot' : format === 'type_break' ? 'per spot' : 'per pack', note: 'At this typical price the average show comes out even.' },
      sim: { runs: 10000, seed: 20261202, p_loss: Math.max(0.02, 0.18 - tilt * 0.04), p10_cents: base - 2600, p50_cents: base - 80, p90_cents: base + 2900,
        min_cents: from, max_cents: from + 20 * width, mean_cents: base, histogram: bins },
      stats: isRtyh ? { avg_packs_per_run: 8.33, p_first_pack_hit: 0.0958, p_run_over_2x_avg: 0.121, p95_packs_per_run: 21, p_out_of_stock: 0.27, out_of_stock_cost_cents: 1840, runs_completed_mean: 2.6, multi_hit_packs_mean: 0.04 }
        : { shipments_mean: 12.4, kept_packs: params.kept_packs || 0, unsold_packs_mean: 0 },
      warnings: noRates ? ['This set has no pull-rate data. Type your own hit chance per pack to get a result you can trust.']
        : (tilt === 0 ? ['Starlight Rare rate comes from a small sample (8 in 552 packs).'] : []),
      summary: spec.name + ', ' + batch.name + ': expected profit $' + (base / 100).toFixed(2) + ' (range $' + ((base - 2600) / 100).toFixed(2) + ' to $' + ((base + 2900) / 100).toFixed(2) + '), ' +
        Math.round(Math.max(0.02, 0.18 - tilt * 0.04) * 100) + '% chance of a loss, break-even $3.72. Whatnot fees $20.98 of $' + ((12000 + tilt * 500) / 100).toFixed(2) + ' sold.'
    };
  }

  function summaryOf(s) {
    var money = 0, orders = 0, hits = 0, packs = 0, costs = 0, ships = 0, sales = [];
    s.events.forEach(function (row) {
      var e = row.event;
      if (e.type === 'sale' || e.type === 'run') { money += e.price_cents; orders++; packs += e.packs_opened || e.packs || 1; sales.push(e.price_cents); if (e.new_buyer) ships++; }
      if (e.type === 'hit') hits++;
      if (e.type === 'giveaway') { costs += e.prize_cents + (e.shipped_alone ? 447 : 0); packs++; }
      if (e.type === 'refund') money -= e.price_cents;
    });
    var fees = orders * 73, product = packs * 226;
    var net = money - fees - product - costs, predicted = packs * 100;
    return { money_in_cents: money, fees_cents: fees, costs_cents: product + costs, net_profit_cents: net, packs_used: packs, hits: hits,
      orders: orders, shipments: ships, predicted_profit_so_far_cents: predicted, difference_cents: net - predicted,
      avg_sale_cents: sales.length ? Math.round(money / sales.length) : 0 };
  }
  function sessionOut(s) {
    var o = clone(s);
    o.summary = summaryOf(s);
    o.prediction = fakeResult('single_packs', { price_typical_cents: 500, price_low_cents: 300, price_high_cents: 800 }, db.batches[0], 0);
    o.predicted_profit_cents = 2400; o.real_profit_cents = s.id === 1 ? 3112 : o.summary.net_profit_cents;
    return o;
  }
  function findSession(id) {
    var s = db.sessions.filter(function (x) { return x.id === id; })[0];
    if (!s) fail('That session no longer exists.');
    return s;
  }
  function batchById(id) {
    var b = db.batches.filter(function (x) { return x.id === id; })[0];
    if (!b) fail('Pick a batch first.');
    return b;
  }
  function costOf(b) {
    b.total_cost_cents = b.price_paid_cents + b.tax_paid_cents + b.shipping_in_cents;
    b.packs = b.quantity * b.packs_per_unit;
    b.cost_per_pack_cents = Math.round(b.total_cost_cents / b.packs);
    if (b.packs_left == null) b.packs_left = b.packs;
    return b;
  }

  function handle(method, path, body) {
    var m, url = path.split('?'), p = url[0], q = new URLSearchParams(url[1] || '');
    body = body ? clone(body) : {};
    if (method === 'GET' && p === '/api/state') {
      return { settings: { fee_check_days: FEES.fee_check_days, phone: { pin: '••••••', url: 'http://taco.example.ts.net:5481' } }, fees: clone(FEES),
        fees_age_days: db.feesWarning ? 41 : 1, fees_warning: db.feesWarning, formats: clone(FORMATS), batches: clone(db.batches), sets: clone(db.sets), version: 'mock' };
    }
    if (p === '/api/batches' && method === 'POST') {
      if (!body.name) fail('Give the batch a name.');
      body.id = db.nextBatch++; body.created = '2026-12-03'; db.batches.push(costOf(body)); return clone(body);
    }
    if ((m = p.match(/^\/api\/batches\/(\d+)$/))) {
      var b = batchById(+m[1]);
      if (method === 'DELETE') { db.batches.splice(db.batches.indexOf(b), 1); return { ok: true }; }
      Object.assign(b, body); return clone(costOf(b));
    }
    if (p === '/api/plan') return fakeResult(body.format, body.params || {}, batchById(body.batch_id), 0);
    if (p === '/api/compare') {
      var ids = Object.keys(body.params_by_format || {}), bb = batchById(body.batch_id);
      var results = ids.map(function (id, i) { return fakeResult(id, body.params_by_format[id], bb, i); });
      return { results: results, best_expected: ids[ids.length - 1] || null, lowest_risk: ids[ids.length - 1] || null };
    }
    if (p === '/api/sessions' && method === 'GET') return { sessions: db.sessions.map(sessionOut) };
    if (p === '/api/sessions' && method === 'POST') {
      var nb = batchById(body.batch_id);
      var s = { id: db.nextSession++, batch_id: nb.id, batch_name: nb.name, format: body.format, params: body.params || {}, started: '2026-12-03T19:00:00', ended: null, events: [] };
      db.sessions.push(s); return sessionOut(s);
    }
    if ((m = p.match(/^\/api\/sessions\/(\d+)$/))) return sessionOut(findSession(+m[1]));
    if ((m = p.match(/^\/api\/sessions\/(\d+)\/events$/))) {
      var se = findSession(+m[1]), ev = body.event || {};
      if ((ev.type === 'sale' || ev.type === 'run') && !(ev.price_cents >= 1)) fail('Sale price must be at least $0.01.');
      var seq = se.events.length ? se.events[se.events.length - 1].seq + 1 : 1;
      se.events.push({ seq: seq, at: new Date().toISOString(), event: ev }); return sessionOut(se);
    }
    if ((m = p.match(/^\/api\/sessions\/(\d+)\/events\/(\d+)$/))) {
      var sd = findSession(+m[1]);
      sd.events = sd.events.filter(function (r) { return r.seq !== +m[2]; }); return sessionOut(sd);
    }
    if ((m = p.match(/^\/api\/sessions\/(\d+)\/end$/))) { var sx = findSession(+m[1]); sx.ended = new Date().toISOString(); return sessionOut(sx); }
    if (p === '/api/settings' && method === 'GET') return { fees: clone(FEES), fee_check_days: FEES.fee_check_days };
    if (p === '/api/settings' && method === 'PUT') {
      if (body.fees && body.fees.commission_bps > 5000) fail('Commission can\'t be above 50%.');
      Object.assign(FEES, body.fees || {}); if (body.fee_check_days) FEES.fee_check_days = body.fee_check_days; return { ok: true };
    }
    if (p === '/api/settings/fees-checked') { db.feesWarning = false; FEES.checked_on = '2026-12-03'; return { ok: true }; }
    if (p === '/api/prices' && method === 'GET') return { prices: clone(db.prices[q.get('set_code')] || []), last_checked: '2026-12-02' };
    if (p === '/api/prices/update') {
      if (body.set_code === 'GLVI') fail('The price source is offline. Showing the last saved prices.');
      return { prices: clone(db.prices[body.set_code] || []), updated: true };
    }
    if (p === '/api/prices/manual') {
      var list = db.prices[body.set_code] = db.prices[body.set_code] || [];
      list.push({ set_code: body.set_code, kind: body.kind, name: body.name, market_cents: body.market_cents, low_cents: null, taken_at: '2026-12-03', source: 'typed by you' });
      return { ok: true };
    }
    if ((m = p.match(/^\/api\/pullrates\/(\w+)$/))) {
      if (method === 'PUT') { db.rates[m[1]] = body.rarities || []; return { ok: true }; }
      return { code: m[1], rarities: clone(db.rates[m[1]] || []) };
    }
    if (p === '/api/tuning') {
      if (q.get('set_code') === 'BETB') return { low_cents: 220, typical_cents: 286, high_cents: 330, n: 0, ratio_bps: 13000, note: 'Starting guess, not Yu-Gi-Oh data. Replace it with your own Whatnot history.' };
      return { low_cents: null, typical_cents: null, high_cents: null, n: 2, ratio_bps: null, reason: 'Needs at least 5 real sales; you have 2.' };
    }
    fail('Mock has no answer for ' + method + ' ' + p);
  }

  window.YGOMOCK = { handle: handle };

  /* Test driver for screenshots: ?mock=1&demo=<name> clicks through to a state. Mock mode only. */
  var demo = (/[?&]demo=([\w-]+)/.exec(location.search) || [])[1];
  if (!demo) return;
  function put(k, v) { try { localStorage.setItem('ygomath.' + k, JSON.stringify(v)); } catch (e) { /* ignore */ } }
  function waitFor(test, then, tries) {
    var hit = test();
    if (hit) { then(hit); return; }
    if ((tries || 0) > 100) return;
    setTimeout(function () { waitFor(test, then, (tries || 0) + 1); }, 40);
  }
  function btn(text) {
    return function () {
      return Array.prototype.filter.call(document.querySelectorAll('button'), function (b) { return b.textContent.trim() === text && b.offsetParent !== null; })[0];
    };
  }
  function type(key, val) {
    var i = document.querySelector('#tab-plan .field[data-key="' + key + '"] input');
    if (i) { i.value = val; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }
  }
  try { localStorage.clear(); } catch (e) { /* ignore */ }
  var singles = { packs: '24', mode: 'auction', price_low_cents: '3', price_typical_cents: '$4.50', price_high_cents: '8', sell_through_bps: '100', packs_per_buyer: '2', kept_packs: '0', giveaways: '3', giveaway_prize_cents: '', giveaway_bundled_bps: '50', refund_bps: '0', promo_cents: '0' };
  if (demo === 'plan' || demo === 'plan-loss') {
    put('plan.format', 'single_packs');
    waitFor(btn('Work it out'), function (b) { type('price_low_cents', '3'); type('price_typical_cents', '$4.50'); type('price_high_cents', '8'); b.click(); });
  }
  if (demo === 'plan-bad') {
    put('plan.format', 'single_packs');
    waitFor(btn('Work it out'), function (b) { type('price_low_cents', '9'); type('price_typical_cents', 'abc'); type('packs', ''); b.click(); });
  }
  if (demo === 'plan-rtyh') {
    put('plan.format', 'rtyh_one_price');
    waitFor(btn('Work it out'), function (b) { type('run_price_low_cents', '25'); type('run_price_typical_cents', '30'); type('run_price_high_cents', '45.00'); b.click(); });
  }
  if (demo === 'plan-api-error') {
    put('plan.format', 'single_packs');
    put('form.single_packs', singles);
    waitFor(btn('Work it out'), function (b) { window.YGOMOCK.handle = function () { var e = new Error('Lowest price must be at least $0.01.'); e.mockStatus = 400; throw e; }; b.click(); });
  }
  if (demo === 'compare') {
    put('form.single_packs', singles);
    put('form.pack_break', { slots: '', slot_price_low_cents: '4', slot_price_typical_cents: '5.50', slot_price_high_cents: '9', mode: 'random', sell_through_bps: '95', unsold: 'keep', slots_per_buyer: '2', giveaways: '0', giveaway_prize_cents: '', giveaway_bundled_bps: '50', refund_bps: '0', promo_cents: '0' });
    put('form.rtyh_one_price', { run_price_low_cents: '25', run_price_typical_cents: '30', run_price_high_cents: '45', hit_rarities: ['Secret Rare'], manual_per_pack: '', target_hits: '1', pack_min: '0', pack_max: '0', runs: '0', out_of_stock: 'refund', extra_pack_cents: '', runs_per_buyer: '1', seller_keeps_value_cents: '0', giveaways: '0', giveaway_prize_cents: '', giveaway_bundled_bps: '50', refund_bps: '0', promo_cents: '0' });
    waitFor(function () { var b = btn('Compare')(); return b && b.onclick ? b : null; }, function (b) { b.click(); });
  }
  if (demo === 'live' || demo === 'live-give' || demo === 'live-sold') {
    put('live.id', 2); put('live.price', '5.00');
    if (demo === 'live-give') waitFor(btn('Giveaway'), function (b) { b.click(); });
    if (demo === 'live-sold') waitFor(btn('Pack sold'), function (b) { b.click(); });
  }
  if (demo === 'live-run') {
    db.sessions[1].format = 'rtyh_one_price';
    put('live.id', 2);
  }
  if (demo === 'inv-form') waitFor(btn('Add a batch'), function (b) { b.click(); waitFor(btn('Save batch'), function (s) { s.click(); }); });
  if (demo === 'history') waitFor(btn('Details'), function (b) { b.click(); });
})();
