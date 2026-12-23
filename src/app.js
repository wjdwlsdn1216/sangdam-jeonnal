// 화면에 알리는 것: 빈 결과는 filter()와 hint(), 늦은 자료(10초)와 실패(25초)는 loadJSON()과 say_(), 저장 막힘은 storeFailed()가 맡는다.
// 열 통: 모든 화면에서 함께 쓰는 동작. 저장은 이 기기의 localStorage에만 하고, 받아 오는 것은 같은 사이트의 파일뿐이다.
(function () {
  "use strict";
  var BASE = document.body.dataset.base || "", WEEK = document.body.dataset.week, PRE = "yeoltong:";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function norm(s) { return String(s).toLowerCase().replace(/[^가-힣a-z0-9]/g, ""); } // scripts/site_core.py의 norm과 같은 규칙

  // ── 저장
  var memory = {}, warned = false;
  function storeFailed() {
    if (warned) return;
    warned = true;
    var w = $("#store-warning");
    if (w) { w.hidden = false; w.textContent = w.dataset.fail; }
  }
  var store = {
    get: function (k, d) {
      if (k in memory) return memory[k];
      try { var v = localStorage.getItem(PRE + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; }
    },
    set: function (k, v) {
      try { localStorage.setItem(PRE + k, JSON.stringify(v)); delete memory[k]; } catch (e) { memory[k] = v; storeFailed(); }
    },
    keys: function () {
      var out = Object.keys(memory);
      try { for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (k.indexOf(PRE) === 0) out.push(k.slice(PRE.length)); } } catch (e) {}
      return out.filter(function (k, i) { return out.indexOf(k) === i; });
    },
    del: function (k) { delete memory[k]; try { localStorage.removeItem(PRE + k); } catch (e) {} },
    clear: function () { store.keys().forEach(store.del); }
  };
  try { localStorage.setItem(PRE + "test", "1"); localStorage.removeItem(PRE + "test"); } catch (e) { storeFailed(); }

  // 브랜드 하나의 기록: {slug, name, owners:[{name, phone, status, answers, memo}], docs:{info, list, contract, lawyer, clawyer}, week, at}
  // 연습은 다른 자리("try:")에 둔다. 실제 통화 기록과 섞이지 않고, 이어 하기와 목록에도 나오지 않는다.
  function keyOf(slug, practice) { return (practice ? "try:" : "case:") + slug; }
  function getCase(slug, name, practice) {
    var c = store.get(keyOf(slug, practice), null) || { slug: slug, name: name || slug, owners: [], docs: {}, week: WEEK, at: 0 };
    c.owners = c.owners || []; c.docs = c.docs || {};
    return c;
  }
  function saveCase(c, practice) { c.at = Date.now(); store.set(keyOf(c.slug, practice), c); }
  function allCases() {
    return store.keys().filter(function (k) { return k.indexOf("case:") === 0; }).map(function (k) { return getCase(k.slice(5)); })
      .filter(function (c) { return c.owners.length || c.asked || c.docs.info || c.docs.list || c.docs.contract; }).sort(function (a, b) { return b.at - a.at; });
  }
  function done(c) { return c.owners.filter(function (o) { return o.status === "done"; }).length; }
  var SLIPS = ["첫 통", "두 통", "세 통", "네 통", "다섯 통", "여섯 통", "일곱 통", "여덟 통", "아홉 통", "열 통"]; // scripts/site_core.py와 같은 글자
  function ownerName(o, i) { return o.name || "점주 " + (i + 1); }
  function to(o, i) { return ownerName(o, i) + (!o.name || /(점주\s*\d*|사장|님|씨)$/.test(o.name) ? "에게" : "에"); } // 가게에는 "에", 사람에게는 "에게"
  function nextIndex(c) { // 다음에 걸 점주: 아직 안 건 곳, 없으면 안 받은 곳
    var i = c.owners.findIndex(function (o) { return !o.status; });
    return i >= 0 ? i : c.owners.findIndex(function (o) { return o.status === "noanswer"; });
  }
  // 쪽지 열 장. owners를 주면(통화 화면만) 적은 가게의 쪽지에 상호가 적히고, 마친 가게의 쪽지가 뜯긴다. 없으면 앞에서부터 n장이 뜯긴다
  function tabs(n, just, owners) {
    var h = "";
    for (var i = 0; i < 10; i++) {
      var o = owners && owners[i], torn = owners ? o && o.status === "done" : i < n, name = o ? ownerName(o, i) : "";
      h += '<li class="' + (torn ? "torn" : "") + (just === i ? " tearing" : "") + '"' + (just === i ? ' data-name="' + esc(name) + '"' : "") + ">" + (o ? '<span class="shop">' + esc(name) + "</span>" : "<span>" + SLIPS[i] + "</span>") + "</li>";
    }
    return '<ol class="tabs" aria-hidden="true">' + h + "</ol>";
  }

  // ── 안내와 지우기
  try {
    if (sessionStorage.getItem(PRE + "wiped")) {
      sessionStorage.removeItem(PRE + "wiped");
      if ("scrollRestoration" in history) history.scrollRestoration = "manual"; // 새로 고친 뒤 안내가 보이는 맨 위에서 시작
      var sw = $("#store-warning"); sw.hidden = false; sw.textContent = "이 기기에 적은 것을 모두 지웠습니다."; sw.tabIndex = -1;
      window.scrollTo(0, 0); sw.focus({ preventScroll: true });
      window.addEventListener("load", function () { window.scrollTo(0, 0); setTimeout(function () { history.scrollRestoration = "auto"; }, 300); });
    }
  } catch (e) {}
  document.addEventListener("click", function (ev) {
    var t = ev.target, box = t.closest && t.closest(".wipe");
    if (!box) return;
    if (t.classList.contains("wipe-ask")) { $(".wipe-sure", box).hidden = false; t.hidden = true; $(".wipe-no", box).focus(); }
    if (t.classList.contains("wipe-no")) { $(".wipe-sure", box).hidden = true; $(".wipe-ask", box).hidden = false; $(".wipe-ask", box).focus(); }
    if (t.classList.contains("wipe-yes")) {
      store.clear();
      try { sessionStorage.setItem(PRE + "wiped", "1"); } catch (e) {}
      location.reload();
    }
  });

  // ── 복사·인쇄
  function copy(text, note, message) {
    var ok = function () { note.textContent = message || "복사했습니다. 문자나 메모장에 붙여 넣으세요."; };
    function old() {
      var ta = document.createElement("textarea"); ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0"; document.body.appendChild(ta); ta.select();
      var fine = false; try { fine = document.execCommand("copy"); } catch (e) {}
      ta.remove();
      if (fine) ok(); else note.textContent = "복사하지 못했습니다. 글을 길게 눌러 직접 복사해 주세요.";
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, old); else old();
  }
  function print(kind) { document.body.dataset.print = kind; window.print(); }
  window.addEventListener("afterprint", function () { delete document.body.dataset.print; });
  document.addEventListener("click", function (ev) {
    var t = ev.target;
    if (t.dataset && t.dataset.print && t.tagName === "BUTTON") print(t.dataset.print);
    if (t.classList && t.classList.contains("copy-request")) copy($("#request-text").value, $(".copied", t.parentNode));
    if (page && t.classList && (t.classList.contains("sms") || t.classList.contains("copy-request"))) markAsked(page.dataset.slug, page.dataset.name);
    if (t.classList && t.classList.contains("sms")) t.href = "sms:?&body=" + encodeURIComponent($("#request-text").value);
    if (t.classList && t.classList.contains("copy-sheet")) {
      var sec = t.closest("section"), ol = $(".qsheet", sec), on = $$("li", ol).filter(function (li) { return $("input", li).checked; });
      var note = $(".copied", sec);
      if (!on.length) { note.textContent = "표시한 질문이 없습니다. 하나 이상 표시해 주세요."; return; }
      copy("[" + ol.dataset.brand + "] 본사 상담 때 물을 말\n" + on.map(function (li, i) { return (i + 1) + ". " + $(".q-ask", li).textContent + "\n   (" + $(".q-why", li).textContent + ")"; }).join("\n") + "\n\n숫자 출처: 공정거래위원회 " + ol.dataset.basis + ", AI 답 출처: GenRank.com", note);
    }
  });

  function markAsked(slug, name) { var c = getCase(slug, name); if (!c.asked) { c.asked = iso(today()); c.name = name; saveCase(c); } } // 번호를 달라고 한 날. 다시 왔을 때 이어 보여 준다

  // ── 저장되는 질문 표시와 요청 문자
  $$(".qsheet").forEach(function (ol) {
    var key = "hq:" + ol.dataset.slug, off = store.get(key, []);
    $$("input", ol).forEach(function (c) { c.checked = off.indexOf(c.dataset.i) < 0; });
    ol.addEventListener("change", function () { store.set(key, $$("input", ol).filter(function (c) { return !c.checked; }).map(function (c) { return c.dataset.i; })); });
  });
  var page = $(".brandpage"), req = $("#request-text");
  if (req) {
    var rkey = "req:" + (page ? page.dataset.slug : "-");
    req.value = store.get(rkey, req.value);
    req.addEventListener("input", function () { store.set(rkey, req.value); });
  }

  // ── 14일 세기
  var DAY = "일월화수목금토";
  function toDate(s) { var p = s.split("-"); return new Date(+p[0], p[1] - 1, +p[2]); }
  function addDays(d, n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n); }
  function iso(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  function say(d) { return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일(" + DAY[d.getDay()] + ")"; }
  function today() { var n = new Date(); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); }
  var DOC = { info: "정보공개서", list: "가까운 가맹점 명단", contract: "가맹계약서" };
  // 문서마다 따로 센다. 정보공개서와 명단은 제7조(정보공개서 자문이면 7일), 가맹계약서는 제11조(계약서 자문이면 7일)
  function plan(docs) {
    var now = today(), low = iso(addDays(now, -550)), high = iso(addDays(now, 180)), odd = [], got = [];
    Object.keys(DOC).forEach(function (k) {
      if (!/^\d{4}-\d\d-\d\d$/.test(docs[k] || "")) return;
      if (docs[k] < low || docs[k] > high) { odd.push(k); return; }
      var last = toDate(docs[k]), wait = docs[k === "contract" ? "clawyer" : "lawyer"] ? 7 : 14;
      got.push({ key: k, last: last, wait: wait, end: addDays(last, wait), first: addDays(last, wait + 1) });
    });
    if (!got.length) return odd.length ? { odd: odd } : null;
    var top = got.reduce(function (a, b) { return b.first > a.first ? b : a; }), have = got.map(function (g) { return g.key; });
    return { odd: odd, last: top.last, lastKey: top.key, wait: top.wait, end: top.end, weekend: top.end.getDay() % 6 === 0, first: top.first, docs: got, missing: Object.keys(DOC).filter(function (k) { return have.indexOf(k) < 0; }), left: Math.round((top.first - now) / 864e5) };
  }
  function leftText(p) { return !p.first ? "받은 날을 다시 봐 주세요" : p.missing.length ? DOC[p.missing[0]] + "도 받아야 날짜가 정해집니다" : p.left > 0 ? "계약할 수 있는 날까지 " + p.left + "일" : "기다리는 기간이 지났습니다"; }
  function short(d) { return (d.getMonth() + 1) + "월 " + d.getDate() + "일(" + DAY[d.getDay()] + ")"; }
  function openText(p) { // "1월 7일(목)부터, 15일 남음". 받지 못한 문서가 있으면 무엇으로 센 날짜인지 앞에 밝힌다
    if (!p || !p.first) return "";
    var only = p.docs.length === 1 && p.lastKey === "list" ? "명단만으로 세면 " : p.missing.length ? "지금까지 받은 것으로 세면 " : "";
    return only + (p.weekend ? "빠르면 " : "") + short(p.first) + "부터" + (p.left > 0 ? ", " + p.left + "일 남음" : ". 기다리는 기간이 지났습니다");
  }
  function oddText(p, docs) { return p.odd.map(function (k) { return '<p class="odd"><b>' + DOC[k] + " 받은 날이 " + (+docs[k].slice(0, 4)) + "년 " + (+docs[k].slice(5, 7)) + "월로 적혀 있습니다.</b> 연도를 다시 봐 주세요. 이 날짜는 세지 않았습니다.</p>"; }).join(""); }
  function bindDates(box, slug, name, changed) {
    var out = $(".date-out", box);
    function draw() {
      var c = getCase(slug, name), p = plan(c.docs);
      $$("[data-doc]", box).forEach(function (i) { if (i.type === "checkbox") i.checked = !!c.docs[i.dataset.doc]; else if (document.activeElement !== i) i.value = c.docs[i.dataset.doc] || ""; });
      if (!p) { out.innerHTML = "<p>받은 날을 하나라도 넣으면 여기에 날짜가 나옵니다.</p>"; return; }
      if (!p.first) { out.innerHTML = oddText(p, c.docs); return; }
      var cells = "", now = iso(today());
      for (var i = 0; i <= p.wait + 1; i++) {
        var d = addDays(p.last, i), kind = i === 0 ? "받은 날" : i === p.wait + 1 ? "계약 가능" : i + "일째";
        cells += '<li class="' + (i === 0 ? "start" : i === p.wait + 1 ? "open" : "") + (iso(d) === now ? " now" : "") + '"><b>' + (d.getMonth() + 1) + "/" + d.getDate() + "</b><small>" + (iso(d) === now ? "오늘" : kind) + "</small></li>";
      }
      out.innerHTML = oddText(p, c.docs) + '<p class="when">' + (p.missing.length ? "지금까지 받은 것으로 세면 " : "") + (p.weekend ? "빠르면 " : "") + "<mark>" + say(p.first) + "</mark>부터 계약할 수 있습니다.</p>" +
        (p.weekend ? '<p class="odd"><b>기간의 마지막 날이 ' + DAY[p.end.getDay()] + "요일입니다.</b> 마지막 날이 주말·공휴일이면 하루 이틀 늦어질 수 있습니다. 본사나 가맹거래사에게 확인하세요.</p>" : "") +
        "<p>" + DOC[p.lastKey] + (p.lastKey === "list" ? "이" : "가") + " 가장 늦게 끝납니다. 받은 날의 다음 날부터 " + p.wait + "일을 셉니다." + (p.missing.length ? " <b>아직 날짜를 넣지 않은 것: " + p.missing.map(function (k) { return DOC[k]; }).join(", ") + ".</b> 더 늦게 받으면 날짜가 밀립니다." : "") + '</p><ol class="cal">' + cells + '</ol><p class="actions"><button type="button" class="ics">달력 파일 받기(.ics)</button><span class="src">하루 한 통 알림과 계약할 수 있는 날이 들어 있습니다. 점주 이름과 번호는 넣지 않습니다.</span></p>';
      $(".ics", out).addEventListener("click", function () { saveIcs(name, p, slug); });
    }
    box.oninput = function (ev) {
      var i = ev.target; if (!i.dataset.doc) return;
      var c = getCase(slug, name); c.name = name || c.name;
      c.docs[i.dataset.doc] = i.type === "checkbox" ? i.checked : i.value; saveCase(c); draw(); if (changed) changed();
    };
    box.redraw = draw; // 다른 탭에서 날짜를 고치면 storage 이벤트가 다시 그린다
    draw();
  }
  window.addEventListener("storage", function (ev) {
    if (ev.key && ev.key.indexOf(PRE) !== 0) return;
    var d = $("#dates"); if (d && d.redraw) d.redraw();
    if (page && page.progress) page.progress();
  });
  function icsText(name, p, slug) {
    var home = location.origin + BASE + "/call/?b=" + encodeURIComponent(slug);
    var d8 = function (d) { return iso(d).replace(/-/g, ""); }, stamp = new Date().toISOString().replace(/[-:]|\.\d+/g, "");
    var esc5 = function (s) { return s.replace(/([,;\\])/g, "\\$1").replace(/\n/g, "\\n"); };
    var fold = function (line) { // 한 줄 75바이트까지
      var out = "", size = 0;
      Array.from(line).forEach(function (ch) { var n = new TextEncoder().encode(ch).length; if (size + n > 73) { out += "\r\n "; size = 1; } out += ch; size += n; });
      return out;
    };
    var ev = function (id, lines) { return ["BEGIN:VEVENT", "UID:" + id + "-" + stamp + "@yeoltong", "DTSTAMP:" + stamp].concat(lines, "END:VEVENT"); };
    var rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//yeoltong//KO", "CALSCALE:GREGORIAN"];
    for (var i = 1; i <= Math.min(10, p.wait); i++) {
      var day = addDays(p.last, i);
      rows = rows.concat(ev("call" + i, ["DTSTART:" + d8(day) + "T150000", "DTEND:" + d8(day) + "T151000", "SUMMARY:" + esc5(name + " 점주에게 " + i + "번째 전화"), "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + esc5("점주에게 전화할 시간 " + home), "TRIGGER:PT0M", "END:VALARM", "URL:" + home, "DESCRIPTION:" + esc5("여기서 이어서 걸고 답을 적습니다: " + home)]));
    }
    rows = rows.concat(ev("open", ["DTSTART;VALUE=DATE:" + d8(p.first), "DTEND;VALUE=DATE:" + d8(addDays(p.first, 1)), "SUMMARY:" + esc5(name + " 계약할 수 있는 가장 이른 날"), "DESCRIPTION:" + esc5(DOC[p.lastKey] + " 받은 날의 다음 날부터 " + p.wait + "일을 센 날짜입니다. 마지막 날이 주말·공휴일이면 하루 이틀 늦어질 수 있습니다. 법률 자문이 아닙니다. 점주들의 답을 모은 장부: " + home), "URL:" + home]));
    return rows.concat("END:VCALENDAR").map(fold).join("\r\n") + "\r\n";
  }
  function saveIcs(name, p, slug) {
    var a = document.createElement("a"), u = URL.createObjectURL(new Blob([icsText(name, p, slug)], { type: "text/calendar;charset=utf-8" }));
    a.href = u; a.download = name.replace(/[\\/:*?"<>|]/g, "") + "-14일.ics"; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(u); }, 2000);
  }

  // ── 자료 받기: 10초가 넘으면 늦는다고 알리고, 25초에 멈춘다
  function loadJSON(path, slow) {
    var ctl = window.AbortController ? new AbortController() : null;
    var t1 = setTimeout(slow, 10000), t2 = setTimeout(function () { if (ctl) ctl.abort(); }, 25000);
    var end = function () { clearTimeout(t1); clearTimeout(t2); };
    return fetch(path, ctl ? { signal: ctl.signal } : {}).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) { end(); return d; }, function (e) { end(); throw e; });
  }

  // 안내 문구는 첫 HTML의 <template id="msg-…">에 있다. 복사해서 box에 넣는다
  function say_(box, id, retry) {
    box.innerHTML = ""; box.appendChild($("#msg-" + id).content.cloneNode(true));
    var b = $(".retry", box); if (b) b.addEventListener("click", retry);
  }

  var shut = [];
  window.addEventListener("beforeprint", function () { shut = $$("details.rest:not([open])"); shut.forEach(function (d) { d.open = true; }); });
  window.addEventListener("afterprint", function () { shut.forEach(function (d) { d.open = false; }); });

  window.YT = { BASE: BASE, WEEK: WEEK, $: $, $$: $$, esc: esc, store: store, blocked: function () { return warned; }, getCase: getCase, saveCase: saveCase, allCases: allCases, done: done, markAsked: markAsked, tabs: tabs, ownerName: ownerName, to: to, nextIndex: nextIndex, say: say_, openText: openText, today: function () { return iso(today()); }, copy: copy, plan: plan, leftText: leftText, bindDates: bindDates, loadJSON: loadJSON, icsText: icsText };

  // ── 나란히 보기에 담기(세 개까지)
  var picks = store.get("picks", []);
  function syncPicks(msg) {
    $$(".pick").forEach(function (c) { c.checked = picks.some(function (p) { return p.slug === c.value; }); });
    var bar = $("#pickbar");
    bar.hidden = !picks.length || !!$("#compare") || !!$("#call");
    document.body.classList.toggle("has-pickbar", !bar.hidden);
    $("#pickbar-text").textContent = msg || picks.map(function (p) { return p.name; }).join(", ");
    $("#pickbar-go").href = BASE + "/compare/?b=" + picks.map(function (p) { return encodeURIComponent(p.slug); }).join(",");
  }
  document.addEventListener("change", function (ev) {
    var c = ev.target;
    if (!c.classList || !c.classList.contains("pick")) return;
    var full = c.checked && picks.length >= 3;
    if (c.checked && !full) picks.push({ slug: c.value, name: c.dataset.name });
    if (!c.checked) picks = picks.filter(function (p) { return p.slug !== c.value; });
    store.set("picks", picks); syncPicks(full ? "세 개까지입니다. 하나를 빼 주세요." : "");
  });
  $("#pickbar").setAttribute("role", "status");
  $("#pickbar-clear").addEventListener("click", function () { picks = []; store.set("picks", picks); syncPicks(); });

  // ── 준비 자금
  function won(k) { var man = Math.round(k / 10); if (man < 10000) return man.toLocaleString("ko-KR") + "만 원"; var r = man % 10000; return Math.floor(man / 10000) + "억" + (r ? " " + r.toLocaleString("ko-KR") + "만" : "") + " 원"; }
  function applyBudget() {
    var man = Number(store.get("budget", 0)) || 0;
    $$(".budget").forEach(function (i) { if (document.activeElement !== i) i.value = man || ""; });
    $$(".gap").forEach(function (g) {
      var cost = Number(g.dataset.cost), diff = man * 10 - cost;
      g.textContent = !man || !cost ? "" : diff < 0 ? "준비 자금보다 " + won(-diff) + " 많음" : "준비 자금에서 " + won(diff) + " 남음(점포 보증금·권리금 빼기 전)";
      g.classList.toggle("short", !!man && diff < 0);
    });
  }
  document.addEventListener("input", function (ev) { if (ev.target.classList && ev.target.classList.contains("budget")) { store.set("budget", Math.max(0, Number(ev.target.value) || 0)); applyBudget(); } });

  // ── 긴 인용은 세 줄까지만 보이고 더 보기로 편다. 긴 표는 나머지를 접어 둔다
  $$(".top-split blockquote.big").forEach(function (q) {
    q.classList.add("clamp");
    if (q.firstElementChild.scrollHeight <= q.firstElementChild.clientHeight + 4) { q.classList.remove("clamp"); return; }
    var b = document.createElement("button"); b.type = "button"; b.className = "unclamp"; b.textContent = "문장 끝까지 보기";
    b.addEventListener("click", function () { q.classList.remove("clamp"); b.remove(); });
    q.insertAdjacentElement("afterend", b);
  });
  $$(".more-rows").forEach(function (b) {
    b.addEventListener("click", function () { var t = b.parentNode.previousElementSibling, first = $(".more a", t); t.classList.add("all"); b.parentNode.remove(); if (first) first.focus({ preventScroll: true }); });
  });
  if (WEEK && today() - toDate(WEEK) > 14 * 864e5 + 36e5) $("#old-week").hidden = false; // 새 측정이 두 주 넘게 들어오지 않았다
  var callbar = $(".callbar"), mainCall = $(".wide-btn");
  if (callbar && mainCall) { // 고정 단추는 본문의 같은 단추가 화면에서 지나간 뒤에만
    var bar = function () { callbar.classList.toggle("on", mainCall.getBoundingClientRect().bottom < 0); };
    window.addEventListener("scroll", bar, { passive: true }); bar();
  }

  // ── 첫 화면: 다시 온 사람에게는 남은 통화부터
  function weekSay(w) { var p = w.split("-"); return +p[1] + "월 " + +p[2] + "일"; }
  function seenWeek(slug) { var c = getCase(slug); c.week = WEEK; store.set("case:" + slug, c); }
  function weekNews(c) { // 저장할 때의 측정 주와 지금 측정 주에 창업 질문 답 몇 편에 나왔는지. 첫 화면의 목록에서 읽는다
    var li = $$("#brand-list li").filter(function (x) { return x.dataset.b === c.slug; })[0], weeks = li ? $("#brand-list").dataset.weeks.split(",") : [];
    var was = weeks.indexOf(c.week), n = li ? li.dataset.weeks.split(",") : [];
    return was < 0 ? "" : " 창업을 물은 답 가운데 이 브랜드가 나온 것은 " + weekSay(c.week) + " 주 " + n[was] + "편, 이번 " + n[weeks.indexOf(WEEK)] + "편입니다.";
  }
  var resume = $("#resume");
  if (resume) {
    var cases = allCases();
    if (cases.length) {
      var c0 = cases[0], n0 = done(c0), b0 = encodeURIComponent(c0.slug), p0 = plan(c0.docs), i0 = nextIndex(c0), callTo = BASE + "/call/?b=" + b0;
      document.body.classList.add("again");
      $("#home-title").innerHTML = !c0.owners.length ? esc(c0.name) + (c0.asked ? "에 번호를<br>달라고 했습니다." : "<br>시작했습니다.") : esc(c0.name) + " " + n0 + "통 했습니다.<br>" + (n0 < 10 ? 10 - n0 + "통 남았습니다." : "열 통을 모두 했습니다.");
      resume.hidden = false; $("#hero-ai").hidden = true; $("#hero-tabs").hidden = true; $("#ten-ask").hidden = true; $("#hero-say").hidden = true; $("#hero-book").hidden = true;
      var slips = c0.owners.concat(Array.from({ length: Math.max(0, 10 - c0.owners.length) }, function () { return {}; })).map(function (o) { return { name: "", status: o.status }; }); // 첫 화면의 쪽지에는 상호를 적지 않는다
      resume.innerHTML = '<a class="tabs-link" href="' + callTo + '" aria-label="' + esc(c0.name) + ' 통화 이어 하기">' + tabs(n0, null, slips) + "</a>" +
        '<p class="ten-ask">' + (i0 >= 0 ? '<a class="btn big" href="' + callTo + "&go=" + (i0 + 1) + '">' + "다음 점주에게 이어서 걸기</a>" : c0.owners.length < 10 ? '<a class="btn big" href="' + callTo + '">' + (c0.owners.length ? "점주 번호 더 적기" : "번호를 받았으면 적기") + "</a>" : '<a class="btn big" href="' + BASE + "/note/?b=" + b0 + '">장부 보기</a>') + "</p>" +
        '<dl class="now-line"><div><dt>계약할 수 있는 날</dt><dd>' + (p0 && p0.first ? esc(openText(p0)) : '<a href="' + BASE + "/brand/" + b0 + '/#days">받은 날을 적으면 나옵니다</a>') + "</dd></div>" +
        (c0.week && c0.week !== WEEK ? '<div class="news"><dt>새 측정</dt><dd>' + weekSay(WEEK) + " 주의 AI 답이 새로 나왔습니다." + weekNews(c0) + ' <a class="saw" data-slug="' + esc(c0.slug) + '" href="' + BASE + "/brand/" + b0 + '/">AI가 한 말 보기</a></dd></div>' : "") +
        '<div><dt>장부</dt><dd><a href="' + BASE + "/note/?b=" + b0 + '">지금까지의 장부 보기</a></dd></div></dl>' +
        (cases.length > 1 ? '<p class="others">다른 통화: ' + cases.slice(1, 4).map(function (c) { return '<a href="' + BASE + "/call/?b=" + encodeURIComponent(c.slug) + '">' + esc(c.name) + " " + done(c) + "통</a>"; }).join(" ") + "</p>" : "");
    }
  }
  document.addEventListener("click", function (ev) { var a = ev.target.closest && ev.target.closest(".saw"); if (a) seenWeek(a.dataset.slug); }); // 눌러 본 뒤에만 알림을 끈다
  var list = $("#brand-list");
  if (list) {
    var rows = $$("li", list), fName = $("#f-name"), fSec = $("#f-sector"), fSort = $("#f-sort"), more = $("#f-more"), status = $("#f-status"), first = status.textContent, all = false;
    var section = $("#brand-section"), slot = $("#found-slot"), filters = $(".filters"), home = document.createComment("list");
    section.parentNode.insertBefore(home, section);
    var missing = JSON.parse($("#missing").textContent), WHYNOT = { no_match: "공정위 가맹 자료에서 같은 이름을 찾지 못했습니다", not_in_2025: "공정위 2025년 자료에는 없습니다", other_category: "공정위 자료에 외식이 아닌 업종으로 적혀 있습니다" };
    var dist = function (a, b) { // 편집 거리
      var row = [], i, j; for (j = 0; j <= b.length; j++) row[j] = j;
      for (i = 1; i <= a.length; i++) { var prev = row[0]; row[0] = i; for (j = 1; j <= b.length; j++) { var t = row[j]; row[j] = Math.min(row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1)); prev = t; } }
      return row[b.length];
    };
    var object = function (name) { // 을/를. 한글로 끝나지 않으면 둘 다 적는다
      var c = name.charCodeAt(name.length - 1); return c >= 0xAC00 && c <= 0xD7A3 ? ((c - 0xAC00) % 28 ? "을" : "를") : "을(를)";
    };
    var hint = function (word) { // 결과가 없을 때: AI 답에는 나오지만 빠진 이름, 비슷한 이름
      var h = "", out = word.length < 2 ? [] : missing.filter(function (m) { return m[3].some(function (k) { return k.indexOf(word) >= 0 || k.length > 2 && word.indexOf(k) >= 0; }); }).slice(0, 2);
      out.forEach(function (m) { h += "<p><b>" + esc(m[0]) + "</b>: AI 답 " + m[1] + "편에 나오지만 " + WHYNOT[m[2]] + ".</p>"; });
      if (!out.length && word.length > 1) {
        var near = rows.map(function (r) { return { r: r, d: Math.min.apply(null, r.dataset.key.split(" ").map(function (k) { return dist(word, k); })) }; })
          .filter(function (x) { return x.d <= (word.length < 4 ? 1 : 2); }).sort(function (a, b) { return a.d - b.d; }).slice(0, 3);
        if (near.length) h += '<p class="near">' + near.map(function (x) { return '<a href="' + esc($("a", x.r).getAttribute("href")) + '">' + esc(x.r.dataset.name) + "</a>"; }).join(", ") + object(near[near.length - 1].r.dataset.name) + " 찾으셨나요?</p>";
      }
      $("#f-hint").innerHTML = h;
      $("#f-none").hidden = h.indexOf('class="near"') >= 0; // 비슷한 이름이 있으면 없다는 말을 함께 하지 않는다
    };
    var remember = function () { // 뒤로 가기로 돌아왔을 때 찾던 말이 남게 주소에 적는다
      var u = new URLSearchParams(); if (fName.value.trim()) u.set("q", fName.value.trim()); if (fSec.value) u.set("s", fSec.value); if (fSort.value !== "last") u.set("o", fSort.value);
      history.replaceState(history.state, "", location.pathname + (u.toString() ? "?" + u : "") + location.hash);
    };
    var askTen = $("#ask-ten"), askHref = askTen.getAttribute("href"), askFirst = $("#ask-first"), touch = window.matchMedia && matchMedia("(pointer: coarse)").matches;
    var askSay = touch ? "번호 열 개 달라고 문자 보내기" : "보낼 문자 보기·복사";
    // 고른 브랜드를 두고 AI가 한 말(GenRank)을 쪽지 열 장 위에 놓는다. 고르지 않으면 첫 HTML의 예시로 돌아온다
    var heroAi = $("#hero-ai"), heroFirst = heroAi.innerHTML, heroSlug = "", heroWait = 0;
    var heroFor = function (li) {
      var s = li ? li.dataset.b : "";
      if (s === heroSlug) return;
      heroSlug = s; clearTimeout(heroWait);
      if (!s) { heroAi.dataset.b = heroAi.dataset.first; heroAi.innerHTML = heroFirst; return; }
      var put = function () {
        loadJSON(heroAi.dataset.dir + encodeURIComponent(s) + ".json", function () { if (heroSlug === s) say_(heroAi, "slow"); }).then(function (d) {
          if (heroSlug !== s) return; // 그 사이 다른 브랜드를 골랐다
          var q = d.q.filter(function (x) { return x.ai; })[0], a = q && q.ai;
          heroAi.dataset.b = s;
          heroAi.innerHTML = '<p class="claim-head"><a href="' + BASE + "/brand/" + encodeURIComponent(s) + '/">' + esc(d.name) + '</a>, AI가 한 말 <span class="ratio">AI ' + (a ? 1 : 0) + " : 점주 " + done(getCase(s, d.name)) + "</span></p>" +
            (a ? '<figure class="ai-said"><blockquote><p>' + esc(a.text) + "</p></blockquote><figcaption>" + esc(a.model) + " · 측정 주 " + esc(a.week) + ' · <a href="' + esc(a.gr) + '">GenRank에서 보기</a></figcaption></figure>' : '<p class="ai-none">이 브랜드를 따로 설명한 AI 문장은 찾지 못했습니다. <a href="' + esc(d.gr) + '">GenRank에서 보기</a></p>') + '<p class="src">' + esc(d.now) + "</p>";
        }, function () { if (heroSlug === s) say_(heroAi, "fail", put); });
      };
      heroWait = setTimeout(put, 250); // 글자를 치는 동안에는 받지 않는다
    };
    var askFor = function (li) { // 브랜드를 고르면 큰 단추가 그 본사에 보낼 문자를 연다. 컴퓨터에서는 문자 앱 대신 보낼 글이 있는 화면으로 간다
      askFirst.textContent = "";
      var name = li ? li.dataset.name : "";
      askTen.textContent = !li ? askSay : touch ? name + " 점주 번호 열 개 달라고 문자 보내기" : name + " 본사에 " + askSay;
      askTen.dataset.slug = li ? li.dataset.b : ""; askTen.dataset.name = name;
      askTen.href = !li ? askHref : touch ? "sms:?&body=" + encodeURIComponent(askTen.dataset.text.replace("{b}", name)) : BASE + "/brand/" + encodeURIComponent(li.dataset.b) + "/#request";
      heroFor(li);
      heroAi.hidden = !li && (!!fName.value.trim() || document.body.classList.contains("again"));
      $("#ten-ask").hidden = !li && document.body.classList.contains("again");
      document.body.classList.toggle("finding", !!fName.value.trim());
    };
    askTen.addEventListener("click", function (ev) {
      if (!askTen.dataset.slug) { ev.preventDefault(); askFirst.textContent = "브랜드를 먼저 고르세요."; fName.focus(); } // 누구에게 보낼지 아직 모른다
      else if (touch) markAsked(askTen.dataset.slug, askTen.dataset.name);
    });
    var filter = function () {
      var word = norm(fName.value), sec = fSec.value, sort = fSort.value, active = !!(fName.value.trim() || sec);
      var hit = rows.filter(function (r) { return (!fName.value.trim() || (word && r.dataset.key.indexOf(word) >= 0)) && (!sec || r.dataset.sector === sec); });
      var by = function (k, up) { return function (a, b) { return up ? a.dataset[k] - b.dataset[k] : b.dataset[k] - a.dataset[k]; }; };
      var name = function (a, b) { return a.dataset.name.localeCompare(b.dataset.name, "ko"); };
      hit.sort(function (a, b) {
        if (word && fName.value.trim()) { var x = norm(a.dataset.name).indexOf(word) === 0, y = norm(b.dataset.name).indexOf(word) === 0; if (x !== y) return x ? -1 : 1; }
        if (sort === "last") return ((b.dataset.last > 0) - (a.dataset.last > 0)) || name(a, b);
        if (sort === "cost") { var p = +a.dataset.cost || Infinity, q = +b.dataset.cost || Infinity; return p === q ? name(a, b) : p - q; } // 값이 없거나 이례적이면 맨 뒤
        return (sort === "name" ? 0 : by(sort)(a, b)) || name(a, b);
      });
      var few = fName.value.trim() ? 6 : 12; // 이름으로 찾을 때는 아래 내용이 멀어지지 않게 적게 보인다
      if (hit.length === few + 1) few++; // 하나만 남으면 다 보여 준다
      filters.hidden = !hit.length || (!!fName.value.trim() && !sec && hit.length < 2); // 하나뿐이면 고르고 세울 것이 없다
      rows.forEach(function (r) { r.classList.remove("on"); });
      hit.forEach(function (r, i) { list.appendChild(r); r.classList.toggle("on", all || i < few); });
      list.classList.add("ready");
      askFor(fName.value.trim() && hit[0]);
      $("#f-empty").hidden = hit.length > 0;
      hint(hit.length ? "" : word);
      more.hidden = all || hit.length <= few;
      more.textContent = "더 보기(" + (hit.length - few) + "개 남음)";
      status.textContent = active ? "찾은 브랜드 " + hit.length + "개" : sort === "last" ? first : { name: "가나다순입니다.", chg: "명의 변경 비율이 높은 것부터입니다. 가맹점 10곳 미만은 뒤에 둡니다. 비율이 높다고 나쁜 브랜드라는 뜻이 아닙니다.", out: "끝난 계약 비율이 높은 것부터입니다. 가맹점 10곳 미만이거나 값이 이례적이면 뒤에 둡니다.", cost: "신고된 창업 비용이 적은 것부터입니다. 값이 이례적이거나 비어 있으면 뒤에 둡니다.", stores: "가맹점이 많은 것부터입니다." }[sort];
      // 이름으로 찾으면 결과를 검색 칸 바로 아래에 놓는다. 업종만 고르면 목록 자리에서 거른다
      var place = fName.value.trim() ? slot : null;
      if (place && section.parentNode !== place) place.appendChild(section);
      if (!place && section.parentNode !== home.parentNode) home.parentNode.insertBefore(section, home.nextSibling);
    };
    [fName, fSec, fSort].forEach(function (el) { el.addEventListener("input", function () { all = false; filter(); remember(); }); });
    fName.addEventListener("input", function () { // 휴대폰 자판이 올라와도 결과가 보이게 검색 칸을 화면 위로 올린다
      if (window.innerWidth < 768 && fName.value.trim() && fName.getBoundingClientRect().top > 90) $("#finder").scrollIntoView({ block: "start" });
    });
    more.addEventListener("click", function () { var next = $$("li.on", list).length; all = true; filter(); var a = $$("li.on a", list)[next]; if (a) a.focus({ preventScroll: true }); });
    $("#f-clear").addEventListener("click", function () { fName.value = ""; fSec.value = ""; filter(); remember(); fName.focus(); });
    $("#finder").addEventListener("submit", function () { var a = $("li.on a", list); if (a && fName.value.trim()) location.href = a.href; });
    var back = new URLSearchParams(location.search);
    fName.value = back.get("q") || ""; fSec.value = back.get("s") || ""; fSort.value = back.get("o") || "last";
    if (fSort.selectedIndex < 0) fSort.value = "last";
    if (fSec.selectedIndex < 0) fSec.value = "";
    filter();
  }

  // ── 브랜드 페이지: 진행 상황과 날짜
  if (page) {
    var slug = page.dataset.slug, bname = page.dataset.name, line = $("#case-line");
    var progress = function () {
      var c = getCase(slug, bname), p = plan(c.docs), n = done(c);
      line.hidden = !c.owners.length && !p && !c.asked;
      line.innerHTML = "<p><b>열 통 중 " + n + "통</b>" + (p ? " · " + (openText(p) || leftText(p)) : "") + '</p><a href="' + BASE + "/note/?b=" + encodeURIComponent(slug) + '">장부 보기</a>';
      if (n) $$("a.btn[href$='/call/?b=" + encodeURIComponent(slug) + "']").forEach(function (a) { a.textContent = "이어서 전화하기"; });
    };
    page.progress = progress;
    bindDates($("#dates"), slug, bname, progress); progress();
  }

  // ── 나란히 보기
  var box = $("#compare");
  if (box) {
    var asked = new URLSearchParams(location.search).get("b"), DATA = null;
    var slugs = (asked !== null ? asked.split(",") : picks.map(function (p) { return p.slug; })).filter(Boolean);
    var note = $("#compare-note"), empty = box.innerHTML;
    var tally = function (s) {
      var c = getCase(s), pick = function (id, v) { var got = c.owners.filter(function (o) { return o.status === "done" && o.answers && o.answers[id] && o.answers[id] !== "skip"; }); return got.length ? got.filter(function (o) { return o.answers[id] === v; }).length + "명 / 답한 " + got.length + "명" : "아직 없음"; };
      return [["내가 전화한 점주", done(c) ? done(c) + "명" : "아직 없음"], ["가게를 넘겨받았다고 함", pick("own", "took")], ["매출이 더 적다고 함", pick("sales", "less")], ["다시 하겠다고 함", pick("again", "yes")]];
    };
    var spoken = function (html) { var d = document.createElement("div"); d.innerHTML = html; var c = $(".cl", d); return c ? c.textContent : ""; };
    var render = function () {
      $("#budget-box").hidden = true;
      slugs = slugs.filter(function (s, i) { return DATA[s] && slugs.indexOf(s) === i; }).slice(0, 3);
      if (!slugs.length) { box.innerHTML = empty; note.textContent = asked ? "주소에 적힌 브랜드를 찾지 못했습니다." : ""; return; }
      var bs = slugs.map(function (s) { return DATA[s]; }), called = slugs.some(function (s) { return done(getCase(s)); });
      var rows = bs[0].rows.map(function (r, i) { return [r[0], bs.map(function (b) { return b.rows[i] ? b.rows[i][1] : "-"; })]; });
      rows[0][1] = rows[0][1].map(function (v, i, all) { var s = spoken(v); return s && all.slice(0, i).some(function (x) { return spoken(x) === s; }) ? "왼쪽과 같은 문장" : v; });
      $("#budget-box").hidden = false;
      if (called) { var t = slugs.map(tally); rows = rows.concat(t[0].map(function (r, i) { return [r[0], t.map(function (x) { return x[i][1]; })]; })); }
      box.innerHTML = '<div class="cmp-wrap"><table class="cmp n' + bs.length + '"><caption class="sr">담은 브랜드 비교</caption><thead><tr><th scope="col"><span class="sr">항목</span></th>' + bs.map(function (b, i) { return '<th scope="col"><a href="' + esc(b.url) + '">' + esc(b.name) + '</a><a class="gr" href="' + esc(b.gr) + '"><span class="sr">' + esc(b.name) + ', </span>GenRank에서 보기</a><button type="button" class="ghost rm" data-slug="' + esc(slugs[i]) + '" aria-label="' + esc(b.name) + ' 빼기">빼기</button></th>'; }).join("") + "</tr></thead><tbody>" +
        rows.map(function (r) { var sub = r[0].indexOf("- ") === 0; return "<tr" + (sub ? ' class="sub"' : r[0] === "AI가 한 말" ? ' class="saidrow"' : "") + '><th scope="row">' + esc(sub ? r[0].slice(2) : r[0]) + "</th>" + r[1].map(function (v) { return "<td>" + (r[0] === "AI가 한 말" ? "<div>" + v + "</div>" : v) + "</td>"; }).join("") + "</tr>"; }).join("") +
        '<tr><th scope="row">다음 할 일</th>' + bs.map(function (b) { return '<td><a class="btn" href="' + esc(b.call) + '">점주에게 전화</a></td>'; }).join("") + "</tr></tbody></table></div>";
      var mine = picks.map(function (p) { return p.slug; }).join(",") === slugs.join(",");
      note.innerHTML = mine ? "" : '주소에 적힌 브랜드를 보고 있습니다. 내가 담아 둔 목록은 그대로입니다. <button type="button" class="ghost keep">이 목록으로 바꾸기</button>';
      applyBudget();
    };
    var keep = function () { picks = slugs.map(function (s) { return { slug: s, name: DATA[s].name }; }); store.set("picks", picks); };
    document.addEventListener("click", function (ev) {
      var t = ev.target;
      if (t.classList.contains("rm")) {
        var own = picks.map(function (p) { return p.slug; }).join(",") === slugs.join(",");
        slugs = slugs.filter(function (s) { return s !== t.dataset.slug; });
        if (own) keep();
        history.replaceState(null, "", location.pathname + (slugs.length ? "?b=" + slugs.map(encodeURIComponent).join(",") : "")); asked = null; render();
      }
      if (t.classList.contains("keep")) { keep(); render(); note.textContent = "내 목록을 바꿨습니다."; }
    });
    var start = function () {
      say_(box, "loading");
      loadJSON(box.dataset.src, function () { say_(box, "slow"); }).then(function (d) { DATA = d; render(); }).catch(function () { say_(box, "fail", start); });
    };
    if (slugs.length) start();
  }

  syncPicks(); applyBudget();
})();
