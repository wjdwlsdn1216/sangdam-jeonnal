// 열 통: 통화 화면(/call/)과 장부 화면(/note/).
// 화면에 알리는 것: 받는 중·10초 넘게 늦음·받지 못함·없는 브랜드는 start(), 고른 브랜드 없음은 choose(), 마친 통화 없음은 viewNote(),
// 읽지 못한 명단 줄은 #paste-go, 저장이 막힌 기기는 Y.blocked()가 맡는다. 문구는 첫 HTML의 <template id="msg-…">에 있다.
// 장부는 book()이 그린다. 질문마다 AI가 한 말(GenRank) → 점주 열 칸 → 본사가 신고한 숫자 차례다.
(function () {
  "use strict";
  var Y = window.YT, $ = Y.$, $$ = Y.$$, esc = Y.esc, BASE = Y.BASE;
  var query = new URLSearchParams(location.search), slug = query.get("b"), D = null, C = null;
  var TRY = query.get("practice") === "1"; // 연습: 실제 브랜드의 질문을 쓰고, 답은 사용자가 누른다. 지어낸 답은 어디에도 없다
  var root = $("#call") || $("#note"), app = $("#call-app") || $("#note-app"), dir = root.dataset.dir, onCall = root.id === "call";
  var link = function (path, s) { return BASE + path + "?b=" + encodeURIComponent(s || slug) + (!s && TRY ? "&practice=1" : ""); };
  var STATUS = { done: "통화함", noanswer: "안 받음", refused: "거절함" };
  var pretty = window.YTPaste.pretty, okPhone = window.YTPaste.okPhone;
  var NOTREAL = "연습입니다. 실제 점주 답이 아닙니다.";
  var ownerName = Y.ownerName, to = Y.to, still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var blank = $(".book", app) ? $(".book", app).outerHTML : ""; // 첫 HTML에 든 빈 장부

  function save() { // 날짜는 다른 화면에서만 고치므로, 저장된 것을 그대로 둔다(두 탭에서 덮어쓰지 않게)
    C.docs = Y.getCase(slug, D.name, TRY).docs;
    Y.saveCase(C, TRY);
  }
  function focusOn(sel) { var h = $(sel, app); if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); } window.scrollTo(0, 0); }

  // ══ 통화 화면
  var note = "", nearForm = false, adding = "", asking = -1, gone = null, inside = false; // note: 한 번 보여 줄 안내(nearForm이면 적는 칸 옆, 아니면 큰 전화 단추 위), asking: 지울지 묻는 줄, gone: 방금 지운 점주, inside: 통화 화면에 들어와 있음
  function nextIndex() { return Y.nextIndex(C); }
  function banner() {
    return !TRY ? "" : '<p class="practice"><b>' + NOTREAL + "</b> " + esc(D.name) + "의 AI 문장, 신고 숫자, 질문은 실제 자료이고 답은 내가 눌러 본 것입니다. 전화는 걸리지 않습니다." + "</p>";
  }
  function blankOwners() { return Array.from({ length: 10 }, function () { return { name: "", phone: "", status: "", answers: {}, memo: "" }; }); }
  // 명단을 넣은 바로 뒤에 받은 날을 묻는다. 이 날짜로 계약할 수 있는 날을 센다
  function askDate() {
    if (TRY || !C.owners.length || Y.getCase(slug, D.name).docs.list) return "";
    return '<div class="got"><p><b>이 명단은 언제 받았나요?</b> 받은 날의 다음 날부터 14일을 셉니다.</p><p class="actions"><button type="button" class="ghost" id="got-today">오늘</button><button type="button" class="ghost" id="got-other">다른 날</button><label id="got-pick" hidden>받은 날<input type="date" id="got-date"></label></p></div>';
  }
  function gotList(day) { var c = Y.getCase(slug, D.name); c.name = D.name; c.docs.list = day; Y.saveCase(c); C.docs = c.docs; viewList(); var h = $(".count", app); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } }
  function smsHref() { return "sms:?&body=" + encodeURIComponent(D.request); }

  function viewList(just) {
    var n = Y.done(C), next = nextIndex(), p = Y.plan(C.docs), left = 10 - n;
    $(".etiquette").hidden = false;
    document.body.classList.remove("in-call");
    var rows = C.owners.map(function (o, i) {
      if (i === asking) return '<li class="sure"><span class="no">' + (i + 1) + '</span><span class="who"><b>' + esc(ownerName(o, i)) + '의 번호와 답을 지울까요?</b></span><button type="button" class="x-yes" data-i="' + i + '">지우기</button><button type="button" class="ghost x-no" data-i="' + i + '">그만두기</button></li>';
      return '<li class="' + (o.status || "wait") + '"><span class="no">' + (i + 1) + '</span><span class="who"><b>' + esc(ownerName(o, i)) + "</b><small>" + (o.phone ? esc(o.phone) : TRY ? "연습 번호" : "번호 없음") + (o.status ? " · " + STATUS[o.status] : "") + '</small></span><button type="button" class="' + (i === next ? "" : "ghost") + ' go" data-i="' + i + '">' + (o.status === "done" ? "답 보기" : "전화") + "</button>" +
        (TRY ? "" : '<button type="button" class="ghost x" data-i="' + i + '" aria-label="' + esc(ownerName(o, i)) + ' 지우기">지우기</button>') + "</li>";
    }).join("");
    var room = 10 - C.owners.length, none = !C.owners.length;
    if (!room) nearForm = false;
    var says = '<p class="msg-line" id="list-msg" role="status">' + (nearForm ? "" : esc(note)) + (gone ? ' <button type="button" class="ghost" id="undo">되돌리기</button>' : "") + "</p>";
    var ask = none && !TRY ? '<section class="first"><h2>먼저 번호 열 개를 받으세요</h2><p>본사가 줘야 하는 문서에 가까운 점주 열 명의 번호가 있습니다. 받을 문서와 법 조항을 적은 문자를 만들어 두었습니다.</p><p class="actions"><a class="btn big" id="ask-list" href="' + esc(smsHref()) + '">번호 열 개 달라고 문자 보내기</a><button type="button" class="ghost" id="ask-copy">문자 복사</button><span class="copied" role="status"></span></p><p class="src"><a href="' + BASE + "/brand/" + encodeURIComponent(slug) + '/#request">보낼 글 먼저 보기</a> · <a href="' + link("/call/") + '&practice=1">명단 없이 연습 통화</a></p></section>' : "";
    var forms = TRY ? "" : room > 0 ? '<section class="add"><h2>' + (none ? "받았으면 옮겨 적으세요" : "점주 더 적기(" + room + "명 남음)") + "</h2>" +
      '<form id="one"><label>상호<input name="name" autocomplete="off" maxlength="30"></label><label>전화번호<input name="phone" type="tel" inputmode="tel" autocomplete="off"></label><button>한 명 적기</button></form>' +
      '<details' + (adding ? " open" : "") + '><summary>명단을 통째로 붙여 넣기</summary><label for="paste">한 줄에 한 곳씩이면 가장 잘 읽습니다. 상호와 전화번호가 있으면 됩니다.</label><textarea id="paste" rows="5" placeholder="1. 가게 이름, 주소, 전화번호">' + esc(adding) + '</textarea><button type="button" id="paste-go">명단 넣기</button></details>' +
      '<p class="msg-line" id="add-msg" role="status">' + (nearForm ? esc(note) : "") + '</p><p class="src">상호와 번호는 이 기기에만 저장됩니다. 주소, 복사, 인쇄에 들어가지 않습니다.</p></section>' : "";
    app.innerHTML = banner() + '<header class="call-head"><h2>' + esc(D.name) + '</h2><p class="count"><b>' + n + "</b>통 했고 " + left + "통 남았습니다" + (p && !TRY ? '<br><span class="open-day">' + esc(Y.openText(p) || Y.leftText(p)) + "</span>" : "") + "</p></header>" + lead(n) + Y.tabs(n, just, C.owners) + ask + says + askDate() +
      (next >= 0 ? '<p class="actions"><button type="button" class="big go" data-i="' + next + '">' + esc(to(C.owners[next], next)) + (TRY ? " 걸어 보기" : " 전화하기") + "</button></p>" : "") +
      (n ? '<p class="actions"><a class="btn to-note ' + (next >= 0 ? "ghost" : "neon") + '" href="' + link("/note/") + '">장부 보기</a></p>' : "") +
      (rows ? '<ol class="owners">' + rows + "</ol>" : "") + forms + (TRY ? '<p class="actions"><button type="button" class="ghost" id="restart">연습 처음부터</button><a class="btn ghost" href="' + BASE + "/call/?b=" + encodeURIComponent(slug) + '">연습 끝내고 진짜로 시작하기</a></p>' : "");
    note = ""; nearForm = false;
  }
  function add(list) {
    var room = 10 - C.owners.length, seen = C.owners.map(function (o) { return o.phone; }), fresh = list.filter(function (o) { if (o.phone && seen.indexOf(o.phone) >= 0) return false; seen.push(o.phone); return true; });
    var put = fresh.slice(0, room);
    put.forEach(function (o) { C.owners.push({ name: o.name, phone: o.phone, status: "", answers: {}, memo: "" }); });
    save();
    note = put.length ? (C.owners.length === 10 ? "열 곳을 모두 적었습니다." : put.length + "명을 적었습니다.") + (fresh.length > room ? " 열 곳까지라 " + (fresh.length - room) + "곳은 넣지 않았습니다." : "") + (list.length > fresh.length ? " 이미 있는 번호 " + (list.length - fresh.length) + "개는 뺐습니다." : "") : "이미 적은 번호입니다.";
    gone = null;
  }
  // 통화 화면에 들어가면 뒤로 가기 한 번으로 명단에 돌아오게 한다
  function enter(show) { if (!inside) { history.pushState({ call: 1 }, ""); inside = true; } gone = null; asking = -1; show(); }
  function leave() { if (inside) history.back(); else { viewList(); focusOn(".call-head h2"); } }
  function open(i) { enter(function () { if (C.owners[i].status === "done") viewGiven(i); else viewCall(i); }); }
  // 마친 통화: 답을 먼저 보여 주고, 고칠 때만 질문으로 들어간다
  function viewGiven(i) {
    var o = C.owners[i]; cur = i; step = -1;
    $(".etiquette").hidden = true; document.body.classList.add("in-call");
    app.innerHTML = banner() + '<div class="call-top"><button type="button" class="ghost" id="back">명단으로</button><p><b>' + esc(ownerName(o, i)) + "</b> <span>" + esc(D.name) + '</span></p></div><div class="card-q given-head"><h2>마친 통화입니다</h2></div>' + answersOf(o) + memo(o) + '<p class="actions"><button type="button" id="edit">답 고치기</button></p>';
    focusOn(".card-q h2");
  }

  var cur = 0, step = -1;
  function viewCall(i, at) {
    cur = i; step = at === undefined ? -1 : at;
    var o = C.owners[i], qs = D.q;
    o.answers = o.answers || {};
    $(".etiquette").hidden = true;
    document.body.classList.add("in-call");
    var fixing = o.status === "done";
    var tel = TRY ? '<p class="tel fake">연습이라 전화는 걸리지 않습니다</p>' : o.phone ? '<a class="tel" href="tel:' + o.phone.replace(/\D/g, "") + '">' + esc(o.phone) + "<span>누르면 전화가 걸립니다</span></a>" : '<p class="tel fake">번호를 적지 않은 가게입니다. 찾아가 물었다면 답만 적으세요.</p>';
    var top = '<div class="call-top"><button type="button" class="ghost" id="back">명단으로</button><p><b>' + esc(ownerName(o, i)) + "</b> <span>" + esc(D.name) + "</span></p></div>";
    var redial = !TRY && o.phone ? '<p class="redial"><a href="tel:' + o.phone.replace(/\D/g, "") + '">끊겼나요? ' + esc(o.phone) + " 다시 걸기</a></p>" : "";
    var body;
    if (step < 0) {
      body = (TRY ? "" : tel) + '<div class="card-q"><p class="step">첫마디</p><h2>“안녕하세요. ' + esc(D.name) + " 가맹을 알아보는 사람입니다. " + "본사가 준 가까운 가맹점 명단을" + ' 보고 전화드렸어요. 3분만 여쭤봐도 될까요?”</h2></div><div class="opts"><button type="button" id="begin">받았어요, 질문 시작</button><button type="button" class="ghost st" data-s="noanswer">안 받음</button><button type="button" class="ghost st" data-s="refused">거절함</button></div>';
    } else if (step < qs.length) {
      var q = qs[step];
      body = '<div class="step-line"><p class="step">질문 ' + (step + 1) + " / " + qs.length + '</p><span class="so-far" aria-hidden="true">' + qs.map(function (x, k) { return k <= step ? '<i class="on"></i>' : "<i></i>"; }).join("") + '</span></div><div class="card-q"><h2>' + esc(q.ask) + "</h2>" + '<p class="q-why">' + esc(q.why) + "</p>" + '</div><div class="opts" role="group" aria-label="답">' +
        q.opts.map(function (x) { return '<button type="button" class="ans" data-v="' + x.v + '" aria-pressed="' + (o.answers[q.id] === x.v) + '">' + esc(x.t) + "</button>"; }).join("") + '</div><div class="move"><button type="button" class="ghost" id="prev">' + (fixing && !step ? "그만 고치기" : "이전") + '</button><button type="button" class="ghost" id="skip">' + (o.answers[q.id] ? "다음" : "건너뛰기") + "</button></div>" + redial + '<div class="call-ai">' + aiRow(q) + "</div>" + memo(o);
    } else {
      body = '<p class="step">마지막</p><div class="card-q given-head"><h2>“도와주셔서 고맙습니다. 장사 잘되세요.”</h2></div><div class="opts"><button type="button" class="neon" id="finish">' + (fixing ? "고친 답 저장" : "통화 마치고 쪽지 뜯기") + '</button></div><div class="move"><button type="button" class="ghost" id="prev">이전</button></div>' + answersOf(o) + memo(o);
    }
    app.innerHTML = (TRY ? '<p class="practice line">' + NOTREAL + "</p>" : "") + top + body;
    focusOn(".card-q h2");
  }
  function memo(o) { return '<label class="memo">메모(이 기기에만 남고 복사에 들어가지 않음)<textarea id="memo" rows="2">' + esc(o.memo) + "</textarea></label>"; }
  function answersOf(o) {
    return '<dl class="given">' + D.q.map(function (q) { var x = q.opts.filter(function (y) { return y.v === (o.answers || {})[q.id]; })[0]; return "<div><dt>" + esc(q.ask) + "</dt><dd>" + (x ? esc(x.t) : "묻지 않음") + "</dd></div>"; }).join("") + "</dl>";
  }
  function viewDone(i) {
    var n = Y.done(C), next = nextIndex();
    document.body.classList.remove("in-call");
    app.innerHTML = banner() + '<header class="call-head"><h2>' + (n < 10 ? "쪽지 한 장이 장부에 붙었습니다" : "열 통을 모두 했습니다") + '</h2><p class="count"><b>' + n + "</b>통 했습니다" + (n < 10 ? ". " + (10 - n) + "통 남았습니다." : ".") + "</p></header>" + Y.tabs(n, i, C.owners) +
      '<p class="actions after-tear">' + (next >= 0 ? '<button type="button" class="go" data-i="' + next + '">' + esc(to(C.owners[next], next)) + " 이어서 걸기</button>" : "") + '<a class="btn to-note ' + (next >= 0 ? "ghost" : "neon") + '" href="' + link("/note/") + '">장부 보기</a></p>' +
      '<section class="sheetnow"><h2 class="sr">지금까지의 장부</h2>' + book(i) + '</section><p class="actions"><button type="button" class="ghost" id="back">명단으로</button></p>';
    var st = $(".stick", app), first = $(".book .cells", app); // 뜯은 쪽지의 아래 끝이 첫 질문의 그 점주 칸에 닿게 한다
    if (st && first) st.style.top = first.offsetTop + first.offsetHeight - 172 + "px";
    if (!still && navigator.vibrate) { try { navigator.vibrate(30); } catch (e) {} } // 뜯기는 느낌만 짧게
    focusOn(".call-head h2");
  }
  function startCall() {
    $(".call-title").hidden = false;
    $(".call-title").textContent = TRY ? "연습 통화" : "점주에게 전화하기";
    if (TRY && !C.owners.length) C.owners = blankOwners();
    viewList();
    window.addEventListener("popstate", function () { inside = false; if ($("#call-app .backs")) document.body.classList.remove("in-call"); viewList(); focusOn(".call-head h2"); });
    window.addEventListener("storage", function (ev) { // 다른 탭에서 같은 브랜드를 고쳤을 때
      if (ev.key && ev.key !== "yeoltong:" + (TRY ? "try:" : "case:") + slug) return;
      var mine = inside && C.owners[cur]; C = Y.getCase(slug, D.name, TRY);
      if (TRY && !C.owners.length) C.owners = blankOwners();
      if (mine && C.owners[cur]) C.owners[cur] = mine; else { inside = false; viewList(); }
    });
    var go = +query.get("go") - 1; // 첫 화면의 "이어서 걸기"는 그 점주의 통화 화면으로 바로 온다
    if (go >= 0 && C.owners[go]) { history.replaceState(null, "", link("/call/")); open(go); }
    app.addEventListener("click", function (ev) {
      if (ev.target.closest("#ask-list")) { Y.markAsked(slug, D.name); C = Y.getCase(slug, D.name); }
      var go = ev.target.closest("a.to-note");
      if (go && Y.blocked()) { ev.preventDefault(); enter(viewNote); window.scrollTo(0, 0); return; } // 저장이 막혀 있으면 화면을 옮기지 않고 여기서 결과를 그린다
      var t = ev.target.closest("button"); if (!t) return;
      var i = +t.dataset.i;
      if (t.classList.contains("go")) { open(i); return; }
      if (t.classList.contains("x")) { asking = i; gone = null; viewList(); $(".x-no", app).focus(); return; }
      if (t.classList.contains("x-no")) { asking = -1; viewList(); $('.x[data-i="' + i + '"]', app).focus(); return; }
      if (t.classList.contains("x-yes")) {
        gone = { i: i, o: C.owners.splice(i, 1)[0] }; asking = -1; save();
        note = ownerName(gone.o, i) + " 기록을 지웠습니다."; viewList(); $("#undo").focus(); return;
      }
      if (t.id === "undo") { C.owners.splice(gone.i, 0, gone.o); note = ownerName(gone.o, gone.i) + " 기록을 되돌렸습니다."; i = gone.i; gone = null; save(); viewList(); $('.go[data-i="' + i + '"]:not(.big)', app).focus(); return; }
      if (t.classList.contains("st")) { C.owners[cur].status = t.dataset.s; save(); note = STATUS[t.dataset.s] + "으로 적었습니다."; leave(); return; }
      if (t.classList.contains("ans")) {
        var o = C.owners[cur], at = step; o.answers[D.q[step].id] = t.dataset.v; save();
        $$(".ans", app).forEach(function (b) { b.setAttribute("aria-pressed", b === t); });
        setTimeout(function () { if (step === at && t.isConnected) viewCall(cur, step + 1); }, 280);
        return;
      }
      if (t.id === "back") leave();
      if (t.id === "begin" || t.id === "edit") viewCall(cur, 0);
      if (t.id === "prev") { if (!step && C.owners[cur].status === "done") viewGiven(cur); else viewCall(cur, step - 1); }
      if (t.id === "skip") viewCall(cur, step + 1);
      if (t.id === "finish") { var again = C.owners[cur].status === "done"; C.owners[cur].status = "done"; save(); if (again) viewGiven(cur); else viewDone(cur); }
      if (t.id === "ask-copy") { Y.markAsked(slug, D.name); C = Y.getCase(slug, D.name); Y.copy(D.request, $(".copied", t.parentNode)); }
      if (t.id === "restart") { C.owners = blankOwners(); save(); viewList(); }
      if (t.id === "got-today") gotList(Y.today());
      if (t.id === "got-other") { $("#got-pick").hidden = false; $("#got-date").focus(); }
      if (t.id === "paste-go") {
        nearForm = false;
        var got = window.YTPaste.parse($("#paste").value), left = got.missed;
        if (got.rows.length) { add(got.rows); adding = left.join("\n"); }
        else { note = "전화번호를 찾지 못했습니다. 상호와 번호가 함께 있는지 봐 주세요."; nearForm = true; }
        if (got.extra) note += " 한 가게에 번호가 둘이면 앞의 번호만 넣었습니다(" + got.extra + "개 뺌).";
        var full = C.owners.length >= 10; if (full) adding = "";
        if (left.length && got.rows.length) note += (full ? " 전화번호를 찾지 못한 " + left.length + "줄은 넣지 않았습니다: " : " 전화번호를 찾지 못한 " + left.length + "줄은 붙여 넣는 칸에 남겨 두었습니다: ") + left.slice(0, 3).map(function (x) { return "“" + x.slice(0, 30) + "”"; }).join(", ") + (left.length > 3 ? " 등" : "") + ".";
        viewList();
        var m = $(got.rows.length ? "#list-msg" : "#add-msg"); if (m) { m.tabIndex = -1; m.focus({ preventScroll: true }); m.scrollIntoView({ block: "center" }); }
      }
    });
    app.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var f = ev.target, name = f.elements.name.value.trim(), phone = f.elements.phone.value.trim();
      if (!name && !phone) { $("#add-msg").textContent = "상호나 전화번호를 적어 주세요."; return; }
      if (phone && !okPhone(phone = phone.normalize("NFKC"))) { $("#add-msg").textContent = "전화번호를 다시 봐 주세요. 지역번호부터 적어야 합니다."; f.elements.phone.focus(); return; }
      add([{ name: name, phone: phone ? pretty(phone) : "" }]); nearForm = true; viewList();
      var i = $("#one input"); if (i) i.focus();
    });
    app.addEventListener("change", function (ev) { if (ev.target.id === "got-date" && /^20\d\d-/.test(ev.target.value)) gotList(ev.target.value); });
    app.addEventListener("input", function (ev) { if (ev.target.id === "memo") { C.owners[cur].memo = ev.target.value; save(); } if (ev.target.id === "paste") adding = ev.target.value; });
  }

  // ══ 결과 화면
  function tally(q) {
    var got = C.owners.filter(function (o) { return o.status === "done" && o.answers && o.answers[q.id]; }).map(function (o) { return o.answers[q.id]; });
    var real = got.filter(function (v) { return v !== "skip"; }), flags = q.opts.filter(function (x) { return x.f; }).map(function (x) { return x.v; });
    return { counts: q.opts.map(function (x) { return got.filter(function (v) { return v === x.v; }).length; }), n: real.length, k: real.filter(function (v) { return flags.indexOf(v) >= 0; }).length };
  }
  function backs() { // 되물을 말 세 가지: 되물을 까닭이 되는 답의 비율 × 무게. 모자라면 신고 숫자로 만든 말
    var all = D.q.map(function (q, i) { var t = tally(q); return { q: q, t: t, i: i, s: t.k ? (t.k / t.n) * q.w : 0 }; });
    var hit = all.filter(function (x) { return x.s > 0; }).sort(function (a, b) { return b.s - a.s || a.i - b.i; }).slice(0, 3).map(function (x) { return { id: x.q.id, from: "점주 답", text: x.t.n === 1 ? x.q.back.replace("답한 점주 {n}명 중 {k}명이", "통화한 점주가").replace("답한 점주 {n}명 중 {k}명은", "통화한 점주는") : x.q.back.replace("{n}", x.t.n).replace("{k}", x.t.k) }; });
    var used = all.filter(function (x) { return x.s > 0; }).map(function (x) { return x.q.id; });
    all.filter(function (x) { return used.indexOf(x.q.id) < 0; }).sort(function (a, b) { return b.q.w - a.q.w || a.i - b.i; }).forEach(function (x) { if (hit.length < 3) hit.push({ id: x.q.id, from: "신고 숫자", text: x.q.none }); });
    return hit;
  }
  // 장부. 질문마다 열 칸이고 세로로 같은 자리는 같은 점주다. fresh: 방금 붙은 점주
  function kind(o, q) { // back 되물을 답, other 그 밖의 답, none 답하지 않음, "" 아직 안 건 전화
    if (!o || o.status !== "done") return o && o.status === "refused" ? "none" : "";
    var v = (o.answers || {})[q.id], x = q.opts.filter(function (y) { return y.v === v; })[0];
    return !x || v === "skip" ? "none" : x.f ? "back" : "other";
  }
  var DOT = { back: "●", other: "○", none: "–", "": "" };
  function cells(kinds, fresh, cls) { return '<ol class="cells ' + cls + '" aria-hidden="true">' + kinds.map(function (k, i) { return '<li class="' + k + (i === fresh ? " new" : "") + '">' + DOT[k] + "</li>"; }).join("") + "</ol>"; }
  // AI가 한 말 한 줄: 문장, AI 이름, 측정 주, GenRank 링크. 그 질문의 이야기를 한 문장이 없으면 없다고 적는다
  function aiSaid(a, cls) { return '<figure class="ai-said ' + (cls || "") + '"><blockquote><p>' + esc(a.text) + "</p></blockquote><figcaption>" + esc(a.model) + " · 측정 주 " + esc(a.week) + ' · <a href="' + esc(a.gr) + '">GenRank에서 보기</a></figcaption></figure>'; }
  function aiRow(q) { return q.ai ? aiSaid(q.ai) : '<p class="ai-none">' + esc(q.ai_note) + "</p>"; }
  function ratio(ai, n) { return '<span class="ratio">AI ' + (ai ? 1 : 0) + " : 점주 " + n + "</span>"; }
  function lead(n) { // 쪽지 열 장 위의 한 줄: 이 브랜드를 두고 AI가 한 말
    var q = D.q.filter(function (x) { return x.ai; })[0];
    return '<div class="lead-ai"><p class="claim-head">AI가 한 말 ' + ratio(q, n) + "</p>" + (q ? aiSaid(q.ai) : '<p class="ai-none">이 브랜드를 따로 설명한 AI 문장은 찾지 못했습니다. <a href="' + esc(D.gr) + '">GenRank에서 보기</a></p>') + '<p class="src">' + esc(D.now) + "</p></div>";
  }
  function answersLine(q) { // "넘겨받았음 3 · 처음부터 했음 2 · 답 안 함 1". 되물을 답부터
    var t = tally(q), left = C.owners.filter(function (o) { return kind(o, q) === "none"; }).length;
    var a = q.opts.map(function (x, i) { return { t: x.t, f: x.f, n: x.v === "skip" ? 0 : t.counts[i] }; }).filter(function (x) { return x.n; }).sort(function (x, y) { return y.f - x.f; });
    return a.map(function (x) { return (x.f ? "<mark>" : "") + esc(x.t) + " " + x.n + (x.f ? "</mark>" : ""); }).concat(left ? ["답 안 함 " + left] : []).join(" · ") || "아직 답이 없습니다";
  }
  function book(fresh) {
    var ten = Array.from({ length: 10 }, function (x, i) { return C.owners[i]; });
    return '<div class="bookwrap">' + (fresh >= 0 ? '<span class="stick" aria-hidden="true" style="--at:' + fresh + '">' + esc(ownerName(C.owners[fresh], fresh)) + "</span>" : "") +
      '<ol class="cells heads no-print" aria-hidden="true">' + ten.map(function (o, i) { return "<li>" + (i + 1) + "</li>"; }).join("") + '</ol><ol class="book">' + D.q.map(function (q) {
        var ks = ten.map(function (o) { return kind(o, q); }), t = tally(q), split = t.n >= 3 && Math.min(t.k, t.n - t.k) >= t.n * 0.35, order = ["back", "other", "none", ""];
        var sorted = ks.slice().sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); }); // 인쇄에는 답 종류대로 다시 세워 어느 점주의 답인지 알 수 없게 한다
        return "<li>" + aiRow(q) + "<h3>" + esc(q.short) + " " + ratio(q.ai, t.n) + (split ? ' <span class="split-mark">답이 엇갈립니다</span>' : "") + "</h3>" + cells(ks, fresh, "no-print") + cells(sorted, -1, "paper-only") + '<p class="sum">' + answersLine(q) + '</p><p class="beside">신고 자료: ' + esc(q.fact) + "</p></li>";
      }).join("") + "</ol></div>";
  }
  function plainText() {
    var n = Y.done(C), out = ["[" + D.name + "] 점주 " + n + "명의 답" + (TRY ? " (연습)" : ""), ""];
    if (TRY) out.unshift("※ " + NOTREAL, "");
    if (n && n < 3) out.push("통화한 점주가 " + n + "명뿐이라 누구의 답인지 짐작될 수 있습니다.", "");
    out.push("GenRank " + D.now, "본사가 신고한 숫자: " + D.facts + " (" + D.basis + ")", "", "AI가 한 말과 점주 답(이름과 번호는 뺐고, 어느 점주의 답인지는 적지 않음)");
    D.q.forEach(function (q) { var t = tally(q), a = q.opts.map(function (x, i) { return t.counts[i] ? x.t + " " + t.counts[i] : ""; }).filter(Boolean); if (q.ai) out.push("- AI가 한 말: “" + q.ai.text + "” (" + q.ai.model + ", 측정 주 " + q.ai.week + ")"); if (a.length) out.push((q.ai ? "  " : "- ") + q.ask + " " + a.join(", ")); else if (q.ai) out.push("  " + q.ask + " 아직 답이 없음"); });
    out.push("", TRY ? "본사에 되물을 말(연습 답으로 만든 것이라 실제로 쓰지 마세요)" : "본사에 되물을 말");
    backs().forEach(function (b, i) { out.push((i + 1) + ". " + b.text); });
    out.push("", "출처: GenRank.com(AI 답) " + D.gr + ", 공정거래위원회 가맹정보");
    return out.join("\n");
  }
  function viewNote() {
    var n = Y.done(C), few = n > 0 && n < 3, next = nextIndex(), others = Y.allCases().filter(function (c) { return c.slug !== slug; });
    var tail = C.owners.filter(function (o) { return o.status === "noanswer"; }).length, no = C.owners.filter(function (o) { return o.status === "refused"; }).length;
    var title = n ? D.name + " 점주 " + n + "명의 답" : D.name + " 장부";
    if (!onCall) $("h1", root).textContent = title;
    document.body.classList.remove("in-call");
    app.innerHTML = banner() + (onCall ? '<p class="actions no-print"><button type="button" class="ghost" id="back">명단으로</button></p>' : "") + '<header class="call-head">' + (onCall ? "<h2>" + esc(title) + "</h2>" : "") + '<p class="count"><b>' + n + "</b>통 했습니다" + (n < 10 ? ". " + (10 - n) + "통 남았습니다" : "") + (tail ? " · 안 받음 " + tail : "") + (no ? " · 거절 " + no : "") + "</p></header>" +
      (n ? "" : '<div class="empty no-print"><p><b>아직 마친 통화가 없습니다.</b> AI가 한 말은 채워져 있고, 한 통을 마칠 때마다 그 아래에 점주 답이 한 칸씩 붙습니다.</p></div>') +
      '<section class="sheetnow"><h2 class="sr">열 통 장부</h2>' + '<p class="now-line">' + esc(D.now) + ' · <a href="' + esc(D.gr) + '">GenRank에서 보기</a></p>' + book(-1) +
      '<p class="keys"><span><i class="back">●</i>되물을 답</span><span><i>○</i>그 밖의 답</span><span><i class="none">–</i>답 안 함</span></p><p class="src">' + esc(D.basis) + '. <span class="no-print">세로로 같은 자리는 같은 점주입니다.</span></p>' +
      (next >= 0 ? '<p class="actions no-print"><a class="btn big" href="' + link("/call/") + "&go=" + (next + 1) + '">' + esc(to(C.owners[next], next)) + (n ? " 이어서 걸기" : TRY ? " 걸어 보기" : " 전화하기") + "</a></p>" : C.owners.length < 10 ? '<p class="actions no-print"><a class="btn big" href="' + link("/call/") + '">' + (C.owners.length ? "점주 번호 더 적기" : "번호 열 개부터 받기") + "</a></p>" : "") + "</section>" +
      '<section class="backs"><h2>본사에 되물을 세 가지</h2>' + (few ? "<p>아직 " + n + "통입니다. 통화가 늘면 말이 바뀔 수 있습니다.</p>" : "") + "<ol>" + backs().map(function (b) { return "<li><p>" + esc(b.text) + '</p><small>' + (b.from === "점주 답" ? (TRY ? "연습 답에서 나온 말. 실제 점주 답이 아님" : "점주 답에서 나온 말") : "점주 답이 모자라 신고 숫자로 만든 말") + '</small><span class="write" aria-hidden="true"></span></li>'; }).join("") + '</ol><p class="actions no-print"><button type="button" id="share">가족에게 장부 보내기</button><button type="button" class="ghost" id="copy">글로 복사</button><button type="button" class="ghost" data-print="note">장부 인쇄</button><span class="copied" role="status"></span></p><p class="src no-print">상호, 번호, 메모는 보내거나 인쇄하는 것에 들어가지 않습니다. 칸의 순서도 바꿔서 어느 점주의 답인지 알 수 없습니다.' + (few ? " <b>다만 답한 사람이 적어 누구인지 짐작될 수 있습니다.</b>" : "") + "</p></section>";
    $("#note-more") ? $("#note-more").innerHTML = more(n, others) : app.insertAdjacentHTML("beforeend", more(n, others));
    $("#copy").addEventListener("click", function () { Y.copy(plainText(), $(".backs .copied")); });
    $("#share").addEventListener("click", function () { // 공유 시트가 없거나 열리지 않으면 복사로 넘어간다. 사용자가 닫은 것은 그대로 둔다
      var fall = function () { Y.copy(plainText(), $(".backs .copied"), "공유 창을 열지 못해 글로 복사했습니다. 문자나 메신저에 붙여 넣으세요."); };
      if (!navigator.share) { fall(); return; }
      navigator.share({ title: D.name + " 점주 " + n + "명의 답", text: plainText() }).catch(function (e) { if (!e || e.name !== "AbortError") fall(); });
    });
    var drop = $("#drop"); if (drop) drop.addEventListener("click", function () {
      if (drop.dataset.sure) { Y.store.del("case:" + slug); location.href = BASE + "/note/"; return; }
      drop.dataset.sure = "1"; drop.textContent = "번호와 답이 사라집니다. 한 번 더 누르면 지웁니다";
    });
    var days = $("#note-days");
    if (days) { days.hidden = TRY; if (!TRY) Y.bindDates($("#dates"), slug, D.name); }
  }
  function more(n, others) { // 날짜 칸 아래에 놓는 것: 점주별 메모와 답, 지우기, 다른 장부
    return (n ? '<section class="memos no-print"><h2>점주별 메모와 답</h2>' + C.owners.map(function (o, i) { return o.status ? "<details><summary>" + esc(ownerName(o, i)) + " · " + STATUS[o.status] + "</summary>" + (o.memo ? '<p class="memo-text">' + esc(o.memo) + "</p>" : "") + (o.status === "done" ? answersOf(o) : "") + "</details>" : ""; }).join("") + "</section>" : "") +
      '<p class="actions no-print"><a class="btn ghost" href="' + link("/call/") + '">통화 화면으로</a>' + (TRY ? '<a class="btn" href="' + BASE + "/call/?b=" + encodeURIComponent(slug) + '">이제 진짜 점주에게 전화하기</a>' : '<button type="button" class="ghost" id="drop">이 브랜드 기록 지우기</button>') + "</p>" +
      (others.length ? '<section class="no-print"><h2>다른 장부</h2>' + caseLinks(others) + "</section>" : "");
  }
  function caseLinks(cs) { return '<ul class="linklist one">' + cs.map(function (c) { return '<li><a href="' + link("/note/", c.slug) + '">' + esc(c.name) + "</a> <i>열 통 중 " + Y.done(c) + "통</i></li>"; }).join("") + "</ul>"; }

  // ══ 시작
  function choose() {
    var cs = Y.allCases();
    app.innerHTML = '<div class="empty"><p><b>' + (cs.length ? "어느 브랜드를 볼까요?" : "아직 시작한 통화가 없습니다.") + "</b>" + (cs.length ? "" : " 브랜드를 고르면 점주에게 물을 말이 나옵니다. 번호를 아직 받지 못했어도 연습 통화로 끝까지 해 볼 수 있습니다.") + "</p>" + (cs.length ? caseLinks(cs) : "") + '<p class="actions"><a class="btn" href="' + BASE + '/#finder">브랜드 찾기</a><a class="btn ghost" href="' + BASE + '/list/">번호 열 개 받는 법</a></p></div>' + (cs.length ? "" : blank || Y.tabs(0));
  }
  function start() {
    Y.say(app, "loading");
    Y.loadJSON(dir + encodeURIComponent(slug) + ".json", function () { Y.say(app, "slow"); }).then(function (d) {
      D = d; C = Y.getCase(slug, d.name, TRY); C.name = d.name;
      if (onCall) startCall(); else viewNote();
    }).catch(function (e) { if (e && e.message === "404") Y.say(app, "gone"); else Y.say(app, "fail", start); });
  }
  if (slug) start();
  else if (root.id === "note" && Y.allCases().length === 1) { slug = Y.allCases()[0].slug; start(); }
  else choose();
})();
