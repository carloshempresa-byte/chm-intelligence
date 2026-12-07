/* Lobby — painel do quarto de jogo.
 * Roda dentro do app Android TV (ponte window.Lobby) ou num navegador comum (modo prévia).
 * Escrito em JS conservador para funcionar em WebViews antigos de TV. */
(function () {
  'use strict';

  var CFG = {
    tz: 'America/Campo_Grande',
    city: 'Inocência',
    uf: 'MS',
    lat: -19.728,
    lon: -51.931,
    weatherEveryMs: 15 * 60 * 1000,
    psnEveryMs: 5000,
    dockIdleMs: 15000,
    nightFrom: 0, nightTo: 6   // escurece a tela de madrugada
  };

  var native = window.Lobby || null;
  var PREVIEW = !native;
  var $ = function (id) { return document.getElementById(id); };

  /* ------------------------------------------------------------ palco */
  var stage = $('stage');
  var shift = { x: 0, y: 0 };
  function fit() {
    var w = window.innerWidth, h = window.innerHeight;
    var s = Math.min(w / 1920, h / 1080);
    var ox = (w - 1920 * s) / 2 + shift.x, oy = (h - 1080 * s) / 2 + shift.y;
    var t = 'translate(' + ox + 'px,' + oy + 'px) scale(' + s + ')';
    stage.style.webkitTransform = t;
    stage.style.transform = t;
  }
  window.addEventListener('resize', fit);
  fit();
  // Proteção contra marca na tela: desloca alguns pixels a cada 3 minutos.
  setInterval(function () {
    shift.x = Math.round(Math.random() * 16 - 8);
    shift.y = Math.round(Math.random() * 12 - 6);
    fit();
  }, 3 * 60 * 1000);

  /* ------------------------------------------------------------ relógio */
  var fmtTime = new Intl.DateTimeFormat('pt-BR', { timeZone: CFG.tz, hour: '2-digit', minute: '2-digit', hour12: false });
  var fmtDate = new Intl.DateTimeFormat('pt-BR', { timeZone: CFG.tz, weekday: 'long', day: 'numeric', month: 'long' });
  var fmtHour = new Intl.DateTimeFormat('en-US', { timeZone: CFG.tz, hour: 'numeric', hour12: false });
  var fmtWeek = new Intl.DateTimeFormat('pt-BR', { timeZone: CFG.tz, weekday: 'short' });
  var fmtClock = new Intl.DateTimeFormat('pt-BR', { timeZone: CFG.tz, hour: '2-digit', minute: '2-digit', hour12: false });

  function cap(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; }

  var lastMinute = '';
  function tickClock() {
    var now = new Date();
    var t = fmtTime.format(now);
    if (t !== lastMinute) {
      lastMinute = t;
      $('clock').textContent = t;
      $('date').textContent = cap(fmtDate.format(now));
      var h = parseInt(fmtHour.format(now), 10) % 24;
      $('night').style.opacity = (h >= CFG.nightFrom && h < CFG.nightTo) ? '0.5' : '0';
      renderPsn(true); // atualiza "há X min"
    }
  }

  /* ------------------------------------------------------------ ícones */
  var SUN = '<circle cx="32" cy="32" r="11" fill="none" stroke="#ffd36b" stroke-width="3"/>' +
    '<g stroke="#ffd36b" stroke-width="3" stroke-linecap="round">' +
    '<path d="M32 8v6M32 50v6M8 32h6M50 32h6M15 15l4 4M45 45l4 4M15 49l4-4M45 19l4-4"/></g>';
  var MOON = '<path d="M40 12a20 20 0 1 0 12 30A17 17 0 0 1 40 12z" fill="none" stroke="#c9d6ee" stroke-width="3" stroke-linejoin="round"/>';
  var CLOUD = '<path d="M20 46h26a10 10 0 0 0 0-20 14 14 0 0 0-27-2A11 11 0 0 0 20 46z" fill="none" stroke="#dfe6f2" stroke-width="3" stroke-linejoin="round"/>';
  var SMALLSUN = '<circle cx="22" cy="22" r="8" fill="none" stroke="#ffd36b" stroke-width="3"/>' +
    '<g stroke="#ffd36b" stroke-width="3" stroke-linecap="round"><path d="M22 6v4M6 22h4M10.5 10.5l3 3M33.5 10.5l-3 3"/></g>';
  var RAIN = '<g stroke="#6fb1ff" stroke-width="3" stroke-linecap="round"><path d="M24 52l-3 6M34 52l-3 6M44 52l-3 6"/></g>';
  var BOLT = '<path d="M34 46l-6 9h7l-4 8" fill="none" stroke="#ffd36b" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>';
  var FOG = '<g stroke="#aab4c4" stroke-width="3" stroke-linecap="round"><path d="M14 52h36M20 58h26"/></g>';
  function svg(inner) { return '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">' + inner + '</svg>'; }

  function weatherIcon(code, day) {
    if (code === 0) return svg(day ? SUN : MOON);
    if (code === 1 || code === 2) return svg((day ? SMALLSUN : '') + CLOUD);
    if (code === 3) return svg(CLOUD);
    if (code === 45 || code === 48) return svg(CLOUD + FOG);
    if (code >= 95) return svg(CLOUD + BOLT);
    if (code >= 51) return svg(CLOUD + RAIN);
    return svg(CLOUD);
  }
  function weatherText(c) {
    var map = {
      0: 'Céu limpo', 1: 'Poucas nuvens', 2: 'Parcialmente nublado', 3: 'Nublado',
      45: 'Neblina', 48: 'Neblina', 51: 'Garoa fraca', 53: 'Garoa', 55: 'Garoa forte',
      56: 'Garoa gelada', 57: 'Garoa gelada', 61: 'Chuva fraca', 63: 'Chuva', 65: 'Chuva forte',
      66: 'Chuva gelada', 67: 'Chuva gelada', 71: 'Neve', 73: 'Neve', 75: 'Neve', 77: 'Neve',
      80: 'Pancadas de chuva', 81: 'Pancadas de chuva', 82: 'Temporal', 85: 'Neve', 86: 'Neve',
      95: 'Trovoadas', 96: 'Trovoadas com granizo', 99: 'Trovoadas com granizo'
    };
    return map[c] || '—';
  }

  var CUP_COLORS = { platinum: '#c9d6ee', gold: '#e3b54a', silver: '#aeb8c6', bronze: '#c98552' };
  function cup(kind) {
    var c = CUP_COLORS[kind];
    return '<span class="cup">' + svg(
      '<path d="M20 10h24v12a12 12 0 0 1-24 0z" fill="' + c + '"/>' +
      '<path d="M20 14h-7v4a8 8 0 0 0 8 8M44 14h7v4a8 8 0 0 1-8 8" fill="none" stroke="' + c + '" stroke-width="3"/>' +
      '<path d="M29 34h6v8h-6z" fill="' + c + '"/><path d="M22 46h20v6H22z" fill="' + c + '"/>'
    ) + '</span>';
  }

  /* ------------------------------------------------------------ clima */
  function loadWeather() {
    var url = 'https://api.open-meteo.com/v1/forecast?latitude=' + CFG.lat + '&longitude=' + CFG.lon +
      '&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,is_day,wind_speed_10m' +
      '&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max' +
      '&timezone=' + encodeURIComponent(CFG.tz) + '&forecast_days=4';
    fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        try { localStorage.setItem('weather', JSON.stringify({ at: Date.now(), data: j })); } catch (e) {}
        renderWeather(j);
      })
      .catch(function () {
        var cached = null;
        try { cached = JSON.parse(localStorage.getItem('weather') || 'null'); } catch (e) {}
        if (cached && Date.now() - cached.at < 6 * 3600 * 1000) renderWeather(cached.data);
        else if (PREVIEW) renderWeather(MOCK_WEATHER);
      });
  }

  function renderWeather(j) {
    var c = j.current, d = j.daily;
    $('weather').classList.remove('hidden');
    $('wIcon').innerHTML = weatherIcon(c.weather_code, c.is_day === 1);
    $('wTemp').textContent = Math.round(c.temperature_2m) + '°';
    $('wDesc').textContent = weatherText(c.weather_code);
    var meta = 'Máx ' + Math.round(d.temperature_2m_max[0]) + '°  ·  Mín ' + Math.round(d.temperature_2m_min[0]) + '°';
    var rain = d.precipitation_probability_max ? d.precipitation_probability_max[0] : null;
    if (rain !== null && rain !== undefined) meta += '  ·  Chuva ' + rain + '%';
    $('wMeta').textContent = meta;
    var html = '';
    for (var i = 1; i < Math.min(4, d.time.length); i++) {
      var dt = new Date(d.time[i] + 'T12:00:00-04:00');
      var name = fmtWeek.format(dt).replace('.', '');
      html += '<div class="fday"><span class="n">' + name + '</span><span class="i">' + weatherIcon(d.weather_code[i], true) +
        '</span><b>' + Math.round(d.temperature_2m_max[i]) + '°</b>' + Math.round(d.temperature_2m_min[i]) + '°</div>';
    }
    $('forecast').innerHTML = html;
    $('wPlace').textContent = CFG.city + ' · ' + CFG.uf;
  }

  /* ------------------------------------------------------------ PSN */
  var psn = null, psnRaw = '';
  function pollPsn() {
    var raw;
    try { raw = native ? native.psn() : JSON.stringify(MOCK_PSN); } catch (e) { return; }
    if (raw === psnRaw) return;
    psnRaw = raw;
    try { psn = JSON.parse(raw); } catch (e) { return; }
    renderPsn(false);
  }

  function fmtDur(sec) {
    sec = Math.max(0, Math.floor(sec));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
    if (h >= 10) return h + ' h';
    if (h > 0) return h + 'h ' + (m < 10 ? '0' : '') + m + 'min';
    return m + ' min';
  }
  function ago(iso) {
    if (!iso) return '';
    var t = Date.parse(iso);
    if (isNaN(t)) return '';
    var s = (Date.now() - t) / 1000;
    if (s < 90) return 'agora há pouco';
    if (s < 3600) return 'há ' + Math.round(s / 60) + ' min';
    if (s < 86400) return 'há ' + Math.round(s / 3600) + ' h';
    var d = Math.round(s / 86400);
    return d === 1 ? 'ontem' : 'há ' + d + ' dias';
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }
  function counts(earned, defined, cls) {
    if (!earned) return '';
    var order = ['platinum', 'gold', 'silver', 'bronze'], html = '';
    for (var i = 0; i < order.length; i++) {
      var k = order[i];
      if (defined && !defined[k]) continue;
      html += '<span class="cnt">' + cup(k) + '<b>' + (earned[k] || 0) + '</b>' +
        (defined ? '<small>/' + defined[k] + '</small>' : '') + '</span>';
    }
    return html;
  }

  var lastCover = '';
  function renderPsn(timeOnly) {
    if (!psn) return;
    var empty = $('cardEmpty'), gameBox = $('cardGame'), card = $('card');

    if (!psn.configured) {
      empty.innerHTML = '<h2>Conecte sua conta PSN</h2>No PC, rode <code>set-segredo.ps1</code> e cole o seu código NPSSO. ' +
        'Ele fica guardado só nesta TV, cifrado.';
      empty.classList.remove('hidden'); gameBox.classList.add('hidden');
      $('profile').classList.add('hidden');
      setAmbient('');
      return;
    }

    // Perfil e troféus totais
    if (psn.user && psn.user.onlineId) {
      $('profile').classList.remove('hidden');
      $('onlineId').textContent = psn.user.onlineId;
      if (psn.user.avatar && $('avatar').getAttribute('src') !== psn.user.avatar) $('avatar').src = psn.user.avatar;
      var lvl = psn.trophies ? 'Nível ' + psn.trophies.level : '';
      if (psn.error === 'auth') lvl = 'PSN desconectada — renove o NPSSO';
      else if (psn.error === 'net') lvl += (lvl ? '  ·  ' : '') + 'sem conexão com a PSN';
      $('level').textContent = lvl;
      $('trophyTotals').innerHTML = psn.trophies ? counts(psn.trophies.earned, null) : '';
    }

    var g = psn.game;
    if (!g) {
      empty.innerHTML = psn.loading ? '<h2>Conectando à PSN…</h2>' :
        '<h2>' + (psn.status === 'online' ? 'Online' : 'Offline') + '</h2>Nenhum jogo recente para mostrar.';
      empty.classList.remove('hidden'); gameBox.classList.add('hidden');
      setAmbient('');
      return;
    }
    empty.classList.add('hidden'); gameBox.classList.remove('hidden');

    var st = psn.status, dot = $('statusDot');
    dot.className = 'dot ' + (st === 'playing' ? 'playing' : st === 'online' ? 'online' : '');
    var plat = psn.platform || g.platform || '';
    var label;
    if (st === 'playing') label = 'Jogando agora' + (plat ? '  ·  ' + plat : '');
    else if (st === 'online') label = 'Online' + (plat ? '  ·  ' + plat : '') + '  ·  último jogo';
    else label = 'Offline' + (psn.lastOnline ? '  ·  visto ' + ago(psn.lastOnline) : '');
    $('statusText').textContent = label;
    card.className = 'card' + (st === 'playing' ? '' : ' offline');

    if (!timeOnly) {
      $('gameName').textContent = g.name || '';
      if (g.cover && g.cover !== lastCover) {
        lastCover = g.cover;
        $('cover').src = g.cover;
      }
    }
    setAmbient(st === 'playing' ? g.cover : '');

    // Sessão
    var sess = $('vSession');
    if (st === 'playing' && g.sessionStart) {
      sess.textContent = (g.sessionApprox ? '≥ ' : '') + fmtDur((Date.now() - g.sessionStart) / 1000);
      $('statSession').querySelector('.k').textContent = 'Sessão';
    } else {
      $('statSession').querySelector('.k').textContent = 'Jogado';
      sess.textContent = g.lastPlayed ? ago(g.lastPlayed) : '—';
    }
    $('vTotal').textContent = g.totalSeconds ? fmtDur(g.totalSeconds) : '—';

    var gt = g.trophies;
    if (gt && gt.defined) {
      $('gameTrophies').classList.remove('hidden');
      $('gtPct').textContent = (gt.progress || 0) + '%';
      $('gtBar').style.width = (gt.progress || 0) + '%';
      $('gtCounts').innerHTML = counts(gt.earned, gt.defined);
    } else {
      $('gameTrophies').classList.add('hidden');
    }
  }

  var ambientUrl = null;
  function setAmbient(url) {
    if (url === ambientUrl) return;
    ambientUrl = url;
    var a = $('ambient');
    if (url) { a.style.backgroundImage = 'url("' + url + '")'; a.className = 'on'; }
    else a.className = '';
  }

  /* ------------------------------------------------------------ uso de IA */
  var aiRaw = '';
  var fmtReset = new Intl.DateTimeFormat('pt-BR', { timeZone: CFG.tz, weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
  function resetText(iso) {
    if (!iso) return '';
    var t = Date.parse(iso);
    if (isNaN(t)) return '';
    var s = (t - Date.now()) / 1000;
    if (s <= 0) return 'reiniciando';
    if (s < 3600) return 'reinicia em ' + Math.ceil(s / 60) + ' min';
    if (s < 18 * 3600) return 'reinicia às ' + fmtClock.format(new Date(t));
    return 'reinicia ' + fmtReset.format(new Date(t)).replace('.', '').replace(',', ' ·');
  }
  function provHtml(name, sub, p) {
    var body;
    if (!p || !p.configured) return '';
    if (p.limits && p.limits.length) {
      body = '';
      for (var i = 0; i < p.limits.length && i < 4; i++) {
        var l = p.limits[i], pct = Math.round(l.pct || 0);
        var cls = pct >= 95 ? 'full' : pct >= 80 ? 'warn' : '';
        var right = l.total ? (l.remaining + '/' + l.total + ' restam') : resetText(l.resetsAt);
        body += '<div class="lim"><div class="lh"><span>' + esc(l.label) + '</span><b>' + pct + '%</b></div>' +
          '<div class="mini"><i class="' + cls + '" style="width:' + pct + '%"></i></div>' +
          '<div class="rs">' + esc(right || '') + '</div></div>';
      }
      if (p.error) body += '<div class="lim"><div class="rs">dados antigos · ' + esc(p.error) + '</div></div>';
    } else {
      body = '<div class="msg">' + (p.error ? 'Indisponível — ' + esc(p.error) : 'Carregando…') + '</div>';
    }
    return '<div class="prov"><div class="pname">' + name + '<small>' + sub + '</small></div><div class="lims">' + body + '</div></div>';
  }
  function pollAi() {
    var raw;
    try { raw = native ? (native.ai ? native.ai() : '{}') : JSON.stringify(MOCK_AI); } catch (e) { return; }
    if (raw !== aiRaw) { aiRaw = raw; }
    var a;
    try { a = JSON.parse(aiRaw); } catch (e) { return; }
    var html = provHtml('Claude', 'plano', a.claude) + provHtml('Grok', 'plano', a.grok);
    var card = $('aiCard');
    if (html) { card.innerHTML = html; card.classList.remove('hidden'); document.body.classList.add('withAi'); }
    else { card.classList.add('hidden'); document.body.classList.remove('withAi'); }
  }

  /* ------------------------------------------------------------ faixa de apps */
  var GEAR = svg('<circle cx="32" cy="32" r="8" fill="none" stroke="#dfe6f2" stroke-width="3"/>' +
    '<path d="M32 10v6M32 48v6M10 32h6M48 32h6M16.5 16.5l4.2 4.2M43.3 43.3l4.2 4.2M16.5 47.5l4.2-4.2M43.3 20.7l4.2-4.2" stroke="#dfe6f2" stroke-width="3" stroke-linecap="round"/>');
  var HDMI = svg('<path d="M10 22h44v12l-6 8H16l-6-8z" fill="none" stroke="#dfe6f2" stroke-width="3" stroke-linejoin="round"/>' +
    '<path d="M20 30h24" stroke="#dfe6f2" stroke-width="3" stroke-linecap="round"/>');

  var tiles = [], focus = 0, dockOpen = false, idleTimer = null, appsRaw = '';

  function loadApps() {
    var raw;
    try { raw = native ? native.apps() : JSON.stringify(MOCK_APPS); } catch (e) { raw = '[]'; }
    if (raw === appsRaw) return;
    appsRaw = raw;
    try { tiles = JSON.parse(raw); } catch (e) { tiles = []; }
    var html = '';
    for (var i = 0; i < tiles.length; i++) {
      var t = tiles[i];
      if (t.kind === 'app' && t.banner) {
        html += '<div class="tile"><img class="banner" src="' + t.img + '" alt=""></div>';
      } else {
        var ic = t.img ? '<img src="' + t.img + '" alt="">' :
          t.kind === 'input' ? HDMI : t.kind === 'settings' ? GEAR : '<div class="letter">' + esc((t.label || '?').charAt(0)) + '</div>';
        html += '<div class="tile sys"><div class="ic">' + ic + '</div><div class="tl">' + esc(t.label) + '</div></div>';
      }
    }
    $('tiles').innerHTML = html;
    if (focus >= tiles.length) focus = 0;
    paintFocus();
  }
  window.lobbyAppsChanged = loadApps;

  function paintFocus() {
    var els = $('tiles').children;
    for (var i = 0; i < els.length; i++) els[i].className = els[i].className.replace(' focus', '') + (i === focus ? ' focus' : '');
    var t = tiles[focus];
    $('dockLabel').textContent = t ? t.label : '';
    // Rola a faixa para manter o foco visível
    var step = 318, visible = Math.floor((1920 - 240) / step);
    var first = Math.max(0, Math.min(focus - Math.floor(visible / 2), tiles.length - visible));
    var x = -Math.max(0, first) * step;
    $('tiles').style.webkitTransform = 'translateX(' + x + 'px)';
    $('tiles').style.transform = 'translateX(' + x + 'px)';
  }

  function openDock() {
    if (!tiles.length) loadApps();
    dockOpen = true;
    document.body.classList.add('dock');
    paintFocus();
    bumpIdle();
  }
  function closeDock() {
    dockOpen = false;
    document.body.classList.remove('dock');
    clearTimeout(idleTimer);
  }
  function bumpIdle() {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(closeDock, CFG.dockIdleMs);
  }
  function launch() {
    var t = tiles[focus];
    if (!t) return;
    if (native) native.launch(t.id);
    else note('prévia: abriria ' + t.label);
    setTimeout(closeDock, 400);
  }

  document.addEventListener('keydown', function (e) {
    var k = e.key, c = e.keyCode;
    var left = k === 'ArrowLeft' || c === 37, right = k === 'ArrowRight' || c === 39;
    var up = k === 'ArrowUp' || c === 38, down = k === 'ArrowDown' || c === 40;
    var ok = k === 'Enter' || c === 13 || c === 23;
    var back = k === 'Escape' || k === 'GoBack' || k === 'BrowserBack' || c === 27 || c === 8;
    e.preventDefault();

    if (!dockOpen) {
      if (!back) openDock();
      return;
    }
    bumpIdle();
    if (left && focus > 0) { focus--; paintFocus(); }
    else if (right && focus < tiles.length - 1) { focus++; paintFocus(); }
    else if (ok) launch();
    else if (up || back) closeDock();
  });

  window.lobbyBack = function () { if (dockOpen) closeDock(); };
  window.lobbyHome = function () { closeDock(); };
  window.lobbyResume = function () {
    closeDock();
    if (native) native.refreshPsn();
    loadWeatherIfStale();
  };

  var weatherAt = 0;
  function loadWeatherIfStale() {
    if (Date.now() - weatherAt > CFG.weatherEveryMs) { weatherAt = Date.now(); loadWeather(); }
  }

  var noteTimer;
  function note(text) {
    var n = $('note');
    n.textContent = text; n.classList.remove('hidden');
    clearTimeout(noteTimer);
    noteTimer = setTimeout(function () { n.classList.add('hidden'); }, 3000);
  }

  /* ------------------------------------------------------------ prévia (navegador) */
  var MOCK_COVER = 'data:image/svg+xml;utf8,' + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">' +
    '<stop offset="0" stop-color="#ff7a45"/><stop offset=".5" stop-color="#7b2ff7"/><stop offset="1" stop-color="#0a2a6b"/></linearGradient></defs>' +
    '<rect width="400" height="400" fill="url(#g)"/><circle cx="270" cy="140" r="70" fill="#ffd36b" opacity=".85"/>' +
    '<path d="M0 300 L120 190 L210 270 L300 180 L400 280 V400 H0Z" fill="#0b1020" opacity=".85"/></svg>');
  var MOCK_PSN = {
    configured: true, status: 'playing', platform: 'PS5',
    user: { onlineId: 'jogador_ms', avatar: '' },
    trophies: { level: 312, earned: { platinum: 14, gold: 163, silver: 452, bronze: 1789 } },
    game: {
      current: true, name: 'Aventura de Exemplo', cover: MOCK_COVER, titleId: 'PPSA00000_00',
      sessionStart: Date.now() - 72 * 60 * 1000, totalSeconds: 148 * 3600 + 20 * 60,
      trophies: { progress: 62, earned: { platinum: 0, gold: 3, silver: 11, bronze: 29 }, defined: { platinum: 1, gold: 5, silver: 17, bronze: 33 } }
    }
  };
  var MOCK_WEATHER = {
    current: { temperature_2m: 31.4, weather_code: 2, is_day: 1 },
    daily: {
      time: ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10'],
      weather_code: [2, 80, 3, 0], temperature_2m_max: [33, 30, 29, 34], temperature_2m_min: [21, 22, 21, 20],
      precipitation_probability_max: [20, 70, 40, 5]
    }
  };
  var MOCK_AI = {
    claude: { configured: true, limits: [
      { label: 'Sessão · 5 h', pct: 42, resetsAt: new Date(Date.now() + 2.3 * 3600e3).toISOString() },
      { label: 'Semana', pct: 83, resetsAt: new Date(Date.now() + 3.2 * 86400e3).toISOString() } ] },
    grok: { configured: true, limits: [ { label: 'Janela · 2 h', pct: 30, remaining: 21, total: 30 } ] }
  };
  var MOCK_APPS = [
    { id: 'a1', label: 'Netflix', kind: 'app' }, { id: 'a2', label: 'YouTube', kind: 'app' },
    { id: 'a3', label: 'Prime Video', kind: 'app' }, { id: 'a4', label: 'Disney+', kind: 'app' },
    { id: 'a5', label: 'Globoplay', kind: 'app' }, { id: 'a6', label: 'Spotify', kind: 'app' },
    { id: 'i1', label: 'HDMI 1 · PS5', kind: 'input' }, { id: 's', label: 'Configurações', kind: 'settings' }
  ];
  if (PREVIEW) {
    note('prévia com dados de exemplo');
    if (/[?&]state=empty/.test(location.search)) MOCK_PSN = { configured: false };
    if (/[?&]ai=0/.test(location.search)) MOCK_AI = {};
    if (/[?&]state=offline/.test(location.search)) { MOCK_PSN.status = 'offline'; MOCK_PSN.lastOnline = new Date(Date.now() - 3 * 3600e3).toISOString(); MOCK_PSN.game.current = false; MOCK_PSN.game.lastPlayed = MOCK_PSN.lastOnline; }
    if (/[?&]dock=1/.test(location.search)) setTimeout(openDock, 50);
  }

  /* ------------------------------------------------------------ início */
  tickClock();
  setInterval(tickClock, 1000);
  pollPsn();
  setInterval(pollPsn, CFG.psnEveryMs);
  pollAi();
  setInterval(pollAi, 30 * 1000);
  loadApps();
  loadWeatherIfStale();
  setInterval(loadWeatherIfStale, 60 * 1000);
})();
