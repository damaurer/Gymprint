/* Gymprint Klickdummy: Leiste, Skalierung und Klickpfade für die statischen Screens.
   Die Screens stammen unverändert aus dem Design-Canvas „Neon Flow“. Dieses Skript
   legt nur eine Ebene darüber: Es verbindet Schaltflächen mit dem passenden nächsten
   Screen, hält Format und Thema beim Weiterklicken bei und skaliert die Artboards. */
(function () {
  'use strict';
  var M = window.GP_SCREENS;
  if (!M) return;

  var file = document.body.getAttribute('data-kd-file');
  var cur = M.files[file] || [null, 'pd'];
  var curId = cur[0];
  var curKey = cur[1];
  var order = [];
  M.groups.forEach(function (g) { g.ids.forEach(function (id) { order.push(id); }); });

  /* ---------- Einstellungen merken (nur Komfort, darf fehlen) ---------- */
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* ohne Speicher */ } }
  store('gp-kd-format', curKey[0]);
  store('gp-kd-theme', curKey[1]);

  /* ---------- Fassung auflösen ---------- */
  function resolve(id, key) {
    var s = M.screens[id];
    if (!s) return null;
    var v = s.v;
    var other = key[1] === 'd' ? 'l' : 'd';
    var tries = [key, key[0] + other, 'p' + key[1], 't' + key[1], 'd' + key[1], 'pd', 'dd'];
    for (var i = 0; i < tries.length; i++) if (v[tries[i]]) return v[tries[i]];
    var any = Object.keys(v);
    return any.length ? v[any[0]] : null;
  }
  function hrefFor(id, key) {
    var f = resolve(id, key || curKey);
    return f ? f + '.html' : null;
  }
  function go(id) {
    if (id === 'back') {
      if (history.length > 1 && document.referrer) history.back();
      else location.href = hrefFor('Main');
      return;
    }
    var h = hrefFor(id);
    if (h) location.href = h;
  }

  /* ---------- Klickpfade ----------
     [Screen-Muster, Text-Muster, Ziel]. Der Text ist Inhalt plus aria-label.
     Screen-spezifische Regeln stehen vor den allgemeinen. */
  var TRAIN = /^(Training(?!Beenden$)|Pause$)/;
  var RULES = [
    // Einstieg
    [/^Willkommen$/, /^ANMELDEN$/, 'Keycloak'],
    [/^Keycloak$/, /^ANMELDEN$/, 'Datenschutz'],
    [/^Datenschutz$/, /Bestätigen/, 'Erstgespraech'],
    [/^Datenschutz$/, /^Ablehnen$/, 'Willkommen'],
    [/^Erstgespraech$/, /^Formular$/, 'ErstgespraechFormular'],
    [/^Erstgespraech$/, /^Verstanden:|Senden/, 'ErstgespraechZusammenfassung'],
    [/^ErstgespraechZusammenfassung$/, /Plan erstellen/, 'Planvorschlag'],
    [/^ErstgespraechZusammenfassung$/, /^Ändern$/, 'ErstgespraechFormular'],
    [/^ErstgespraechFormular$/, /^(Weiter|Überspringen)$/, 'ErstgespraechZusammenfassung'],
    // Dashboard
    [/^(Main|GymAuswahl)$/, /^Ansehen$/, 'Planvorschlag'],
    [/^GymAuswahl$/, /Ohne Gym trainieren/, 'Main'],
    [/^GymAuswahl$/, /Gym anlegen/, 'GymNameOrt'],
    [/^Historie$/, /Ganze Einheit ansehen|^\d+\s*(Mo|Di|Mi|Do|Fr|Sa|So)\s*(Tag|Ganz)/, 'HistorieDetail'],
    // Training
    [/^TrainingHinweis$/, /ERSTEN SATZ STARTEN|^Verstanden$/, 'Training'],
    [/^TrainingHinweis$/, /Ersatz ansehen/, 'TrainingUeberspringen'],
    [/^TrainingRueckfrage$/, /^(Ja|Nein)$/, 'Training'],
    [/^TrainingUeberspringen$/, /Gerät belegt|Gerät defekt|Nicht vorhanden|Einfach überspringen/, 'Training'],
    [/^TrainingBeenden$/, /Training speichern/, 'Ergebnis'],
    [/^TrainingBeenden$/, /Weitertrainieren/, 'Training'],
    [/^TrainingBeenden$/, /Training abbrechen/, 'Main'],
    [/^TrainingEinseitig$/, /SEITE ABSCHLIESSEN/, 'Pause'],
    [/^TrainingHalten$/, /^STOPP$/, 'Pause'],
    [/^TrainingIntervall$/, /^Pause$/, 'Pause'],
    [/^TrainingAusdauer$/, /^BEENDEN$/, 'Ergebnis'],
    [/^Pause$/, /^(Überspringen|Satz abschließen)$/, 'Training'],
    [TRAIN, /^Beenden$/, 'TrainingBeenden'],
    [TRAIN, /Satz abschließen/, 'Pause'],
    [TRAIN, /Rudern am Kabel 0 von 3/, 'TrainingUeberspringen'],
    [TRAIN, /Mikrofon|Spracheingabe|Sprachbefehle/, 'TrainingRueckfrage'],
    [/^Ergebnis$/, /^(Überspringen|Ja|Läuft wieder|Nicht mehr da)$/, 'Main'],
    // Pläne und Übungen
    [/^Programm$/, /Jetzt aktualisieren|Mehr lesen/, 'Planvorschlag'],
    [/^Planvorschlag$/, /Änderungen annehmen/, 'Programm'],
    [/^Planvorschlag$/, /Weitere Optionen/, 'PlanAblehnen'],
    [/^PlanAblehnen$/, /^Ablehnen$/, 'Main'],
    [/^PlanAblehnen$/, /^Abbrechen$/, 'Planvorschlag'],
    [/^PlanBearbeiten$/, /Übung hinzufügen/, 'UebungAuswahl'],
    [/^PlanBearbeiten$/, /PLAN SPEICHERN/, 'Plaene'],
    [/^UebungAuswahl$/, /^Fertig$/, 'PlanBearbeiten'],
    [/^Konfigurator$/, /^Erfassungsart:/, 'Erfassungsart'],
    [/^Erfassungsart$/, /^Erfassungsart:/, 'Konfigurator'],
    [/^(Konfigurator|Erfassungsart)$/, /KONFIGURATION SPEICHERN/, 'PlanBearbeiten'],
    [/^(Bibliothek|UebungDetail)$/, /^(Rudern am Kabel|T-Bar-Rudern|Einarmiges Rudern|Rudern an der Multipresse)/, 'UebungDetail'],
    [/^(Bibliothek|UebungDetail)$/, /^Neue Übung$/, 'UebungNeu'],
    [/^BibliothekLeer$/, /Trainer fragen/, 'KiTrainer'],
    [/^UebungDetail$/, /Zu einem Plan hinzufügen/, 'PlanBearbeiten'],
    [/^UebungNeu$/, /ÜBUNG SPEICHERN/, 'UebungDetail'],
    [/^GeteilterPlan$/, /PLAN ÜBERNEHMEN/, 'Plaene'],
    [/.*/, /(Tag [ABC]|Ganzkörper kurz).*starten/, 'TrainingHinweis'],
    [/.*/, /^Aktionen für/, 'PlanMenue'],
    [/.*/, /^Neuer Plan$/, 'PlanBearbeiten'],
    [/.*/, /Anderen Plan starten/, 'Plaene'],
    // KI-Trainer
    [/^KiTrainerLeer$/, /^Plan überprüfen/, 'Planvorschlag'],
    [/^KiTrainerLeer$/, /^(Training für heute|Übung ersetzen|Frage stellen)/, 'KiTrainer'],
    [/^KiTrainer$/, /Kurzes Training/, 'Plaene'],
    // Ernährung
    [/^Ernaehrung$/, /Eintrag hinzufügen/, 'ErnaehrungEintrag'],
    [/^ErnaehrungEintrag$/, /^Hinzufügen$/, 'Ernaehrung'],
    // Einstellungen und Profil
    [/^EinwilligungWiderrufen$/, /Widerrufen und löschen/, 'KontrahentenLeer'],
    [/^EinwilligungWiderrufen$/, /Nur pausieren/, 'KontrahentenPausiert'],
    [/^Profil$/, /^(ZIEL|ERFAHRUNG|VERFÜGBARKEIT|KÖRPERDATEN|VORLIEBEN|NOTIZEN)/, 'ProfilBearbeiten'],
    [/^ProfilBearbeiten$/, /^Speichern$/, 'Profil'],
    // Gyms
    [/^(Gym|HomegymTeilen)$/, /Menü: Verlauf/, 'GymVerlauf'],
    [/^(Gym|HomegymTeilen)$/, /Gerät hinzufügen/, 'GymEinrichten'],
    [/^GymNameOrt$/, /^(Das ist es|Weiter)$/, 'GymHersteller'],
    [/^GymHersteller$/, /^(Weiter|Hersteller unbekannt)$/, 'GymAbhakliste'],
    [/^GymAbhakliste$/, /Anderes Gerät hinzufügen/, 'GeraetNeu'],
    [/^GymAbhakliste$/, /^Fertig$/, 'Gym'],
    [/^GymEinrichten$/, /^(Kabelzug|Latzugmaschine)/, 'GeraetBearbeiten'],
    [/^(GeraetNeu|GeraetBearbeiten)$/, /^SPEICHERN$/, 'Gym'],
    // Kontrahenten
    [/^KontrahentenPausiert$/, /^Einschalten$/, 'Kontrahenten'],
    [/^KontrahentBeenden$/, /Verbindung beenden/, 'Kontrahenten'],
    [/^KontrahentBlockieren$/, /^Blockieren$/, 'Kontrahenten'],
    [/^KontrahentMelden$/, /Meldung senden/, 'Kontrahenten'],
    [/^Reaktion$/, /Viel Erfolg|Ich komme auch|Heute gewinnst du/, 'Kontrahenten'],
    [/^KontrahentenEinwilligung$/, /^Weiter$/, 'KontrahentenEinwilligung2'],
    [/^KontrahentenEinwilligung2$/, /^Weiter$/, 'KontrahentenEinwilligung3'],
    [/^KontrahentenEinwilligung3$/, /Zustimmen und einschalten/, 'Kontrahenten'],
    [/^VerbindenBestaetigen$/, /^Verbinden$/, 'VerbindenWarten'],
    [/.*/, /^[A-Z]\s*(Sam|Noah|Mia|Jonas|Lea|Ben)\b/, 'KontrahentDetail'],
    [/.*/, /Meinen Code zeigen/, 'Verbinden'],
    [/.*/, /^Code scannen$/, 'ScannenStart'],
    [/.*/, /^Reagieren$/, 'Reaktion'],
    // Administration
    [/^Admin/, /^Prüfliste/, 'Admin'],
    [/^Admin/, /^Moderation ·|^Kontrahenten-Meldungen/, 'AdminModeration'],
    [/^Admin/, /^Herstellerquellen$/, 'AdminHerstellerquellen'],
    [/^Admin/, /^KI-Konfiguration$/, 'AdminKi'],
    [/^Admin/, /^Reaktionsvorlagen$/, 'AdminReaktionen'],
    // Allgemein
    [/^(?!Erstgespraech)/, /^KI-Trainer$/, 'KiTrainer'],
    [/.*/, /Benachrichtigungen/, 'Benachrichtigung'],
    [/.*/, /^Studio Mitte$/, 'GymAuswahl'],
    [/.*/, /Datenschutzhinweise/, 'Datenschutz'],
    [/.*/, /^Home$/, 'Main'],
    [/.*/, /^Pläne$/, 'Plaene'],
    [/.*/, /^Ernährung$/, 'Ernaehrung'],
    [/.*/, /^Einstellungen$/, 'Einstellungen'],
    [/.*/, /^Kontrahenten$/, 'Kontrahenten'],
    [/.*/, /^Statistik$/, 'Statistik'],
    [/.*/, /^(Abbrechen|Zurück)$/, 'back']
  ];
  // Listeneinträge ohne eigene Schaltfläche (Zeile wird klickbar)
  var ROWS = [
    [/^GymSuche$/, /^(Studio Mitte|FitBox Nord|Kraftraum Nord|FitKette Ost)$/, 'Gym'],
    [/^KontrahentDetail$/, /^Melden$/, 'KontrahentMelden'],
    [/^KontrahentDetail$/, /^Verbindung beenden$/, 'KontrahentBeenden'],
    [/^KontrahentDetail$/, /^Blockieren$/, 'KontrahentBlockieren']
  ];

  function label(el) {
    var t = (el.textContent || '').replace(/\s+/g, ' ').trim();
    var a = el.getAttribute('aria-label');
    if (!t && a) return a;
    if (a && t.length < 3) return a;
    return t;
  }
  function ruleFor(text, specificOnly) {
    for (var i = 0; i < RULES.length; i++) {
      var r = RULES[i];
      if (specificOnly && r[0].source === '.*') continue;
      if (r[0].test(curId) && r[1].test(text) && r[2] !== curId && r[2] !== 'back') return r[2];
      if (!specificOnly && r[2] === 'back' && r[0].test(curId) && r[1].test(text)) return 'back';
    }
    return null;
  }

  var screen = document.querySelector('.kd-screen');
  var root = screen && screen.firstElementChild;
  if (!root) return;

  // 1. Vorhandene Links auf die aktuelle Fassung umstellen
  Array.prototype.forEach.call(screen.querySelectorAll('a[href]'), function (a) {
    var h = a.getAttribute('href');
    var m = /^([A-Za-z0-9]+)\.html$/.exec(h);
    if (m && M.files[m[1]]) {
      var id = M.files[m[1]][0];
      var target = ruleFor(label(a), true) || id;
      a.setAttribute('href', hrefFor(target));
      a.setAttribute('data-kd-go', target);
    }
  });

  // 2. Schaltflächen ohne Ziel verbinden
  var controls = screen.querySelectorAll('a[href="#"], a:not([href]), button, [role="button"], [role="tab"], [role="switch"], [role="option"]');
  Array.prototype.forEach.call(controls, function (el) {
    if (el.hasAttribute('data-kd-go')) return;
    var t = label(el);
    var target = ruleFor(t);
    if (target) {
      el.setAttribute('data-kd-go', target);
      el.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); go(target); });
    } else if (/^(An|Aus)$/.test((el.textContent || '').trim())) {
      el.setAttribute('data-kd-toggle', '');
      el.addEventListener('click', function (e) {
        e.preventDefault();
        var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        var n;
        while ((n = walker.nextNode())) {
          if (n.nodeValue.trim() === 'An') n.nodeValue = n.nodeValue.replace('An', 'Aus');
          else if (n.nodeValue.trim() === 'Aus') n.nodeValue = n.nodeValue.replace('Aus', 'An');
        }
      });
    } else if (el.getAttribute('role') === 'switch') {
      el.setAttribute('data-kd-toggle', '');
    } else {
      el.setAttribute('data-kd-dead', '');
      el.addEventListener('click', function (e) { e.preventDefault(); toast('Im Klickdummy ohne Funktion'); });
    }
  });
  ROWS.forEach(function (r) {
    if (!r[0].test(curId)) return;
    Array.prototype.forEach.call(screen.querySelectorAll('span, div'), function (el) {
      if (el.children.length || !r[1].test(el.textContent.trim())) return;
      var row = el;
      while (row.parentElement && row.parentElement !== root && row.parentElement.children.length < 3) row = row.parentElement;
      row.setAttribute('data-kd-go', r[2]);
      row.style.cursor = 'pointer';
      row.addEventListener('click', function () { go(r[2]); });
    });
  });
  // Abläufe, die im echten Produkt von selbst weitergehen (Scannen, Warten auf Bestätigung)
  var AUTO = { Scannen: ['VerbindenBestaetigen', 'Code erkannt'], Zahlencode: ['VerbindenBestaetigen', 'Beispiel: Code vollständig eingegeben'], VerbindenWarten: ['VerbindenErfolg', 'Sam hat bestätigt'] };
  if (AUTO[curId]) {
    setTimeout(function () { toast(AUTO[curId][1]); }, 2600);
    setTimeout(function () { go(AUTO[curId][0]); }, 3600);
  }
  Array.prototype.forEach.call(screen.querySelectorAll('[role="switch"]'), function (el) {
    el.addEventListener('click', function () { el.setAttribute('aria-checked', String(el.getAttribute('aria-checked') !== 'true')); });
  });
  Array.prototype.forEach.call(screen.querySelectorAll('form'), function (f) {
    f.addEventListener('submit', function (e) { e.preventDefault(); });
  });
  // Klick ins Leere zeigt kurz, wo es weitergeht
  screen.addEventListener('click', function (e) {
    if (e.target.closest('[data-kd-go],[data-kd-toggle],[data-kd-dead],input,textarea,select,label')) return;
    document.body.classList.add('kd-flash');
    clearTimeout(window.__kdFlash);
    window.__kdFlash = setTimeout(function () { document.body.classList.remove('kd-flash'); }, 900);
  });

  /* ---------- Skalierung ---------- */
  var w = parseInt(document.body.getAttribute('data-kd-w'), 10) || 390;
  var h = parseInt(document.body.getAttribute('data-kd-h'), 10) || 844;
  var fixed = /px$/.test(root.style.width || '');
  if (!fixed) document.body.classList.add('kd-fluid');
  if (curKey[0] === 'p' && fixed) document.body.classList.add('kd-phone');
  var BAR = 56;
  function fit() {
    if (!fixed) return;
    var vw = document.documentElement.clientWidth;
    var vh = window.innerHeight;
    var narrow = vw < 620;
    var availW = narrow ? vw : vw - 48;
    var availH = vh - BAR - 32;
    var s = Math.min(1, availW / w);
    if (!narrow) s = Math.min(s, Math.max(0.45, availH / h));
    root.style.transformOrigin = '0 0';
    root.style.transform = s < 1 ? 'scale(' + s + ')' : '';
    screen.style.width = Math.round(w * s) + 'px';
    screen.style.height = Math.round(h * s) + 'px';
    document.body.classList.toggle('kd-narrow', narrow);
  }
  fit();
  window.addEventListener('resize', fit);

  /* ---------- Hinweis-Toast ---------- */
  var toastEl;
  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement('div');
      toastEl.className = 'kd-toast';
      toastEl.setAttribute('role', 'status');
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.classList.add('kd-show');
    clearTimeout(toastEl._t);
    toastEl._t = setTimeout(function () { toastEl.classList.remove('kd-show'); }, 1600);
  }

  /* ---------- Leiste (Shadow DOM, damit Screen-Stile sie nicht treffen) ---------- */
  var idx = order.indexOf(curId);
  var prevId = order[(idx - 1 + order.length) % order.length];
  var nextId = order[(idx + 1) % order.length];
  var formats = [['p', 'Smartphone'], ['t', 'Tablet'], ['d', 'Desktop']];
  var themes = [['d', 'Dunkel'], ['l', 'Hell']];
  var v = M.screens[curId].v;

  var host = document.createElement('div');
  host.className = 'kd-bar-host';
  document.body.insertBefore(host, document.body.firstChild);
  var sh = host.attachShadow({ mode: 'open' });

  var opts = M.groups.map(function (g) {
    return '<optgroup label="' + g.name + '">' + g.ids.map(function (id) {
      return '<option value="' + id + '"' + (id === curId ? ' selected' : '') + '>' + M.screens[id].title + '</option>';
    }).join('') + '</optgroup>';
  }).join('');
  function seg(list, pos, name) {
    return list.map(function (f) {
      var key = pos === 0 ? f[0] + curKey[1] : curKey[0] + f[0];
      var has = !!v[key];
      var active = curKey[pos] === f[0];
      return '<button type="button" data-' + name + '="' + f[0] + '" aria-pressed="' + active + '"' + (has ? '' : ' disabled title="Für diesen Screen nicht entworfen"') + '>' + f[1] + '</button>';
    }).join('');
  }
  sh.innerHTML =
    '<style>' +
    ':host{all:initial}' +
    '.bar{position:fixed;inset:0 0 auto 0;z-index:2147483000;height:' + BAR + 'px;box-sizing:border-box;display:flex;align-items:center;gap:10px;padding:0 12px;background:rgba(6,7,12,.92);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border-bottom:1px solid rgba(255,255,255,.08);font:500 13px/1.2 Inter,system-ui,sans-serif;color:#EEF4FF}' +
    'a.home{display:flex;align-items:center;gap:8px;color:#EEF4FF;text-decoration:none;font:700 13px/1 "Space Grotesk",Inter,sans-serif;letter-spacing:.14em;white-space:nowrap}' +
    '.badge{font:700 10px/1 Inter,sans-serif;letter-spacing:.12em;color:#FFC24D;border:1px solid rgba(255,194,77,.5);border-radius:999px;padding:4px 7px;white-space:nowrap}' +
    '.nav{display:flex;align-items:center;gap:4px;flex:1;min-width:0;justify-content:center}' +
    'select{min-width:0;max-width:280px;flex:1;height:36px;border-radius:10px;border:1px solid rgba(255,255,255,.14);background:#0E1119;color:#EEF4FF;font:inherit;padding:0 8px}' +
    'button{height:36px;min-width:36px;border-radius:10px;border:1px solid rgba(255,255,255,.14);background:transparent;color:#C9D1E2;font:inherit;padding:0 10px;cursor:pointer}' +
    'button:hover:not(:disabled){border-color:#22E6FF;color:#EEF4FF}' +
    'button[aria-pressed="true"]{background:rgba(34,230,255,.14);border-color:#22E6FF;color:#22E6FF;font-weight:700}' +
    'button:disabled{opacity:.35;cursor:not-allowed}' +
    'button:focus-visible,select:focus-visible,a:focus-visible{outline:2px solid #22E6FF;outline-offset:2px}' +
    '.seg{display:flex;gap:2px}.seg button{border-radius:0}.seg button:first-child{border-radius:10px 0 0 10px}.seg button:last-child{border-radius:0 10px 10px 0}' +
    '.right{display:flex;align-items:center;gap:8px}' +
    '.more{display:none}' +
    '@media (max-width:980px){.seg.fmt button{padding:0 8px}.lbl{display:none}}' +
    '@media (max-width:760px){.right .seg,.hint{display:none}.more{display:inline-block}.bar.open .right .seg,.bar.open .hint{display:flex}.bar.open{height:auto;flex-wrap:wrap;padding:10px 12px}.bar.open .right{width:100%;flex-wrap:wrap;justify-content:center}.word{display:none}}' +
    '</style>' +
    '<div class="bar" role="toolbar" aria-label="Klickdummy">' +
    '<a class="home" href="../index.html" title="Zur Übersicht aller Screens"><svg width="22" height="22" viewBox="0 0 28 28" fill="none" stroke="#22E6FF" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 12a12 12 0 0 1 22 0"/><path d="M6 17a8 8 0 0 1 16 0v2"/><path d="M10 20v-2a4 4 0 0 1 8 0v4"/><path d="M14 18v6"/></svg><span class="word">GYMPRINT</span></a>' +
    '<span class="badge" title="Konzept: statischer Prototyp ohne Backend">KONZEPT</span>' +
    '<div class="nav"><button type="button" data-step="prev" aria-label="Vorheriger Screen" title="Vorheriger Screen (←)">‹</button>' +
    '<select aria-label="Screen wählen">' + opts + '</select>' +
    '<button type="button" data-step="next" aria-label="Nächster Screen" title="Nächster Screen (→)">›</button></div>' +
    '<div class="right">' +
    '<div class="seg fmt" role="group" aria-label="Format">' + seg(formats, 0, 'fmt') + '</div>' +
    '<div class="seg thm" role="group" aria-label="Thema">' + seg(themes, 1, 'thm') + '</div>' +
    '<button type="button" class="hint" aria-pressed="false" title="Klickbare Stellen markieren">◎<span class="lbl"> Klickbereiche</span></button>' +
    '<button type="button" class="more" aria-expanded="false" aria-label="Darstellung">⋯</button>' +
    '</div></div>';

  var bar = sh.querySelector('.bar');
  sh.querySelector('select').addEventListener('change', function (e) { go(e.target.value); });
  sh.querySelector('[data-step="prev"]').addEventListener('click', function () { go(prevId); });
  sh.querySelector('[data-step="next"]').addEventListener('click', function () { go(nextId); });
  Array.prototype.forEach.call(sh.querySelectorAll('[data-fmt]'), function (b) {
    b.addEventListener('click', function () { var k = b.getAttribute('data-fmt') + curKey[1]; if (v[k]) location.href = v[k] + '.html'; });
  });
  Array.prototype.forEach.call(sh.querySelectorAll('[data-thm]'), function (b) {
    b.addEventListener('click', function () { var k = curKey[0] + b.getAttribute('data-thm'); if (v[k]) location.href = v[k] + '.html'; });
  });
  var hintBtn = sh.querySelector('.hint');
  hintBtn.addEventListener('click', function () {
    var on = document.body.classList.toggle('kd-hints');
    hintBtn.setAttribute('aria-pressed', String(on));
  });
  var more = sh.querySelector('.more');
  more.addEventListener('click', function () {
    var open = bar.classList.toggle('open');
    more.setAttribute('aria-expanded', String(open));
  });
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowLeft') go(prevId);
    else if (e.key === 'ArrowRight') go(nextId);
  });
})();
