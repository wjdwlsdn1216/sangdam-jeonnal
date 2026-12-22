// 열 통: 붙여 넣은 명단에서 상호와 전화번호를 읽는다. 화면을 건드리지 않아 따로 시험할 수 있다(tests/test_paste.py).
window.YTPaste = (function () {
  "use strict";
  function digits(s) { return String(s).replace(/\D/g, ""); }
  function pretty(p) {
    var d = digits(p);
    if (/^02/.test(d)) return d.replace(/^(02)(\d{3,4})(\d{4})$/, "$1-$2-$3");
    if (/^1\d{7}$/.test(d)) return d.slice(0, 4) + "-" + d.slice(4);
    return d.replace(/^(050\d|\d{3})(\d{3,4})(\d{4})$/, "$1-$2-$3");
  }
  function okPhone(p) { var d = digits(p); return /^02\d{7,8}$/.test(d) || /^0[1-9]\d{8,9}$/.test(d) && !/^02/.test(d) || /^050\d{8,9}$/.test(d) || /^1[5-9]\d{6}$/.test(d); }
  // 전각 숫자, 여러 모양의 줄표, 동그라미 번호를 보통 글자로 바꾼다
  function plain(line) {
    line = line.replace(/[\u2460-\u2473]/g, " ").replace(/[\u2010-\u2015\u2212\uFE63\uFF0D\u301C\uFF5E~]/g, "-");
    return line.normalize ? line.normalize("NFKC") : line;
  }
  // 따옴표로 묶은 CSV 칸은 안의 쉼표를 띄어쓰기로 바꾸고 따옴표를 뗀다
  function csv(line) { return line.replace(/"((?:[^"]|"")*)"/g, function (m, x) { return x.replace(/""/g, "").replace(/,/g, " "); }); }
  var LABEL = /^\s*(?:상호명?|가맹점\s*(?:명|상호)?|점포명?|매장명?|이름|주소|소재지|대표\s*(?:번호|전화)|전화\s*번호|전화|연락처|휴대\s*(?:폰|전화)|핸드폰|사무실|번호|tel|hp|h\.p|mobile|fax|t|m)\s*[:.]?\s*$|^\s*(?:상호명?|가맹점\s*(?:명|상호)|점포명|매장명|이름|주소|소재지)\s*[:\s]\s*/i;
  var REGION = "서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|충청|전북|전남|전라|경북|경남|경상|제주";
  var ADDRESS = new RegExp("^(?:" + REGION + ")(?:특별|광역|시|도|북도|남도|특별자치)*[시도]?(?:\\s|$)|[가-힣]+(?:구|군|읍|면|동|로|길)\\s*\\d");
  var HEADER = /^(?:연번|번호|순번|no\.?)?[\s,\t|\/]*(?:상호|가맹점명|점포명|매장명)[\s,\t|\/]+.*(?:번호|전화|연락처|주소|소재지)|현황|명단|목록/i;
  function noNumber(s) { return s.replace(/^\s*[(\[]?\d{1,2}(?:[)\].:]\s*|\s*[\t,|]\s*|\s+)(?=\D)/, ""); }
  function fields(s) { // 줄에서 번호를 뺀 나머지를 칸으로 나눈다
    return s.split(/\t|,|\/|\||;|\s{2,}/).map(function (x) {
      return noNumber(x).replace(LABEL, "").replace(/^[\s(:.\-·]+|[\s(:.\-·]+$/g, "");
    }).filter(function (x) { return /[가-힣A-Za-z]/.test(x) && !LABEL.test(x); });
  }
  function nameOf(s) {
    var cut = new RegExp("\\s(?:" + REGION + ")(?:특별|광역|시|도|\\s|$).*"); // "강남점 서울 강남구 …"에서 주소를 뗀다
    var f = fields(noNumber(s)).map(function (x) { return x.replace(cut, "").trim(); }).filter(function (x) { return !ADDRESS.test(x); });
    return (f[0] || "").slice(0, 30);
  }
  var PHONE = /(^|\D)((?:\+?82[\-\s.]?\(?0?\)?\d{1,2}\)?|\(?0\d{1,3}\)?)[\s.\-]*\d{3,4}[\s.\-]*\d{4}|1[5-9]\d{2}[\s.\-]*\d{4})(?!\d)/g;
  // 돌려주는 값: rows 읽은 점주, missed 못 읽은 줄, extra 같은 가게에 번호가 둘이라 뺀 수
  function parse(text) {
    var rows = [], missed = [], wait = [], extra = 0;
    function drop() { missed = missed.concat(wait); wait = []; }
    String(text).split(/\r?\n/).forEach(function (raw) {
      if (!raw.trim()) { drop(); return; }
      var line = csv(plain(raw)), hits = [], parts = [], m, from = 0;
      PHONE.lastIndex = 0;
      while ((m = PHONE.exec(line))) {
        var start = m.index + m[1].length, phone = m[2].replace(/^\+?82[\-\s.]?\(?0?\)?/, "0");
        if (okPhone(phone)) { hits.push(pretty(phone)); parts.push(line.slice(from, start)); from = start + m[2].length; }
      }
      if (!hits.length) { if (!HEADER.test(line.trim())) wait.push(raw.trim()); return; }
      parts.push(line.slice(from));
      var lead = parts.map(nameOf), shift = lead[0] ? 0 : 1; // 번호가 앞에 있고 상호가 뒤에 있는 줄
      hits.forEach(function (phone, i) {
        var name = lead[i + shift] || "";
        if (i && !name) { extra++; return; }
        if (!name && wait.length) { // 상호, 주소, 번호를 줄마다 따로 적은 꼴
          var names = wait.map(function (w) { return nameOf(csv(plain(w))); }).filter(Boolean);
          name = names[names.length - 1] || ""; wait = [];
        }
        rows.push({ name: name, phone: phone });
      });
      drop();
    });
    drop();
    return { rows: rows, missed: missed, extra: extra };
  }
  return { parse: parse, pretty: pretty, okPhone: okPhone };
})();
