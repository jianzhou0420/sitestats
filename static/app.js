// The sitestats page: fetches the server's payloads and draws them.
// No dependencies; charts are plain SVG and HTML. Every text comes from i18n.js.
(function () {
  'use strict';

  var REALTIME_EVERY = 60 * 1000;
  var STATS_EVERY = 10 * 60 * 1000;
  var OUTBOUND_FIRST = 15;
  var REALTIME_DAILY_TOKENS = 200000;  // GA's daily quota of the realtime report, per property
  var SVG = 'http://www.w3.org/2000/svg';
  var DEVICE_COLORS = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)'];

  // What the stats sections show: a range key ('today', '7d', …) or one day ('2026-12-03').
  var range = '30d';
  var DAY = /^\d{4}-\d{2}-\d{2}$/;
  // The days a single day can be picked from, {first, today}; known after the first payload.
  var dayBounds = null;
  // The site the numbers are about and the city of its reporting time zone; the server says both.
  var siteHost = '';
  var zoneName = '';
  var lastStats = null;
  var lastGithub = null;
  var lastSearch = null;
  var lastVisitors = null;
  // The visitor list: what is filtered in, how it is sorted, which page is shown, which visitors are unfolded.
  var VISITORS_PER_PAGE = 50;
  var vFilter = { text: '', flags: {}, person: null, sort: 'recent' };
  var vPage = 0;
  var vOpen = {};
  var lastRealtime = null;
  var outboundExpanded = false;

  var $ = function (id) { return document.getElementById(id); };
  var fmt = function (n) { return Number(n).toLocaleString('en-US'); };

  // ---- language ---------------------------------------------------------------

  // The language is the one this browser chose with the switch in the header, else the server's (config.LANGUAGE).
  var TEXT = window.SITESTATS_TEXT;
  var LANG_KEY = 'sitestats-lang';
  var lang = null;
  try { lang = localStorage.getItem(LANG_KEY); } catch (e) { /* storage unavailable: the server's language */ }
  if (!TEXT[lang]) lang = document.documentElement.lang;
  if (!TEXT[lang]) lang = 'en';
  document.documentElement.lang = lang;

  // The text `key` in the page's language; {name} in it is replaced by vars.name.
  function t(key, vars) {
    var text = TEXT[lang][key];
    if (text === undefined) text = TEXT.en[key];
    if (text === undefined) return key;
    if (typeof text === 'function') return text(vars || {});
    if (typeof text !== 'string') return text;
    return text.replace(/\{(\w+)\}/g, function (all, name) { return vars && vars[name] !== undefined ? vars[name] : all; });
  }
  var tn = function (key, n) { return t(key, { n: n }); };
  var dur = function (seconds) { return t('dur', { s: seconds }); };
  var deviceName = function (device) { return TEXT[lang]['device.' + device] || device; };
  var paren = function (text) { return text ? t('paren', { text: text }) : ''; };

  // The fixed texts of index.html: data-i18n names the text of an element, data-i18n-label its
  // aria-label (and title, where it has one), data-i18n-placeholder its placeholder.
  document.title = t('title');
  Array.prototype.forEach.call(document.querySelectorAll('[data-i18n]'), function (node) { node.textContent = t(node.dataset.i18n); });
  Array.prototype.forEach.call(document.querySelectorAll('[data-i18n-label]'), function (node) {
    node.setAttribute('aria-label', t(node.dataset.i18nLabel));
    if (node.hasAttribute('title')) node.title = t(node.dataset.i18nLabel);
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-i18n-placeholder]'), function (node) { node.placeholder = t(node.dataset.i18nPlaceholder); });
  $('lang').addEventListener('click', function () {
    var others = Object.keys(TEXT).filter(function (code) { return code !== lang; });
    try { localStorage.setItem(LANG_KEY, others[0]); } catch (e) { return; }
    location.reload();
  });

  var pct = function (share) { return Math.round(100 * share) + '%'; };

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') node.textContent = attrs[k];
      else if (k === 'tip') node.dataset.tip = attrs[k];
      else node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { node.appendChild(c); });
    return node;
  }

  function svg(tag, attrs) {
    var node = document.createElementNS(SVG, tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') node.textContent = attrs[k];
      else node.setAttribute(k, attrs[k]);
    });
    return node;
  }

  // ---- tooltip -------------------------------------------------------------

  var tip = $('tip');
  function showTip(text, x, y) {
    tip.textContent = text;
    tip.hidden = false;
    var w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, x + 12)) + 'px';
    tip.style.top = (y - h - 10 < 6 ? y + 16 : y - h - 10) + 'px';
  }
  function hideTip() { tip.hidden = true; }
  document.addEventListener('mousemove', function (e) {
    var host = e.target.closest && e.target.closest('[data-tip]');
    if (host) showTip(host.dataset.tip, e.clientX, e.clientY);
    else if (!e.target.closest('.chart')) hideTip();
  });

  // ---- chart pieces --------------------------------------------------------

  function niceMax(value) {
    if (value <= 4) return 4;
    var pow = Math.pow(10, Math.floor(Math.log10(value)));
    var steps = [1, 2, 4, 5, 8, 10];
    for (var i = 0; i < steps.length; i++) if (steps[i] * pow >= value) return steps[i] * pow;
    return 10 * pow;
  }

  // One series over time: 2px line, 10% wash, crosshair + tooltip on hover.
  // `unit` names the counted thing of the tooltip, e.g. 'n.visitors'.
  function lineChart(host, points, key, unit) {
    host.textContent = '';
    if (!points.length) { host.appendChild(el('div', { class: 'empty', text: t('noData') })); return; }
    var W = Math.max(260, host.clientWidth), H = 190;
    var m = { l: 38, r: 14, t: 10, b: 24 };
    var max = niceMax(Math.max.apply(null, points.map(function (p) { return p[key]; })));
    var n = points.length;
    var x = function (i) { return n === 1 ? (m.l + W - m.r) / 2 : m.l + i * (W - m.l - m.r) / (n - 1); };
    var y = function (v) { return m.t + (H - m.t - m.b) * (1 - v / max); };
    var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, height: H, role: 'img' });

    [0, max / 2, max].forEach(function (tick) {
      root.appendChild(svg('line', { class: tick === 0 ? 'base' : 'grid', x1: m.l, x2: W - m.r, y1: y(tick), y2: y(tick) }));
      root.appendChild(svg('text', { x: m.l - 8, y: y(tick) + 4, 'text-anchor': 'end', text: fmt(tick) }));
    });

    var slots = Math.max(2, Math.min(n, Math.floor((W - m.l - m.r) / 80)));
    var seen = {};
    for (var s = 0; s < slots; s++) {
      var i = slots === 1 ? 0 : Math.round(s * (n - 1) / (slots - 1));
      if (seen[i]) continue;
      seen[i] = true;
      var label = points[i].label.length === 10 ? points[i].label.slice(5) : points[i].label;
      root.appendChild(svg('text', {
        x: x(i), y: H - 6, text: label,
        'text-anchor': i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'
      }));
    }

    var path = points.map(function (p, i) { return (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p[key]).toFixed(1); }).join(' ');
    root.appendChild(svg('path', { class: 'area', d: path + ' L' + x(n - 1).toFixed(1) + ' ' + y(0) + ' L' + x(0).toFixed(1) + ' ' + y(0) + ' Z' }));
    root.appendChild(svg('path', { class: 'line', d: path }));

    var cross = svg('line', { class: 'cross', y1: m.t, y2: y(0), visibility: 'hidden' });
    var dot = svg('circle', { class: 'dot', r: 5, visibility: 'hidden' });
    root.appendChild(cross);
    root.appendChild(dot);
    var hit = svg('rect', { x: m.l - 6, y: 0, width: W - m.l - m.r + 12, height: H, fill: 'transparent' });
    hit.addEventListener('mousemove', function (e) {
      var box = root.getBoundingClientRect();
      var px = (e.clientX - box.left) * W / box.width;
      var i = n === 1 ? 0 : Math.max(0, Math.min(n - 1, Math.round((px - m.l) * (n - 1) / (W - m.l - m.r))));
      cross.setAttribute('x1', x(i)); cross.setAttribute('x2', x(i)); cross.setAttribute('visibility', 'visible');
      dot.setAttribute('cx', x(i)); dot.setAttribute('cy', y(points[i][key])); dot.setAttribute('visibility', 'visible');
      showTip(points[i].label + ' · ' + tn(unit, points[i][key]), e.clientX, e.clientY);
    });
    hit.addEventListener('mouseleave', function () {
      cross.setAttribute('visibility', 'hidden'); dot.setAttribute('visibility', 'hidden'); hideTip();
    });
    root.appendChild(hit);
    host.appendChild(root);
  }

  // Visitors per minute over the last 30 minutes, oldest on the left.
  function minuteColumns(host, perMinute) {
    host.textContent = '';
    var W = Math.max(220, host.clientWidth), H = 96;
    var m = { l: 4, r: 4, t: 8, b: 20 };
    var n = perMinute.length;
    var max = Math.max(1, Math.max.apply(null, perMinute));
    var slot = (W - m.l - m.r) / n;
    var width = Math.min(24, slot - 2);
    var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, height: H, role: 'img' });
    root.appendChild(svg('line', { class: 'base', x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b }));
    perMinute.forEach(function (value, minutesAgo) {
      var cx = m.l + (n - 1 - minutesAgo + 0.5) * slot;
      var h = value ? Math.max(4, (H - m.t - m.b) * value / max) : 2;
      var top = H - m.b - h;
      var r = Math.min(4, width / 2, h);
      var d = 'M' + (cx - width / 2) + ' ' + (H - m.b) + ' V' + (top + r) +
        ' Q' + (cx - width / 2) + ' ' + top + ' ' + (cx - width / 2 + r) + ' ' + top +
        ' H' + (cx + width / 2 - r) + ' Q' + (cx + width / 2) + ' ' + top + ' ' + (cx + width / 2) + ' ' + (top + r) +
        ' V' + (H - m.b) + ' Z';
      root.appendChild(svg('path', { class: value ? 'col' : 'col-zero', d: d }));
      var hit = svg('rect', { x: cx - slot / 2, y: 0, width: slot, height: H - m.b, fill: 'transparent' });
      var text = (minutesAgo === 0 ? t('live.thisMinute') : tn('live.minutesAgo', minutesAgo)) + ' · ' + tn('n.visitors', value);
      hit.addEventListener('mousemove', function (e) { showTip(text, e.clientX, e.clientY); });
      hit.addEventListener('mouseleave', hideTip);
      root.appendChild(hit);
    });
    root.appendChild(svg('text', { x: m.l, y: H - 5, 'text-anchor': 'start', text: t('live.30ago') }));
    root.appendChild(svg('text', { x: W - m.r, y: H - 5, 'text-anchor': 'end', text: t('live.now') }));
    host.appendChild(root);
  }

  // A ranked list of horizontal bars; rows: {label, sub, value, text, extra, tip}.
  // `text` replaces the printed value; `reserve` = px kept free right of the longest bar for it.
  function bars(host, rows, emptyText, reserve) {
    reserve = reserve || 96;
    host.textContent = '';
    if (!rows.length) { host.appendChild(el('div', { class: 'empty', text: emptyText || t('noData') })); return; }
    var max = Math.max.apply(null, rows.map(function (r) { return r.value; })) || 1;
    rows.forEach(function (r) { host.appendChild(barRow(r, max, reserve)); });
  }

  // One row of such a list; `max` = the value a full-width bar stands for.
  function barRow(r, max, reserve) {
    var label = el('div', { class: 'bar-label', text: r.label });
    if (r.sub) label.appendChild(el('span', { class: 'bar-sub', text: r.sub }));
    var value = el('span', { class: 'bar-value', text: r.text || fmt(r.value) });
    if (r.extra) value.appendChild(el('small', { text: ' ' + r.extra }));
    var fill = el('div', { class: 'bar-fill', style: 'flex: 0 0 calc(' + (r.value / max).toFixed(4) + ' * (100% - ' + reserve + 'px))' });
    return el('div', { class: 'bar-row', tip: r.tip || (r.label + ' · ' + fmt(r.value)) },
      [label, el('div', { class: 'bar-track' }, [fill, value])]);
  }

  // Countries by visitors; a click on a country unfolds its cities under it, on the same scale.
  var placesOpen = {};
  function drawPlaces(data) {
    var host = $('countries');
    host.textContent = '';
    if (!data.countries.length) { host.appendChild(el('div', { class: 'empty', text: t('noData') })); $('places-all').hidden = true; return; }
    var cities = {};
    data.cities.forEach(function (c) { (cities[c.country] = cities[c.country] || []).push(c); });
    var max = Math.max.apply(null, data.countries.map(function (r) { return r.value; })) || 1;
    var withCities = data.countries.filter(function (r) { return cities[r.label]; });
    data.countries.forEach(function (r) {
      var name = r.label === '(not set)' ? t('unknown') : r.label;
      var inside = cities[r.label] || [];
      var open = !!placesOpen[r.label] && inside.length > 0;
      var row = barRow({ label: name, value: r.value, extra: inside.length ? tn('places.cities', inside.length) : '',
        tip: name + ' · ' + tn('n.visitors', r.value) + (inside.length ? tn(open ? 'places.collapse' : 'places.expand', inside.length) : '') }, max, 150);
      row.className += ' place' + (open ? ' open' : '') + (inside.length ? '' : ' leaf');
      row.firstChild.insertBefore(el('span', { class: 'bar-caret', text: '▶' }), row.firstChild.firstChild);
      if (inside.length) {
        var toggle = function () { placesOpen[r.label] = !open; drawPlaces(data); };
        row.setAttribute('role', 'button');
        row.setAttribute('tabindex', '0');
        row.setAttribute('aria-expanded', open ? 'true' : 'false');
        row.addEventListener('click', toggle);
        row.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
      }
      host.appendChild(row);
      if (open) inside.forEach(function (c) {
        var city = c.label === '(not set)' ? t('unknownCity') : c.label;
        var sub = barRow({ label: city, value: c.value, tip: t('places.cityTip', { city: city, country: name, visitors: tn('n.visitors', c.value) }) }, max, 150);
        sub.className += ' sub';
        host.appendChild(sub);
      });
    });
    var allOpen = withCities.length > 0 && withCities.every(function (r) { return placesOpen[r.label]; });
    $('places-all').hidden = !withCities.length;
    $('places-all').textContent = t(allOpen ? 'collapseAll' : 'expandAll');
    $('places-all').onclick = function () {
      withCities.forEach(function (r) { placesOpen[r.label] = !allOpen; });
      drawPlaces(data);
    };
  }

  function miniList(host, rows, emptyText) {
    host.textContent = '';
    if (!rows.length) { host.appendChild(el('div', { class: 'empty', text: emptyText })); return; }
    rows.slice(0, 5).forEach(function (r) {
      host.appendChild(el('div', { class: 'mini-row', tip: r.label + ' · ' + fmt(r.value) },
        [el('span', { text: r.label }), el('span', { text: fmt(r.value) })]));
    });
  }

  // World map coloured by visitors: one hue, log scale, grey = no visitors. Shapes come from static/world.json (build_map.py).
  var world = null;
  var worldAsked = false;
  function drawMap(rows) {
    var host = $('map');
    if (!world) {
      if (!worldAsked) {
        worldAsked = true;
        fetch('/static/world.json').then(function (r) { return r.json(); }).then(function (data) {
          world = data;
          if (lastStats) drawMap(lastStats.country_map);
        }).catch(function () { host.textContent = ''; });
      }
      return;
    }
    host.textContent = '';
    // world.merged names the places whose visitors the map counts into another place's shape
    var byCode = {};
    var max = 1;
    rows.forEach(function (r) {
      var code = world.merged[r.code] || r.code;
      var row = byCode[code] || (byCode[code] = { code: code, label: world.names[code] || r.label, value: 0 });
      row.value += r.value;
      if (row.value > max) max = row.value;
    });
    rows = Object.keys(byCode).map(function (code) { return byCode[code]; });
    var shade = function (value) {
      var t = max === 1 ? 1 : Math.log(value) / Math.log(max);
      return 'color-mix(in oklab, var(--seq-high) ' + (100 * t).toFixed(1) + '%, var(--seq-low))';
    };
    var root = svg('svg', { viewBox: '0 0 ' + world.width + ' ' + world.height, role: 'img' });
    var onMap = {};
    world.countries.forEach(function (c) {
      var row = c.code && byCode[c.code];
      if (row) onMap[c.code] = true;
      var shape = svg('path', { class: 'land', d: c.d, fill: row ? shade(row.value) : 'var(--map-empty)' });
      shape.dataset.tip = row ? row.label + ' · ' + tn('n.visitors', row.value) : c.name + ' · ' + t('map.none');
      root.appendChild(shape);
    });
    Object.keys(world.points).forEach(function (code) {
      var row = byCode[code];
      if (!row) return;
      onMap[code] = true;
      var dot = svg('circle', { class: 'place', cx: world.points[code][0], cy: world.points[code][1], r: 6, fill: shade(row.value) });
      dot.dataset.tip = row.label + ' · ' + tn('n.visitors', row.value);
      root.appendChild(dot);
    });
    host.appendChild(root);

    var legend = $('map-legend');
    legend.textContent = '';
    legend.appendChild(el('span', { text: t('map.one') }));
    legend.appendChild(el('span', { class: 'ramp' }));
    legend.appendChild(el('span', { text: tn('map.max', fmt(max)) }));
    legend.appendChild(el('span', { class: 'none' }));
    legend.appendChild(el('span', { text: t('map.none') }));
    var missing = rows.filter(function (r) { return !onMap[r.code] && r.label !== '(not set)'; });
    if (missing.length) {
      legend.appendChild(el('span', { text: t('map.missing', { list: missing.map(function (r) { return r.label + ' ' + fmt(r.value); }).join(t('comma')) }) }));
    }
  }

  // ---- sections ------------------------------------------------------------

  function sourceLabel(row) {
    if (row.source === '(direct)') return { label: t('source.direct'), sub: '' };
    if (row.source === '(not set)') return { label: t('unknown'), sub: '' };
    if (row.medium === 'organic') return { label: row.source, sub: t('source.search') };
    if (row.medium === 'referral') return { label: row.source, sub: t('source.link') };
    return { label: row.source, sub: row.medium === '(not set)' ? '' : row.medium };
  }

  function drawRealtime(data) {
    $('live-users').textContent = fmt(data.active_users);
    $('live-events').textContent = t('live.events', { views: data.page_views, clicks: data.outbound_clicks });
    minuteColumns($('live-minutes'), data.per_minute);
    miniList($('live-countries'), data.countries, t('live.nobody'));
    miniList($('live-pages'), data.pages, t('live.nobody'));
    var r = data.reading;
    var at = data.fetched_at.slice(11, 16);
    $('live-note').textContent = r.error
      ? t('live.noteError', { at: at, error: r.error })
      : t('live.note', { at: at, minutes: Math.round(r.every / 60),
        left: r.tokens_left === null ? null : Math.round(100 * r.tokens_left / REALTIME_DAILY_TOKENS) });
  }

  function drawOutbound(data) {
    var host = $('outbound');
    host.textContent = '';
    $('outbound-count').textContent = data.outbound_total ? tn('out.count', fmt(data.outbound_total)) : '';
    $('outbound-note').textContent = t('out.note', { day: data.outbound_cutover });
    if (!data.outbound.length) { host.appendChild(el('div', { class: 'empty', text: t('out.empty') })); return; }
    var rows = outboundExpanded ? data.outbound : data.outbound.slice(0, OUTBOUND_FIRST);
    var max = data.outbound[0].value || 1;
    var body = el('tbody');
    rows.forEach(function (r) {
      var link = el('td', { class: 'link' });
      if (r.text) link.appendChild(el('b', { text: r.text }));
      link.appendChild(el('a', { href: r.url, target: '_blank', rel: 'noopener noreferrer', text: r.url.replace(/^https?:\/\//, '') }));
      var fill = el('div', { class: 'bar-fill', style: 'flex: 0 0 calc(' + (r.value / max).toFixed(4) + ' * (100% - 44px))' });
      body.appendChild(el('tr', { tip: r.page + ' → ' + r.url + ' · ' + tn('n.times', r.value) }, [
        el('td', { class: 'page', text: r.page }), link,
        el('td', { class: 'n' }, [el('div', { class: 'bar-track' }, [fill, el('span', { class: 'bar-value', text: fmt(r.value) })])])
      ]));
    });
    var head = el('thead', {}, [el('tr', {}, [el('th', { text: t('out.page') }), el('th', { text: t('out.link') }), el('th', { text: t('out.clicks') })])]);
    host.appendChild(el('div', { class: 'scroll' }, [el('table', {}, [head, body])]));
    if (data.outbound.length > OUTBOUND_FIRST) {
      var more = el('button', { class: 'more', text: outboundExpanded ? tn('out.first', OUTBOUND_FIRST) : tn('out.all', data.outbound.length) });
      more.addEventListener('click', function () { outboundExpanded = !outboundExpanded; drawOutbound(data); });
      host.appendChild(more);
    }
  }

  function drawDevices(data) {
    var host = $('devices');
    host.textContent = '';
    var total = data.devices.reduce(function (sum, d) { return sum + d.value; }, 0);
    if (!total) { host.appendChild(el('div', { class: 'empty', text: t('noData') })); return; }
    var seg = el('div', { class: 'seg' });
    var legend = el('div', { class: 'legend' });
    data.devices.slice(0, 3).forEach(function (d, i) {
      var name = deviceName(d.label);
      var share = Math.round(100 * d.value / total) + '%';
      var text = name + ' · ' + tn('n.visitors', d.value) + ' · ' + share;
      seg.appendChild(el('div', { style: 'flex: ' + d.value + ' 0 0; background: ' + DEVICE_COLORS[i], tip: text }));
      legend.appendChild(el('span', { tip: text }, [
        el('span', { class: 'sw', style: 'background: ' + DEVICE_COLORS[i] }),
        document.createTextNode(name + ' ' + fmt(d.value)), el('small', { text: share })
      ]));
    });
    host.appendChild(seg);
    host.appendChild(legend);
  }

  function drawStats(data) {
    var h = data.headline;
    [['t-today', h.today], ['t-7', h.last7], ['t-30', h.last30]].forEach(function (pair) {
      $(pair[0]).textContent = fmt(pair[1].visitors);
      $(pair[0] + '-v').textContent = tn('n.views', pair[1].views);
    });
    dayBounds = { first: data.range.first, today: data.local.today };
    $('day').min = dayBounds.first;
    $('day').max = dayBounds.today;
    syncDayButtons();

    $('t-range-label').textContent = data.range.key === 'all' ? t('range.allSince', { month: data.range.start.slice(0, 7) })
      : data.range.key === 'day' ? data.range.start : t('tile.range');
    $('t-range').textContent = fmt(data.totals.visitors);
    $('t-range-v').textContent = tn('n.views', data.totals.views);

    var per = { per: { day: t('per.day'), month: t('per.month'),
      hour: data.range.key === 'today' ? t('per.hourToday') : t('per.hourOf', { day: data.range.start.slice(5) }) }[data.series.unit] };
    $('series-visitors-title').textContent = t('title.visitors', per);
    $('series-views-title').textContent = t('title.views', per);
    lineChart($('series-visitors'), data.series.points, 'visitors', 'n.visitors');
    lineChart($('series-views'), data.series.points, 'views', 'n.views');

    var e = data.engagement;
    var visited = data.totals.sessions > 0;
    $('e-rate').textContent = visited ? pct(e.rate) : '–';
    $('e-session').textContent = visited ? dur(e.session_seconds) : '–';
    $('e-pages').textContent = visited ? e.views_per_session.toFixed(2) : '–';
    $('e-returning').textContent = fmt(e.returning);
    $('e-new').textContent = tn('eng.new', fmt(e['new']));

    drawMap(data.country_map);
    $('country-count').textContent = tn('count.total', data.country_count);
    drawPlaces(data);
    bars($('pages'), data.pages.map(function (r) {
      return { label: r.label, value: r.value, extra: '(' + fmt(r.visitors) + ')',
        tip: r.label + ' · ' + tn('n.views', r.value) + ' · ' + tn('n.visitors', r.visitors) };
    }));
    var notSet = function (label, unknown) { return label === '(not set)' || label === '' ? unknown : label; };
    var visitors = function (r) {
      var label = notSet(r.label, t('unknown'));
      return { label: label, value: r.value, tip: label + ' · ' + tn('n.visitors', r.value) };
    };
    bars($('languages'), data.languages.map(visitors));
    bars($('browsers'), data.browsers.map(visitors));
    bars($('systems'), data.systems.map(visitors));
    bars($('page-time'), data.page_time.map(function (r) {
      return { label: r.label, value: r.value, text: dur(r.value), extra: '(' + fmt(r.visitors) + ')',
        tip: t('pages.timeTip', { label: r.label, dur: dur(r.value), visitors: tn('n.visitors', r.visitors) }) };
    }), null, 132);
    bars($('scrolls'), data.scrolls.map(function (r) {
      var share = r.views ? pct(Math.min(1, r.value / r.views)) : '';
      return { label: r.label, value: r.value, extra: share && '(' + share + ')',
        tip: r.label + ' · ' + tn('n.scrolls', r.value) + (share && t('pages.scrollShare', { views: fmt(r.views), share: share })) };
    }), t('pages.noScrolls'), 110);
    bars($('landing'), data.landing.map(function (r) {
      var label = notSet(r.label, t('unknown'));
      return { label: label, value: r.value, tip: label + ' · ' + tn('n.started', r.value) };
    }));
    bars($('sources'), data.sources.map(function (r) {
      var name = sourceLabel(r);
      return { label: name.label, sub: name.sub, value: r.value, tip: r.source + ' / ' + r.medium + ' · ' + tn('n.sessions', r.value) };
    }));
    drawOutbound(data);
    drawDevices(data);
  }

  // Views and clones of the GitHub repositories, over the same days as the stats.
  function drawGithub(data) {
    $('github-section').hidden = !!data.off;
    if (data.off) return;
    var per = { per: t(data.series.unit === 'month' ? 'per.month' : 'per.day') };
    $('gh-count').textContent = t('gh.count', { views: data.views_total, clones: data.clones_total });
    $('gh-series').hidden = data.series.points.length < 2;
    if (data.series.points.length >= 2) {
      $('gh-views-title').textContent = t('title.ghViews', per);
      $('gh-clones-title').textContent = t('title.ghClones', per);
      lineChart($('gh-views-series'), data.series.points, 'views', 'n.ghViews');
      lineChart($('gh-clones-series'), data.series.points, 'clones', 'n.clones');
    }
    var ranked = function (kind, unit) {
      return data.repos.filter(function (r) { return r[kind] > 0; })
        .sort(function (a, b) { return b[kind] - a[kind]; })
        .map(function (r) {
          var people = r[kind + '_daily_uniques'];
          return { label: r.label, sub: r.stars ? '★ ' + fmt(r.stars) : '', value: r[kind], extra: '(' + fmt(people) + ')',
            tip: data.owner + '/' + r.label + ' · ' + tn(unit, r[kind]) + tn('gh.uniques', fmt(people)) };
        });
    };
    bars($('gh-views'), ranked('views', 'n.ghViews'), t('gh.empty'));
    bars($('gh-clones'), ranked('clones', 'n.clones'), t('gh.empty'));
    bars($('gh-referrers'), data.referrers.map(function (r) {
      return { label: r.label, sub: r.repo, value: r.value, extra: '(' + fmt(r.visitors) + ')',
        tip: r.label + ' → ' + data.owner + '/' + r.repo + ' · ' + tn('n.ghViews', r.value) + ' · ' + tn('n.people', r.visitors) };
    }), t('gh.noReferrers'));
    $('gh-note').textContent = t('gh.note', { owner: data.owner, first: data.first_day, zone: zoneName });
  }

  // ---- visitors one by one ---------------------------------------------------

  var TRAIT_KEYS = ['country', 'city', 'browser', 'system', 'screen'];
  var set = function (x) { return x && x !== '(not set)'; };
  var placeOf = function (v) { return [v.city, v.country].filter(set).join(', ') || t('unknownPlace'); };
  var traitsOf = function (v) { return TRAIT_KEYS.map(function (k) { return v[k]; }).join('|'); };
  var visitorId = function (v) { return v.day + '|' + v.start + '|' + traitsOf(v); };
  // The same person on other days: same traits and same first day GA saw them (as the server counts them).
  var personOf = function (v) { return v.first_seen ? traitsOf(v) + '|' + v.first_seen : null; };
  // first_seen = the day GA first saw this browser; without it only GA's first_visit event of the day is known
  var isNew = function (v) { return v.first_seen ? v.first_seen === v.day : v.first_visit; };
  var stepsOf = function (v) { return v.sessions.reduce(function (all, s) { return all.concat(s.steps); }, []); };
  function pagesOf(v) {
    var pages = [];
    stepsOf(v).forEach(function (s) { if (s.kind === 'view' && pages.indexOf(s.page) < 0) pages.push(s.page); });
    return pages;
  }
  // Everything the search box looks through, in one lower-case string.
  function textOf(v) {
    var parts = [v.day, placeOf(v), v.region, v.browser, v.system, v.system_version, v.screen, v.phone, v.language, v.language_code,
      v.first_source, deviceName(v.device)];
    v.sessions.forEach(function (session) {
      var from = sourceLabel(session);
      parts.push(session.source, session.medium, from.label, from.sub);
      session.steps.forEach(function (s) { parts.push(s.page, s.url, s.text, s.name, s.referrer); });
    });
    return parts.filter(Boolean).join(' ').toLowerCase();
  }
  var FLAGS = [
    { key: 'back', test: function (v) { return !isNew(v); } },
    { key: 'new', test: isNew },
    { key: 'click', test: function (v) { return v.clicks > 0; } },
    { key: 'pages', test: function (v) { return pagesOf(v).length >= 2; } },
    { key: 'stay', test: function (v) { return v.engaged_seconds >= 30; } }
  ];
  var SORTS = {
    stay: function (a, b) { return b.engaged_seconds - a.engaged_seconds; },
    steps: function (a, b) { return stepsOf(b).length - stepsOf(a).length; }
  };

  // What is known about a visitor, as [label, text] pairs; a field GA did not give is left out.
  // (Days stored before 2026-12-15 that GA no longer has carry fewer fields.)
  function visitorFacts(v) {
    var facts = [];
    facts.push([t('fact.place'), [v.city, v.region, v.country].filter(set).join(', ') || t('unknown')]);
    facts.push([t('fact.device'), [deviceName(v.device), v.phone, v.browser, set(v.system_version) ? v.system_version : v.system, v.screen].filter(set).join(' · ')]);
    if (set(v.language) || v.language_code) facts.push([t('fact.language'), [v.language, v.language_code].filter(set).join(' · ')]);
    if (v.first_seen) {
      var first = v.first_seen === v.day ? t('fact.thisDay') : v.first_seen;
      if (v.first_source) {
        var parts = v.first_source.split(' / ');
        var from = sourceLabel({ source: parts[0], medium: parts[1] || '' });
        first += t('fact.firstSource', { source: from.label + paren(from.sub) });
      }
      facts.push([t('fact.first'), first]);
    }
    if (v.came.days > 1) {
      var before = v.came.dates.filter(function (d) { return d < v.day; });
      var text = t('fact.cameText', { days: v.came.days, sessions: v.came.sessions });
      if (before.length) {
        var last = before[before.length - 1];
        text += t('fact.last', { day: last.slice(5), ago: Math.round((Date.parse(v.day) - Date.parse(last)) / 86400000) });
      }
      facts.push([t('fact.came'), text + t('fact.dates', { list: v.came.dates.map(function (d) { return d.slice(5); }).join(t('listSep')) })]);
    }
    if (v.engaged_seconds) {
      var pages = (v.pages || []).filter(function (p) { return p.seconds > 0; });
      facts.push([t('fact.stay'), t('fact.stayTotal', { dur: dur(v.engaged_seconds) }) + (pages.length > 1 || (pages.length === 1 && pages[0].seconds !== v.engaged_seconds)
        ? t('colon') + pages.map(function (p) { return p.page + ' ' + dur(p.seconds); }).join(' · ') : '')]);
    }
    return facts;
  }

  // Where a page was opened from, short: another page of this site as its path, anything else without the scheme.
  function referrerText(url) {
    var here = 'https://' + siteHost;
    if (url.indexOf(here) === 0) return t('ref.thisSite', { path: url.slice(here.length) || '/' });
    return url.replace(/^https?:\/\//, '').replace(/\/$/, '');
  }

  // What a visitor did, session by session; shown when their line is unfolded.
  function visitorBody(v) {
    var facts = el('div', { class: 'v-facts' });
    visitorFacts(v).forEach(function (fact) {
      facts.appendChild(el('span', { class: 'k', text: fact[0] }));
      facts.appendChild(el('span', { text: fact[1] }));
    });
    var steps = el('div', { class: 'v-steps' });
    v.sessions.forEach(function (session) {
      var from = sourceLabel(session);
      var box = el('div', { class: 'v-session' }, [el('div', { class: 'v-session-head',
        text: t('session.source', { source: session.source ? from.label + paren(from.sub) : t('unknown') }) })]);
      if (!session.steps.length) box.appendChild(el('div', { class: 'v-session-head', text: t('session.noViews') }));
      session.steps.forEach(function (step) {
        var times = step.count > 1 ? ' ×' + step.count : '';
        var what = el('span', { class: 'what' });
        if (step.kind === 'view') {
          what.textContent = t('step.view', { page: step.page }) + times;
          if (step.referrer) what.appendChild(el('span', { class: 'from', text: t('step.from', { from: referrerText(step.referrer) }), tip: step.referrer }));
        } else if (step.kind === 'scroll') what.textContent = t('step.scroll', { page: step.page }) + times;
        else if (step.kind === 'click') {
          what.textContent = t('step.click') + (step.text ? ' ' + step.text : '') + times;
          what.appendChild(el('a', { href: step.url, target: '_blank', rel: 'noopener noreferrer', text: step.url.replace(/^https?:\/\//, '') }));
        } else what.textContent = step.name + ' ' + step.page + times;
        box.appendChild(el('div', { class: 'v-step' }, [el('span', { class: 'time', text: step.time }), el('span', { class: 'dot ' + step.kind }), what]));
      });
      steps.appendChild(box);
    });
    return el('div', { class: 'vr-body' }, [facts, steps]);
  }

  // One visitor on one line (when, where, which pages, a few marks); a click unfolds what they did.
  function visitorItem(v, withDay) {
    var id = visitorId(v);
    var item = el('div', { class: 'vr' + (vOpen[id] ? ' open' : '') });
    var pages = pagesOf(v);
    var marks = [];
    if (v.came.days > 1) marks.push(el('span', { class: 'v-tag back', text: tn('mark.days', v.came.days) }));
    else if (!isNew(v)) marks.push(el('span', { class: 'v-tag', text: t('mark.returning') }));
    if (v.clicks) marks.push(el('span', { class: 'v-tag', text: tn('mark.links', v.clicks) }));
    if (v.engaged_seconds) marks.push(el('span', { class: 'v-tag', text: dur(v.engaged_seconds) }));
    var head = el('button', { class: 'vr-head', 'aria-expanded': vOpen[id] ? 'true' : 'false' }, [
      el('span', { class: 'vr-caret', text: '▶' }),
      el('span', { class: 'vr-time', text: (withDay ? v.day.slice(5) + ' ' : '') + v.start + (v.end !== v.start ? '–' + v.end : '') }),
      el('span', { class: 'vr-place', text: placeOf(v) }),
      el('span', { class: 'vr-pages', text: pages.length ? pages.slice(0, 4).join(' → ') + (pages.length > 4 ? ' → …' : '') : t('session.noViews') }),
      el('span', { class: 'vr-badges' }, marks)]);
    head.addEventListener('click', function () {
      if (vOpen[id]) delete vOpen[id]; else vOpen[id] = true;
      item.parentNode.replaceChild(visitorItem(v, withDay), item);
    });
    item.appendChild(head);
    if (vOpen[id]) item.appendChild(visitorBody(v));
    return item;
  }

  // The visitors that pass the search box, the switches and the "only this person" choice, in the chosen order.
  function filteredVisitors(data) {
    var words = vFilter.text.toLowerCase().split(/\s+/).filter(Boolean);
    var list = data.visitors.filter(function (v) {
      if (vFilter.person && personOf(v) !== vFilter.person.key) return false;
      for (var i = 0; i < FLAGS.length; i++) if (vFilter.flags[FLAGS[i].key] && !FLAGS[i].test(v)) return false;
      if (!words.length) return true;
      var text = textOf(v);
      return words.every(function (w) { return text.indexOf(w) >= 0; });
    });
    return SORTS[vFilter.sort] ? list.slice().sort(SORTS[vFilter.sort]) : list;  // the server sends the most recent first
  }

  function drawPager(pages) {
    var host = $('v-pager');
    host.textContent = '';
    if (pages < 2) return;
    var go = function (page) { return function () { vPage = page; drawVisitorList(lastVisitors); $('visitors').scrollIntoView({ block: 'start' }); }; };
    var button = function (text, page, extra) {
      var b = el('button', Object.assign({ text: text }, extra || {}));
      b.addEventListener('click', go(page));
      return b;
    };
    host.appendChild(button('‹', vPage - 1, vPage === 0 ? { disabled: '', 'aria-label': t('pager.prev') } : { 'aria-label': t('pager.prev') }));
    var last = -1;
    for (var p = 0; p < pages; p++) {
      if (p !== 0 && p !== pages - 1 && Math.abs(p - vPage) > 2) continue;  // first, last, and two either side of the current
      if (p - last > 1) host.appendChild(el('span', { text: '…' }));
      host.appendChild(button(String(p + 1), p, p === vPage ? { class: 'on', 'aria-current': 'page' } : {}));
      last = p;
    }
    host.appendChild(button('›', vPage + 1, vPage === pages - 1 ? { disabled: '', 'aria-label': t('pager.next') } : { 'aria-label': t('pager.next') }));
  }

  function drawVisitorList(data) {
    var host = $('visitors');
    host.textContent = '';
    var manyDays = data.range.start !== data.range.end;
    var byDay = manyDays && !SORTS[vFilter.sort];  // a heading per day only while the list runs in time order
    host.className = manyDays && !byDay ? 'with-day' : '';
    var list = filteredVisitors(data);
    var pages = Math.max(1, Math.ceil(list.length / VISITORS_PER_PAGE));
    vPage = Math.min(Math.max(0, vPage), pages - 1);
    var filtering = list.length !== data.visitors.length;
    $('v-count').textContent = !data.total ? '' : t('vlist.count', { matching: filtering ? list.length : null, total: data.total,
      shown: data.visitors.length, page: vPage + 1, pages: pages });
    $('v-person').hidden = !vFilter.person;
    if (vFilter.person) {
      $('v-person').textContent = '';
      var clear = el('button', { class: 'chip', text: t('vlist.clear') });
      clear.addEventListener('click', function () { vFilter.person = null; vPage = 0; drawVisitorList(lastVisitors); });
      $('v-person').appendChild(el('span', { text: t('vlist.onlyPerson', { label: vFilter.person.label }) }));
      $('v-person').appendChild(clear);
    }
    if (!list.length) {
      host.appendChild(el('div', { class: 'empty', text: t(data.visitors.length ? 'vlist.noMatch' : data.first_day ? 'vlist.none' : 'vlist.noDetail') }));
    }
    var perDay = {};
    list.forEach(function (v) { perDay[v.day] = (perDay[v.day] || 0) + 1; });
    var shown = list.slice(vPage * VISITORS_PER_PAGE, (vPage + 1) * VISITORS_PER_PAGE);
    var day = null;
    shown.forEach(function (v) {
      if (byDay && v.day !== day) {
        day = v.day;
        host.appendChild(el('div', { class: 'v-day', text: t('vlist.day', { day: day.slice(5), weekday: t('weekdays')[new Date(day + 'T00:00:00Z').getUTCDay()], n: perDay[day] }) }));
      }
      host.appendChild(visitorItem(v, manyDays && !byDay));
    });
    var allOpen = shown.length > 0 && shown.every(function (v) { return vOpen[visitorId(v)]; });
    $('v-expand').textContent = t(allOpen ? 'collapseAll' : 'expandAll');
    $('v-expand').onclick = function () {
      shown.forEach(function (v) { if (allOpen) delete vOpen[visitorId(v)]; else vOpen[visitorId(v)] = true; });
      drawVisitorList(lastVisitors);
    };
    drawPager(pages);
  }

  FLAGS.forEach(function (flag) {
    var chip = el('button', { class: 'chip', text: t('flag.' + flag.key) });
    chip.addEventListener('click', function () {
      vFilter.flags[flag.key] = !vFilter.flags[flag.key];
      chip.classList.toggle('on', vFilter.flags[flag.key]);
      vPage = 0;
      if (lastVisitors) drawVisitorList(lastVisitors);
    });
    $('v-flags').appendChild(chip);
  });
  $('v-search').addEventListener('input', function () { vFilter.text = $('v-search').value; vPage = 0; if (lastVisitors) drawVisitorList(lastVisitors); });
  $('v-sort').addEventListener('change', function () { vFilter.sort = $('v-sort').value; vPage = 0; if (lastVisitors) drawVisitorList(lastVisitors); });

  // A visitor the realtime report saw and the standard report does not have yet: less is known about them.
  function liveRow(v, withDay) {
    var place = placeOf(v);
    var device = v.device.split(' + ').map(deviceName).filter(Boolean).join(' + ');
    var meta = el('div', { class: 'v-meta' }, [
      el('div', { class: 'v-when', text: (withDay ? v.day.slice(5) + ' ' : '') + v.start + (v.end !== v.start ? '–' + v.end : '') }),
      el('div', { class: 'v-where', text: place }), el('div', { class: 'v-device', text: device })]);
    var steps = el('div', { class: 'v-steps' });
    if (!v.steps.length) steps.appendChild(el('div', { class: 'v-session-head', text: t('livev.online') }));
    v.steps.forEach(function (step) {
      var times = step.count > 1 ? ' ×' + step.count : '';
      var text = step.kind === 'view' ? t('livev.view', { title: step.title }) : step.kind === 'scroll' ? t('livev.scroll') : t('step.click');
      steps.appendChild(el('div', { class: 'v-step' }, [el('span', { class: 'time', text: step.time }), el('span', { class: 'dot ' + step.kind }),
        el('span', { class: 'what', text: text + times })]));
    });
    return el('div', { class: 'v-row' }, [meta, steps]);
  }

  function drawVisitors(data) {
    var manyDays = data.range.start !== data.range.end;
    $('regulars-section').hidden = !data.regulars.length;
    $('r-count').textContent = t('reg.count', { n: data.regular_count, shown: data.regulars.length });
    bars($('regulars'), data.regulars.map(function (v) {
      var dates = v.came.dates;
      return { label: placeOf(v), sub: [v.browser, v.system, v.screen].join(' · '), value: v.came.days, text: tn('reg.days', v.came.days),
        extra: tn('reg.sessions', v.came.sessions),
        tip: t('reg.tip', { place: placeOf(v), first: v.first_seen, days: v.came.days, sessions: v.came.sessions, from: dates[0].slice(5), to: dates[dates.length - 1].slice(5) }) };
    }), null, 150);
    // A click on a regular lists every visit of that person: all days, only them.
    Array.prototype.forEach.call($('regulars').children, function (row, i) {
      var v = data.regulars[i];
      row.addEventListener('click', function () {
        vFilter.person = { key: personOf(v), label: placeOf(v) + ' · ' + [v.browser, v.system, v.screen].join(' · ') + t('reg.firstSeen', { day: v.first_seen }) };
        vPage = 0;
        if (range === 'all') drawVisitorList(lastVisitors); else select('all');
        $('v-search').scrollIntoView({ block: 'start' });
      });
    });
    $('r-note').textContent = t('reg.note', { since: data.kept_since });
    $('live-section').hidden = !data.live.length;
    $('l-count').textContent = data.live.length ? tn('count.people', data.live.length) : '';
    $('live-visitors').textContent = '';
    var twoDays = data.live.some(function (v) { return v.day !== data.live[0].day; });
    data.live.forEach(function (v) { $('live-visitors').appendChild(liveRow(v, manyDays || twoDays)); });
    drawVisitorList(data);
    $('v-note').textContent = t('vlist.note', { hasDetail: !!data.first_day, manyDays: manyDays, ga: data.ga_visitors, total: data.total,
      zone: zoneName, first: data.first_day });
  }

  // How the site shows up in Google Search, over the same days as the stats.
  function searchTable(host, rows, firstHeader, emptyText, label) {
    host.textContent = '';
    if (!rows.length) { host.appendChild(el('div', { class: 'empty', text: emptyText })); return; }
    var head = el('thead', {}, [el('tr', {}, [el('th', { text: firstHeader }), el('th', { class: 'num', text: t('s.clicks') }),
      el('th', { class: 'num', text: t('s.impressions') }), el('th', { class: 'num', text: t('s.ctr') }), el('th', { class: 'num', text: t('s.position') })])]);
    var body = el('tbody');
    rows.forEach(function (r) {
      body.appendChild(el('tr', {}, [el('td', { class: 'term', text: label ? label(r.label) : r.label }),
        el('td', { class: 'num', text: fmt(r.clicks) }), el('td', { class: 'num', text: fmt(r.impressions) }),
        el('td', { class: 'num', text: (100 * r.ctr).toFixed(1) + '%' }), el('td', { class: 'num', text: r.position.toFixed(1) })]));
    });
    host.appendChild(el('div', { class: 'scroll' }, [el('table', {}, [head, body])]));
  }

  function drawSearch(data) {
    $('search-section').hidden = !!data.off;
    if (data.off) return;
    var totals = data.totals;
    var any = totals.impressions > 0;
    $('s-clicks').textContent = fmt(totals.clicks);
    $('s-impressions').textContent = fmt(totals.impressions);
    $('s-ctr').textContent = any ? (100 * totals.ctr).toFixed(1) + '%' : '–';
    $('s-position').textContent = any ? totals.position.toFixed(1) : '–';
    var per = { per: t(data.series.unit === 'month' ? 'per.month' : 'per.day') };
    $('s-series').hidden = data.series.points.length < 2;
    if (data.series.points.length >= 2) {
      $('s-clicks-title').textContent = t('title.sClicks', per);
      $('s-impressions-title').textContent = t('title.sImpressions', per);
      lineChart($('s-clicks-series'), data.series.points, 'clicks', 'n.sClicks');
      lineChart($('s-impressions-series'), data.series.points, 'impressions', 'n.impressions');
    }
    $('s-query-count').textContent = data.query_count > data.queries.length ? t('s.queryCount', { shown: data.queries.length, total: fmt(data.query_count) }) : '';
    var none = t('s.none') + (data.first_day ? '' : t('s.added', { day: data.added }));
    searchTable($('s-queries'), data.queries, t('s.queries'), none);
    var origin = data.site.replace(/\/$/, '');
    searchTable($('s-pages'), data.pages, t('s.pages'), none, function (url) { return url.indexOf(origin) === 0 ? url.slice(origin.length) || '/' : url; });
    $('s-note').textContent = t('s.note', { first: data.first_day, last: data.last_day });
  }

  // ---- loading ---------------------------------------------------------------

  function load(url) {
    return fetch(url, { cache: 'no-store' }).then(function (resp) {
      if (resp.status === 401) { location.reload(); throw new Error(t('err.login')); }
      return resp.json().then(function (data) {
        if (data.error) throw new Error(data.error);
        return data;
      });
    });
  }

  function fail(err) {
    $('error').textContent = t('err.load', { message: err.message });
    $('error').hidden = false;
  }

  // The stats come from the server's local copy; say when that copy was pulled and whether a newer one is on its way.
  function stamp(data) {
    siteHost = data.local.site;
    $('pages-note').textContent = data.local.pages_note;
    zoneName = data.local.timezone;
    $('site').textContent = siteHost;
    var at = data.fetched_at;
    var when = (at.slice(0, 10) === data.local.today ? '' : at.slice(5, 10) + ' ') + at.slice(11, 16);
    $('updated').textContent = t('stamp', { when: when, zone: zoneName }) + (data.local.pulling ? t('stamp.pulling') : '');
    if (data.local.error && !data.local.pulling) {
      $('error').textContent = t('stamp.error', { when: when, error: data.local.error });
      $('error').hidden = false;
    } else {
      $('error').hidden = true;
    }
  }

  // Every loadView is one turn; answers and retries of an earlier turn are dropped.
  var turn = 0;
  var PULL_CHECK_EVERY = 1500;

  // Draw the local copy at `url`; while the server is pulling a newer one, ask again until it has arrived.
  function follow(url, mine, draw, onError) {
    load(url).then(function (data) {
      if (mine !== turn) return;
      draw(data);
      if (data.local.pulling) setTimeout(function () { if (mine === turn) follow(url, mine, draw, onError); }, PULL_CHECK_EVERY);
    }).catch(function (err) { if (mine === turn) onError(err); });
  }

  function loadView() {
    var mine = ++turn;
    var view = '?view=' + range;
    $('updated').textContent = t('loading');
    follow('/api/stats' + view, mine, function (data) { lastStats = data; drawStats(data); stamp(data); }, fail);
    follow('/api/github' + view, mine, function (data) { lastGithub = data; drawGithub(data); }, fail);
    follow('/api/visitors' + view, mine, function (data) { lastVisitors = data; drawVisitors(data); },
      function (err) { $('v-note').textContent = t('err.visitors', { message: err.message }); });
    // A failure here stays inside the section: the rest of the page does not depend on Search Console.
    follow('/api/search' + view, mine, function (data) { lastSearch = data; drawSearch(data); },
      function (err) { $('s-note').textContent = t('err.search', { message: err.message }); });
  }

  // The server reads GA's realtime report on its own timer; this only fetches its latest reading.
  // Trouble stays inside the realtime section: the rest of the page does not depend on it.
  function loadRealtime() {
    return load('/api/realtime').then(function (data) {
      lastRealtime = data;
      drawRealtime(data);
    }).catch(function (err) { $('live-note').textContent = t('err.realtime', { message: err.message }); });
  }

  // ---- choosing what to show -------------------------------------------------

  function shiftDay(iso, by) {
    var d = new Date(iso + 'T00:00:00Z');
    d.setUTCDate(d.getUTCDate() + by);
    return d.toISOString().slice(0, 10);
  }

  // The day the ‹ › buttons step from: the picked day, or today while a range is shown.
  function stepBase() {
    return DAY.test(range) ? range : dayBounds && dayBounds.today;
  }

  function syncDayButtons() {
    var base = stepBase();
    $('day-prev').disabled = !base || base <= dayBounds.first;
    $('day-next').disabled = !base || base >= dayBounds.today;
  }

  function select(next) {
    if (next === range) return;
    range = next;
    outboundExpanded = false;
    vPage = 0;
    var isDay = DAY.test(range);
    Array.prototype.forEach.call($('ranges').children, function (b) { b.classList.toggle('on', b.dataset.range === range); });
    $('day-box').classList.toggle('on', isDay);
    $('day').value = isDay ? range : '';
    syncDayButtons();
    loadView();
  }

  $('ranges').addEventListener('click', function (e) {
    var button = e.target.closest('button[data-range]');
    if (button) select(button.dataset.range);
  });

  // Chrome fires `change` on every keystroke that leaves a complete date (typing a
  // year passes through 0002, 0020, …), so a day outside the data is ignored, not corrected.
  $('day').addEventListener('change', function () {
    var value = $('day').value;
    if (!DAY.test(value)) return;
    if (dayBounds && (value < dayBounds.first || value > dayBounds.today)) return;
    select(value);
  });
  $('day-prev').addEventListener('click', function () { select(shiftDay(stepBase(), -1)); });
  $('day-next').addEventListener('click', function () { select(shiftDay(stepBase(), 1)); });

  function redraw() {
    if (lastStats) drawStats(lastStats);
    if (lastGithub) drawGithub(lastGithub);
    if (lastSearch) drawSearch(lastSearch);
    if (lastVisitors) drawVisitors(lastVisitors);
    if (lastRealtime) drawRealtime(lastRealtime);
  }

  var resizing;
  window.addEventListener('resize', function () {
    clearTimeout(resizing);
    resizing = setTimeout(redraw, 150);
  });

  // ---- tabs: the overview, and the visitors one by one; the address keeps which one (#visitors) ----

  function currentTab() { return location.hash === '#visitors' ? 'visitors' : 'overview'; }

  function applyTab() {
    var tab = currentTab();
    $('tab-overview').hidden = tab !== 'overview';
    $('tab-visitors').hidden = tab !== 'visitors';
    Array.prototype.forEach.call($('tabs').children, function (b) { b.classList.toggle('on', b.dataset.tab === tab); });
    redraw();  // charts measure their box, which has no width while its tab is hidden
  }

  $('tabs').addEventListener('click', function (e) {
    var button = e.target.closest('button[data-tab]');
    if (button && button.dataset.tab !== currentTab()) location.hash = button.dataset.tab === 'visitors' ? '#visitors' : '#overview';
  });
  window.addEventListener('hashchange', applyTab);

  // The visitors come from local copies, so asking again is cheap; it picks up what the realtime report saw since.
  function refreshVisitors() {
    var mine = turn;
    load('/api/visitors?view=' + range).then(function (data) {
      if (mine !== turn) return;
      lastVisitors = data;
      drawVisitors(data);
    }).catch(function () {});
  }

  applyTab();
  loadRealtime();
  loadView();
  // Opening the page makes the server bring every range up to date, so the other buttons answer at once.
  load('/api/pull').catch(function () {});
  setInterval(function () {
    loadRealtime();
    if (currentTab() === 'visitors') refreshVisitors();
  }, REALTIME_EVERY);
  setInterval(loadView, STATS_EVERY);
})();
