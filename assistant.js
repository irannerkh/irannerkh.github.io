/*!
 * دستیار هوشمند ایران نرخ — ویجت چت و تحلیل سبد
 * استفاده: قبل از </body> در صفحات سایت:
 *   <script>window.IranNerkhAssistant={endpoint:"https://YOUR-WORKER.workers.dev"};</script>
 *   <script src="/assistant.js" defer></script>
 */
(function () {
  "use strict";
  var C = Object.assign(
    {
      endpoint: "",
      title: "دستیار ایران نرخ",
      // اختیاری: تابعی که متن قیمت‌های لحظه‌ای سایت را برگرداند تا هوش مصنوعی ببیند
      // مثال: getContext: function(){ return "دلار: 98000 تومان | طلا ۱۸: 5200000 تومان"; }
      getContext: null,
    },
    window.IranNerkhAssistant || {}
  );

  // فقط برای حالت provider:"pollinations" (بدون سرور) استفاده می‌شود
  var SYSTEM =
    "تو «دستیار ایران نرخ» هستی؛ دستیار فارسی‌زبان سایت قیمت طلا، سکه، دلار، تتر و ارز دیجیتال. " +
    "فارسی، ساده و کوتاه جواب بده و فقط درباره بازار مالی، طلا، ارز و سرمایه‌گذاری صحبت کن. " +
    "قیمت لحظه‌ای نساز؛ اگر در زمینه بازار نبود بگو از صفحه اصلی سایت ببیند. " +
    "تحلیل سبد را با این ساختار بده: **جمع‌بندی** (مناسب/نیازمند تغییر/پرریسک)، **نقاط قوت**، **نقاط ضعف و ریسک‌ها** " +
    "(تمرکز روی یک دارایی، نوسان، نقدشوندگی، ناهمخوانی با ریسک‌پذیری و افق زمانی)، **پیشنهاد تغییر** با بازه درصدی. " +
    "سود تضمینی یا پیش‌بینی قطعی نده و در پایان بگو توصیه آموزشی است و برای تصمیم نهایی با مشاور مجاز مشورت شود.";

  var ASSETS = [
    "طلای ۱۸ عیار (آب‌شده)",
    "سکه امامی",
    "نیم‌سکه",
    "ربع‌سکه",
    "دلار",
    "تتر (USDT)",
    "بیت‌کوین",
    "اتریوم",
    "سایر ارزهای دیجیتال",
    "سهام",
    "صندوق طلا",
    "صندوق درآمد ثابت",
    "سپرده بانکی / نقد",
    "ملک",
    "نقره",
    "سایر",
  ];

  var css =
    ".inx-b{position:fixed;bottom:18px;left:18px;z-index:99998;width:58px;height:58px;border-radius:50%;border:0;cursor:pointer;background:linear-gradient(135deg,#f5c542,#b8860b);color:#111;font-size:26px;box-shadow:0 6px 24px rgba(0,0,0,.5)}" +
    ".inx-p{position:fixed;bottom:88px;left:18px;z-index:99999;width:min(380px,calc(100vw - 24px));height:min(560px,calc(100vh - 110px));display:none;flex-direction:column;background:#0B0B0E;color:#eee;border:1px solid #2a2a33;border-radius:16px;overflow:hidden;font:14px/1.7 Tahoma,Vazirmatn,sans-serif;direction:rtl;box-shadow:0 10px 40px rgba(0,0,0,.6)}" +
    ".inx-p.o{display:flex}" +
    ".inx-h{display:flex;align-items:center;justify-content:space-between;padding:10px 14px;background:#15151b;border-bottom:1px solid #2a2a33;font-weight:bold;color:#f5c542}" +
    ".inx-h button{background:none;border:0;color:#aaa;font-size:20px;cursor:pointer}" +
    ".inx-m{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px}" +
    ".inx-g{max-width:88%;padding:8px 12px;border-radius:12px;white-space:pre-wrap;word-wrap:break-word}" +
    ".inx-g.u{align-self:flex-start;background:#f5c542;color:#111}" +
    ".inx-g.a{align-self:flex-end;background:#1d1d26}" +
    ".inx-g.s{align-self:center;background:none;color:#888;font-size:12px}" +
    ".inx-q{display:flex;gap:6px;flex-wrap:wrap;padding:0 12px 8px}" +
    ".inx-q button,.inx-f button.s{background:#1d1d26;color:#f5c542;border:1px solid #3a3a46;border-radius:16px;padding:4px 10px;cursor:pointer;font:inherit;font-size:12px}" +
    ".inx-i{display:flex;gap:6px;padding:10px;border-top:1px solid #2a2a33;background:#15151b}" +
    ".inx-i input{flex:1;background:#0B0B0E;color:#eee;border:1px solid #3a3a46;border-radius:10px;padding:8px;font:inherit}" +
    ".inx-i button{background:#f5c542;border:0;border-radius:10px;padding:0 14px;font:inherit;font-weight:bold;cursor:pointer}" +
    ".inx-f{display:none;flex-direction:column;gap:6px;padding:12px;overflow-y:auto;flex:1}" +
    ".inx-f.o{display:flex}.inx-c.h{display:none}" +
    ".inx-c{display:flex;flex-direction:column;flex:1;min-height:0}" +
    ".inx-r{display:flex;gap:6px}.inx-r select,.inx-r input,.inx-f select{background:#0B0B0E;color:#eee;border:1px solid #3a3a46;border-radius:8px;padding:6px;font:inherit;min-width:0}" +
    ".inx-r select{flex:1.3}.inx-r input{flex:1}" +
    ".inx-f label{font-size:12px;color:#aaa}" +
    ".inx-go{background:#f5c542;color:#111;border:0;border-radius:10px;padding:9px;font:inherit;font-weight:bold;cursor:pointer;margin-top:6px}" +
    ".inx-d{font-size:11px;color:#777;padding:6px 12px;text-align:center;border-top:1px solid #2a2a33}";

  var st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);

  function el(tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = txt;
    return e;
  }

  var btn = el("button", "inx-b", "💬");
  btn.setAttribute("aria-label", C.title);
  var panel = el("div", "inx-p");

  var head = el("div", "inx-h");
  head.appendChild(el("span", "", C.title));
  var close = el("button", "", "×");
  head.appendChild(close);

  var chat = el("div", "inx-c");
  var msgs = el("div", "inx-m");
  var quick = el("div", "inx-q");
  var inputRow = el("form", "inx-i");
  var inp = el("input");
  inp.placeholder = "سوالتان را بنویسید…";
  inp.maxLength = 1000;
  var send = el("button", "", "ارسال");
  send.type = "submit";
  inputRow.appendChild(inp);
  inputRow.appendChild(send);
  chat.appendChild(msgs);
  chat.appendChild(quick);
  chat.appendChild(inputRow);

  // ---------- فرم سبد ----------
  var form = el("div", "inx-f");
  form.appendChild(el("label", "", "دارایی‌های خود را با ارزش تقریبی (تومان) وارد کنید:"));
  var rows = el("div");
  rows.style.cssText = "display:flex;flex-direction:column;gap:6px";
  form.appendChild(rows);

  function addRow() {
    var r = el("div", "inx-r");
    var s = el("select");
    ASSETS.forEach(function (a) {
      var o = el("option", "", a);
      o.value = a;
      s.appendChild(o);
    });
    var v = el("input");
    v.type = "number";
    v.min = "0";
    v.placeholder = "ارزش (تومان)";
    v.inputMode = "numeric";
    var x = el("button", "s", "✕");
    x.type = "button";
    x.style.cssText = "background:none;border:0;color:#888;cursor:pointer";
    x.onclick = function () {
      if (rows.children.length > 1) rows.removeChild(r);
    };
    r.appendChild(s);
    r.appendChild(v);
    r.appendChild(x);
    rows.appendChild(r);
  }
  addRow();
  addRow();

  var add = el("button", "s", "+ افزودن دارایی");
  add.type = "button";
  add.onclick = addRow;
  add.style.alignSelf = "flex-start";
  form.appendChild(add);

  function sel(label, opts) {
    var w = el("div");
    w.appendChild(el("label", "", label));
    var s = el("select");
    s.style.width = "100%";
    opts.forEach(function (o) {
      var op = el("option", "", o);
      op.value = o;
      s.appendChild(op);
    });
    w.appendChild(s);
    form.appendChild(w);
    return s;
  }
  var risk = sel("ریسک‌پذیری شما", ["کم (حفظ سرمایه)", "متوسط", "زیاد"]);
  risk.selectedIndex = 1;
  var horizon = sel("افق زمانی", ["کمتر از ۶ ماه", "۶ ماه تا ۲ سال", "بیش از ۲ سال"]);
  horizon.selectedIndex = 1;

  var go = el("button", "inx-go", "تحلیل سبد من");
  go.type = "button";
  form.appendChild(go);
  var back = el("button", "s", "← بازگشت به گفتگو");
  back.type = "button";
  back.style.alignSelf = "center";
  form.appendChild(back);

  var disc = el(
    "div",
    "inx-d",
    "این دستیار آموزشی است و توصیه سرمایه‌گذاری شخصی یا تضمین سود نیست."
  );

  panel.appendChild(head);
  panel.appendChild(chat);
  panel.appendChild(form);
  panel.appendChild(disc);
  document.body.appendChild(btn);
  document.body.appendChild(panel);

  // ---------- منطق ----------
  var history = [];
  var busy = false;

  function bubble(role, text) {
    var b = el("div", "inx-g " + role);
    // متن ساده + **بولد** بدون innerHTML
    String(text)
      .split(/(\*\*[^*]+\*\*)/g)
      .forEach(function (p) {
        if (/^\*\*[^*]+\*\*$/.test(p)) {
          var s = el("strong", "", p.slice(2, -2));
          b.appendChild(s);
        } else if (p) b.appendChild(document.createTextNode(p));
      });
    msgs.appendChild(b);
    msgs.scrollTop = msgs.scrollHeight;
    return b;
  }

  function ask(text, shown) {
    if (busy) return;
    if (!C.endpoint && C.provider !== "pollinations") {
      bubble("s", "آدرس سرور دستیار تنظیم نشده است.");
      return;
    }
    busy = true;
    bubble("u", shown || text);
    history.push({ role: "user", content: text });
    var wait = bubble("a", "در حال فکر کردن…");
    var ctx = "";
    try {
      ctx = C.getContext ? String(C.getContext() || "") : "";
    } catch (e) {}
    var direct = C.provider === "pollinations";
    var req = direct
      ? fetch("https://text.pollinations.ai/openai", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            model: "openai",
            messages: [{ role: "system", content: SYSTEM + (ctx ? "\n\nزمینه بازار:\n" + ctx : "") }].concat(history.slice(-10)),
          }),
        }).then(function (r) {
          return r.json().then(function (j) {
            if (!r.ok) throw new Error("سرویس رایگان شلوغ است");
            var t = j && j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content;
            if (!t) throw new Error("پاسخی دریافت نشد");
            return { reply: String(t).trim() };
          });
        })
      : fetch(C.endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ messages: history.slice(-10), context: ctx.slice(0, 1500) }),
        }).then(function (r) {
          return r.json().then(function (j) {
            if (!r.ok) throw new Error(j.error || "خطا");
            return j;
          });
        });
    req
      .then(function (j) {
        wait.remove();
        bubble("a", j.reply);
        history.push({ role: "assistant", content: j.reply });
      })
      .catch(function (e) {
        wait.remove();
        history.pop();
        bubble("s", "خطا: " + (e.message || "ارتباط برقرار نشد") + " — دوباره تلاش کنید.");
      })
      .then(function () {
        busy = false;
      });
  }

  inputRow.onsubmit = function (e) {
    e.preventDefault();
    var t = inp.value.trim();
    if (!t) return;
    inp.value = "";
    ask(t);
  };

  [
    ["📊 تحلیل سبد من", "portfolio"],
    ["طلا بخرم یا دلار؟", "طلا بخرم یا دلار؟ مزیت و ریسک هر کدام چیست؟"],
    ["تنوع‌بخشی یعنی چی؟", "تنوع‌بخشی سبد یعنی چه و چطور انجام می‌شود؟"],
  ].forEach(function (q) {
    var b = el("button", "", q[0]);
    b.type = "button";
    b.onclick = function () {
      if (q[1] === "portfolio") showForm(true);
      else ask(q[1]);
    };
    quick.appendChild(b);
  });

  function showForm(on) {
    form.classList.toggle("o", on);
    chat.classList.toggle("h", on);
  }
  back.onclick = function () {
    showForm(false);
  };

  go.onclick = function () {
    var items = [];
    var total = 0;
    Array.prototype.forEach.call(rows.children, function (r) {
      var v = parseFloat(r.children[1].value);
      if (v > 0) {
        items.push({ a: r.children[0].value, v: v });
        total += v;
      }
    });
    if (!items.length) {
      alert("حداقل یک دارایی با ارزش بیشتر از صفر وارد کنید.");
      return;
    }
    var lines = items.map(function (i) {
      return "- " + i.a + ": " + Math.round(i.v).toLocaleString("fa-IR") + " تومان (" + ((i.v / total) * 100).toFixed(1) + "٪)";
    });
    var text =
      "سبد من:\n" + lines.join("\n") +
      "\nجمع کل: " + Math.round(total).toLocaleString("fa-IR") + " تومان" +
      "\nریسک‌پذیری: " + risk.value +
      "\nافق زمانی: " + horizon.value +
      "\n\nلطفاً سبدم را تحلیل کن: آیا مناسب است یا باید تغییراتی بدهم؟";
    showForm(false);
    quick.style.display = "none";
    ask(text, "تحلیل سبد من (" + items.length + " دارایی، جمع " + Math.round(total).toLocaleString("fa-IR") + " تومان)");
  };

  function toggle(on) {
    panel.classList.toggle("o", on);
    if (on && !msgs.children.length)
      bubble("a", "سلام 👋 من دستیار ایران نرخ هستم. درباره طلا، سکه، دلار، تتر و ارز دیجیتال بپرسید یا سبدتان را برای تحلیل وارد کنید.");
  }
  btn.onclick = function () {
    toggle(!panel.classList.contains("o"));
  };
  close.onclick = function () {
    toggle(false);
  };
})();
