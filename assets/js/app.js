/* PerkAtlas · 优惠星图 — 页面交互
   1. 顶栏抽屉（手机）
   2. 首页检索台：关键词 / 分类 / 排序 / 只看免费，实时过滤并播报结果数
   3. 条目行展开（模板延迟挂载，aria-expanded / aria-controls）
   4. 全库搜索弹层（按需读取 /data/search-index.<lang>.json）
   5. 投稿弹层（拼 GitHub Issue 链接）
   6. 回到顶部
   所有状态都落在 aria 属性上，键盘与读屏用户走同一套逻辑。 */
(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;
  var LANG = root.getAttribute("data-lang") === "en" ? "en" : "zh";
  var reduce = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };

  function $(sel, ctx) { return (ctx || doc).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || doc).querySelectorAll(sel)); }
  function txt(el, value) { if (el) el.textContent = String(value); }
  function attr(el, name) { return el ? (el.getAttribute(name) || "") : ""; }
  function scrollBehavior() { return reduce.matches ? "auto" : "smooth"; }

  /* ------------------------------------------------------------ 顶栏抽屉 */
  (function drawer() {
    var btn = $("#pa-burger");
    var panel = $("#pa-drawer");
    if (!btn || !panel) return;
    function setOpen(open) {
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      panel.classList.toggle("is-open", open);
    }
    btn.addEventListener("click", function () {
      setOpen(btn.getAttribute("aria-expanded") !== "true");
    });
    panel.addEventListener("click", function (ev) {
      if (ev.target.closest("a")) setOpen(false);
    });
    doc.addEventListener("keydown", function (ev) {
      if ((ev.key === "Escape" || ev.keyCode === 27) && btn.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        btn.focus();
      }
    });
  })();

  /* ------------------------------------------------------------ 首页检索台 */
  (function console_() {
    var bar = $("[data-pa-console]");
    if (!bar) return;
    var q = $("[data-pa-q]", bar);
    var status = $("[data-pa-status]", bar);
    var empty = $("[data-pa-empty]");
    var sortSel = $("#pa-sort");
    var free = $("#pa-free");
    var catBtns = $$("[data-pa-cat]", bar);
    var rows = $$("[data-pa-row]");
    var blocks = $$("[data-pa-block]");
    var total = rows.length;
    var state = { q: "", cat: "all", sort: "value", free: false };

    rows.forEach(function (row, i) {
      row.dataset.paOrder = String(i);
      if (!row.dataset.hay) {
        var t = $(".pa-row__title", row);
        row.dataset.hay = (t ? t.textContent : "").toLowerCase();
      }
    });

    function catLabel() {
      for (var i = 0; i < catBtns.length; i++) {
        if (catBtns[i].getAttribute("data-pa-cat") === state.cat) return catBtns[i].textContent.trim();
      }
      return "";
    }

    function apply() {
      var needle = state.q.trim().toLowerCase();
      var shown = 0;
      rows.forEach(function (row) {
        var ok = true;
        if (state.cat !== "all" && row.getAttribute("data-cat") !== state.cat) ok = false;
        if (ok && state.free && row.getAttribute("data-cost") !== "真正免费") ok = false;
        if (ok && needle && (row.dataset.hay || "").indexOf(needle) === -1) ok = false;
        row.classList.toggle("is-hidden", !ok);
        if (ok) shown++;
      });
      blocks.forEach(function (block) {
        var any = block.querySelector("[data-pa-row]:not(.is-hidden)");
        block.classList.toggle("is-hidden", !any);
      });
      if (empty) empty.hidden = shown !== 0;
      if (status) {
        var tail = state.cat === "all" ? "" : " · " + catLabel();
        var msg = LANG === "en"
          ? "Showing <b>" + shown + "</b> of " + total + " entries" + tail
          : "显示 <b>" + shown + "</b> / " + total + " 条" + tail;
        status.innerHTML = msg;
      }
    }

    function sortRows() {
      blocks.forEach(function (block) {
        var list = $$("[data-pa-row]", block);
        list.sort(function (a, b) {
          if (state.sort === "end") {
            var ea = attr(a, "data-end") || "9999-12-31";
            var eb = attr(b, "data-end") || "9999-12-31";
            if (ea !== eb) return ea < eb ? -1 : 1;
          } else if (state.sort === "new") {
            var da = attr(a, "data-added");
            var db = attr(b, "data-added");
            if (da !== db) return da > db ? -1 : 1;
            return (parseFloat(attr(b, "data-val-exp")) || 0) - (parseFloat(attr(a, "data-val-exp")) || 0);
          } else {
            var va = parseFloat(attr(a, "data-val-exp")) || 0;
            var vb = parseFloat(attr(b, "data-val-exp")) || 0;
            if (va !== vb) return vb - va;
          }
          return (parseInt(a.dataset.paOrder, 10) || 0) - (parseInt(b.dataset.paOrder, 10) || 0);
        });
        var wrap = $("[data-pa-rows]", block) || block;
        list.forEach(function (row) { wrap.appendChild(row); });
        list.forEach(function (row) { if (!row.classList.contains("is-hidden")) row.style.display = ""; });
      });
    }

    function renumber() {
      blocks.forEach(function (block) {
        $$("[data-pa-row]:not(.is-hidden)", block).forEach(function (row, i) {
          var n = $(".pa-row__n", row);
          if (n) txt(n, String(i + 1).length < 2 ? "0" + (i + 1) : String(i + 1));
        });
      });
    }

    function refresh() { apply(); renumber(); }

    if (q) {
      q.addEventListener("input", function () { state.q = q.value; refresh(); });
    }
    catBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.cat = btn.getAttribute("data-pa-cat") || "all";
        catBtns.forEach(function (b) { b.setAttribute("aria-pressed", b === btn ? "true" : "false"); });
        refresh();
      });
    });
    if (sortSel) {
      sortSel.addEventListener("change", function () {
        state.sort = sortSel.value;
        sortRows();
        refresh();
      });
    }
    if (free) {
      free.addEventListener("change", function () { state.free = !!free.checked; refresh(); });
    }
    bar.addEventListener("submit", function (ev) { ev.preventDefault(); refresh(); });

    // ?q= 深链：SearchAction 与外部链接都能落到一份已筛选的目录
    try {
      var initial = new URLSearchParams(location.search).get("q");
      if (initial && q) { q.value = initial; state.q = initial; refresh(); }
    } catch (err) { /* 老浏览器没有 URLSearchParams：保持全量列表 */ }
  })();

  /* ------------------------------------------------------------ 条目行展开 */
  (function rows_() {
    var rows = $$("[data-pa-row]");
    if (!rows.length) return;
    var labelOpen = LANG === "en" ? "Details" : "详情";
    var labelClose = LANG === "en" ? "Close" : "收起";

    function mount(row) {
      var box = row.querySelector(".pa-dtl__inner");
      if (!box || box.dataset.mounted === "1") return;
      var tpl = box.querySelector("template.pa-tpl");
      if (!tpl) return;
      box.appendChild(tpl.content.cloneNode(true));
      box.dataset.mounted = "1";
    }

    function setOpen(row, open) {
      var btn = row.querySelector("[data-pa-expand]");
      var label = btn ? btn.querySelector("[data-pa-label]") : null;
      if (open) mount(row);
      row.classList.toggle("is-open", open);
      if (btn) btn.setAttribute("aria-expanded", open ? "true" : "false");
      if (label) label.textContent = open ? labelClose : labelOpen;
    }

    function closeOthers(except) {
      rows.forEach(function (row) {
        if (row !== except && row.classList.contains("is-open")) setOpen(row, false);
      });
    }

    rows.forEach(function (row) {
      var btn = row.querySelector("[data-pa-expand]");
      if (!btn) return;
      btn.addEventListener("click", function () {
        var open = !row.classList.contains("is-open");
        if (open) closeOthers(row);
        setOpen(row, open);
        if (open) {
          var box = row.querySelector(".pa-dtl__box");
          if (box && !reduce.matches) {
            setTimeout(function () {
              var r = box.getBoundingClientRect();
              if (r.bottom > window.innerHeight) box.scrollIntoView({ behavior: "smooth", block: "nearest" });
            }, 120);
          }
        }
      });
    });

    // 深链 #deal-<id>：从精选卡 / 底部菜单跳到某一条时自动展开
    function openFromHash() {
      var id = (location.hash || "").replace(/^#/, "");
      if (!id) return;
      var row = doc.getElementById(id);
      if (!row || !row.hasAttribute("data-pa-row")) return;
      closeOthers(row);
      setOpen(row, true);
      row.scrollIntoView({ behavior: scrollBehavior(), block: "center" });
    }
    window.addEventListener("hashchange", openFromHash);
    if (location.hash) setTimeout(openFromHash, 60);

    // 精选卡：普通锚点导航，但先展开目标，避免只滚到收起行
    $$("[data-pa-jump]").forEach(function (link) {
      link.addEventListener("click", function () {
        var id = attr(link, "href").replace(/^#/, "");
        var row = doc.getElementById(id);
        if (row) { closeOthers(row); setOpen(row, true); }
      });
    });
  })();

  /* ------------------------------------------------------------ 内容展开（详情里的长文） */
  (function more() {
    doc.addEventListener("click", function (ev) {
      var btn = ev.target.closest ? ev.target.closest("[data-pa-more]") : null;
      if (!btn) return;
      var panel = doc.getElementById(attr(btn, "aria-controls"));
      if (!panel) return;
      var open = btn.getAttribute("aria-expanded") === "true";
      btn.setAttribute("aria-expanded", open ? "false" : "true");
      panel.hidden = open;
      var moreTxt = attr(btn, "data-more");
      var lessTxt = attr(btn, "data-less");
      var label = btn.querySelector("[data-pa-morelabel]");
      if (label) txt(label, open ? moreTxt : lessTxt);
    });
  })();

  /* ------------------------------------------------------------ 弹层公共件 */
  var openLayer = null;
  var lastFocus = null;

  function lock(on) {
    doc.documentElement.style.overflow = on ? "hidden" : "";
  }

  function trap(ev, panel) {
    if (ev.key !== "Tab" && ev.keyCode !== 9) return;
    var items = $$("a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])", panel)
      .filter(function (el) { return el.offsetParent !== null; });
    if (!items.length) return;
    var first = items[0], last = items[items.length - 1];
    if (ev.shiftKey && doc.activeElement === first) { ev.preventDefault(); last.focus(); }
    else if (!ev.shiftKey && doc.activeElement === last) { ev.preventDefault(); first.focus(); }
  }

  function openModal(panel, focusEl) {
    if (!panel) return;
    if (openLayer && openLayer !== panel) closeModal(openLayer);
    lastFocus = doc.activeElement;
    panel.classList.add("is-open");
    panel.setAttribute("aria-hidden", "false");
    openLayer = panel;
    lock(true);
    if (focusEl) setTimeout(function () { try { focusEl.focus(); } catch (e) {} }, 30);
  }

  function closeModal(panel) {
    if (!panel) return;
    panel.classList.remove("is-open");
    panel.setAttribute("aria-hidden", "true");
    if (openLayer === panel) openLayer = null;
    if (!openLayer) lock(false);
    if (lastFocus && lastFocus.focus) { try { lastFocus.focus({ preventScroll: true }); } catch (e) {} }
  }

  doc.addEventListener("click", function (ev) {
    if (ev.target.closest && ev.target.closest("[data-pa-close]")) {
      var layer = ev.target.closest(".pa-modal");
      if (layer) { ev.preventDefault(); closeModal(layer); }
    }
  });
  doc.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape" || ev.keyCode === 27) {
      if (openLayer) { ev.preventDefault(); closeModal(openLayer); return; }
    }
    if (openLayer) trap(ev, openLayer);
  });

  /* ------------------------------------------------------------ 全库搜索 */
  (function search() {
    var dlg = doc.getElementById("pa-search");
    if (!dlg) return;
    var panel = $(".pa-modal__panel", dlg);
    var input = $("#pa-q-modal", dlg);
    var list = $("[data-pa-results]", dlg);
    var count = $("[data-pa-count]", dlg);
    var sortSel = $("#pa-sort-modal", dlg);
    var groups = $$("[data-pa-group]", dlg);
    var items = null;
    var loading = false;
    var failed = false;
    var state = { time: "all", cat: "all", cost: "all", verify: "all", sort: "value" };
    var titles = {};

    // 首页已内联的条目没有 t 字段：标题直接从 DOM 的 h3 里取
    $$("[data-pa-row]").forEach(function (row) {
      var key = attr(row, "data-key");
      var h = row.querySelector(".pa-row__title");
      if (key && h) titles[key] = h.textContent.trim();
    });

    function level(v) { return Array.isArray(v) ? v : null; }

    function normalize(raw) {
      var out = [];
      if (!raw) return out;
      if (raw.t && raw.h) {
        Object.keys(raw.h).forEach(function (id) {
          var p = (raw.p && raw.p[id]) || null;
          var title = raw.t[id] || titles[id] || "";
          if (!title) return;
          out.push({
            id: id,
            title: title,
            hay: ((raw.h[id] || "") + " " + title).toLowerCase(),
            cat: (p && p[0]) || "",
            catName: (raw.c && raw.c[(p && p[0]) || ""]) || "",
            cost: (p && p[1]) || "",
            verified: p ? String(p[2]) : "",
            added: (p && p[3]) || "",
            end: (p && p[4]) || "",
            value: p ? parseFloat(p[5]) || 0 : 0,
            fav: (p && p[6]) || "",
            mono: (p && p[7]) || "?",
            badge: (p && p[8]) || "",
            due: (p && p[9]) || ""
          });
        });
        return out;
      }
      if (Array.isArray(raw)) {
        raw.forEach(function (row) {
          if (!row || !row.id) return;
          out.push({ id: row.id, title: row.t || row.title || "", hay: (row.h || "").toLowerCase(),
            cat: row.c || row.category || "", catName: "", cost: row.k || "", verified: "",
            added: row.a || "", end: row.e || "", value: row.v || 0, fav: "", mono: "?", badge: "", due: "" });
        });
        return out;
      }
      Object.keys(raw).forEach(function (id) {
        var v = raw[id];
        out.push({ id: id, title: typeof v === "string" ? v : (v.t || ""), hay: (typeof v === "string" ? v : (v.h || "")).toLowerCase(),
          cat: (v && v.c) || "", catName: "", cost: "", verified: "", added: "", end: "", value: 0, fav: "", mono: "?", badge: "", due: "" });
      });
      return out;
    }

    function load() {
      if (items || loading) return;
      loading = true;
      var url = dlg.getAttribute("data-pa-index");
      fetch(url, { credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (raw) { items = normalize(raw); render(); })
        .catch(function () { failed = true; items = normalize(null); render(); })
        .then(function () { loading = false; });
    }

    function ago(iso) {
      if (!iso) return 1e9;
      var d = new Date((iso.length > 10 ? iso : iso + "T00:00:00+08:00"));
      return (Date.now() - d.getTime()) / 86400000;
    }

    function matches(it) {
      if (state.cat !== "all" && it.cat !== state.cat) return false;
      if (state.verify !== "all" && String(it.verified) !== state.verify) return false;
      if (state.cost !== "all") {
        if (state.cost === "free" && it.cost !== "真正免费" && it.cost !== "Free") return false;
        if (state.cost === "trial" && it.cost !== "免费试用" && it.cost !== "Free trial") return false;
      }
      if (state.time !== "all") {
        if (state.time === "past") {
          var end = it.end ? new Date(it.end + "T23:59:59+08:00").getTime() : 0;
          if (!end || end > Date.now()) return false;
        } else {
          var limit = state.time === "24h" ? 1 : state.time === "48h" ? 2 : 7;
          if (ago(it.added) > limit) return false;
        }
      }
      return true;
    }

    function render() {
      if (!list) return;
      var needle = input ? input.value.trim().toLowerCase() : "";
      var found = (items || []).filter(function (it) {
        return (!needle || it.hay.indexOf(needle) !== -1) && matches(it);
      });
      found.sort(function (a, b) {
        if (state.sort === "new") return (b.added || "").localeCompare(a.added || "");
        if (state.sort === "end") {
          var ea = a.end || "9999-12-31", eb = b.end || "9999-12-31";
          return ea.localeCompare(eb);
        }
        return b.value - a.value;
      });
      var shown = found.slice(0, 80);
      list.innerHTML = "";
      if (failed) {
        var err = doc.createElement("li");
        err.className = "pa-result__empty";
        err.textContent = LANG === "en" ? "Search index unavailable. Try reloading the page." : "索引没能加载，刷新页面再试一次。";
        list.appendChild(err);
      } else if (!shown.length) {
        var none = doc.createElement("li");
        none.className = "pa-result__empty";
        none.textContent = LANG === "en" ? "No match. Try a brand, a country or a keyword such as free." : "没有匹配项，换个品牌、地区或「免费」这类关键词试试。";
        list.appendChild(none);
      } else {
        shown.forEach(function (it) {
          var li = doc.createElement("li");
          li.className = "pa-result";
          var a = doc.createElement("a");
          a.href = "/" + (LANG === "en" ? "en/" : "") + "d/" + encodeURIComponent(it.id) + "/";
          var left = doc.createElement("span");
          var t = doc.createElement("span");
          t.className = "pa-result__t";
          t.textContent = it.title;
          var m = doc.createElement("span");
          m.className = "pa-result__m";
          m.textContent = [it.catName, it.cost, it.due].filter(Boolean).join(" · ");
          left.appendChild(t);
          left.appendChild(m);
          var v = doc.createElement("span");
          v.className = "pa-result__v";
          v.textContent = it.badge || "";
          a.appendChild(left);
          a.appendChild(v);
          li.appendChild(a);
          list.appendChild(li);
        });
      }
      if (count) txt(count, shown.length + (found.length > shown.length ? "+" : ""));
      if (list.firstChild) list.scrollTop = 0;
    }

    function sync() {
      groups.forEach(function (g) {
        var key = g.getAttribute("data-pa-group");
        $$("[data-pa-value]", g).forEach(function (b) {
          var on = b.getAttribute("data-pa-value") === state[key];
          b.setAttribute("aria-pressed", on ? "true" : "false");
        });
      });
      if (sortSel) sortSel.value = state.sort;
      render();
    }

    $$("[data-pa-search]").forEach(function (btn) {
      btn.addEventListener("click", function (ev) {
        ev.preventDefault();
        openModal(dlg, input);
        load();
      });
    });
    if (input) input.addEventListener("input", render);
    groups.forEach(function (g) {
      g.addEventListener("click", function (ev) {
        var b = ev.target.closest("[data-pa-value]");
        if (!b) return;
        state[g.getAttribute("data-pa-group")] = b.getAttribute("data-pa-value");
        sync();
      });
    });
    if (sortSel) sortSel.addEventListener("change", function () { state.sort = sortSel.value; render(); });
    var reset = $("[data-pa-reset]", dlg);
    if (reset) reset.addEventListener("click", function () {
      state = { time: "all", cat: "all", cost: "all", verify: "all", sort: "value" };
      if (input) input.value = "";
      sync();
      if (input) input.focus();
    });
    // 打开弹层时键盘快捷键：/ 或 ⌘K / Ctrl-K
    doc.addEventListener("keydown", function (ev) {
      var tag = (doc.activeElement && doc.activeElement.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      var hit = ev.key === "/" || ((ev.metaKey || ev.ctrlKey) && (ev.key === "k" || ev.key === "K"));
      if (!hit) return;
      ev.preventDefault();
      openModal(dlg, input);
      load();
    });
  })();

  /* ------------------------------------------------------------ 投稿弹层 */
  (function submit() {
    var dlg = doc.getElementById("pa-submit");
    if (!dlg) return;
    var panel = $(".pa-modal__panel", dlg);
    var name = $("#pa-sub-name", dlg);
    var link = $("#pa-sub-link", dlg);
    var region = $("#pa-sub-region", dlg);
    var notes = $("#pa-sub-notes", dlg);
    var err = $("[data-pa-sub-err]", dlg);
    var form = $("[data-pa-sub-form]", dlg);
    var done = $("[data-pa-sub-done]", dlg);
    var issues = dlg.getAttribute("data-pa-issues") || "";

    $$("[data-pa-submit-open]").forEach(function (btn) {
      btn.addEventListener("click", function (ev) {
        ev.preventDefault();
        openModal(dlg, name);
      });
    });

    function fail(msg) {
      if (!err) return;
      err.textContent = msg;
      err.hidden = false;
    }

    var send = $("[data-pa-sub-send]", dlg);
    if (send) send.addEventListener("click", function () {
      if (err) err.hidden = true;
      var n = (name && name.value || "").trim();
      var l = (link && link.value || "").trim();
      if (!n) { if (name) name.focus(); return fail(LANG === "en" ? "Add the offer or brand name." : "请填写优惠或品牌名称。"); }
      if (!l) { if (link) link.focus(); return fail(LANG === "en" ? "Add the official link." : "请填写官方活动链接。"); }
      if (!/^https?:\/\/\S+$/i.test(l)) { if (link) link.focus(); return fail(LANG === "en" ? "The link must start with http:// or https://." : "链接需要以 http:// 或 https:// 开头。"); }
      var body = [
        "**" + (LANG === "en" ? "Name" : "名称") + "**: " + n,
        "**" + (LANG === "en" ? "Link" : "链接") + "**: " + l,
        "**" + (LANG === "en" ? "Region" : "区服") + "**: " + ((region && region.value || "").trim() || "-"),
        "",
        (notes && notes.value || "").trim()
      ].join("\n");
      var url = issues + "?title=" + encodeURIComponent((LANG === "en" ? "[Offer] " : "【投稿】") + n)
        + "&body=" + encodeURIComponent(body);
      window.open(url, "_blank", "noopener");
      if (form) form.hidden = true;
      if (done) done.hidden = false;
      var back = $("[data-pa-sub-reset]", dlg);
      if (back) setTimeout(function () { try { back.focus(); } catch (e) {} }, 60);
    });

    var again = $("[data-pa-sub-reset]", dlg);
    if (again) again.addEventListener("click", function () {
      if (form) form.hidden = false;
      if (done) done.hidden = true;
      if (name) name.value = "";
      if (link) link.value = "";
      if (region) region.value = "";
      if (notes) notes.value = "";
      if (err) err.hidden = true;
      if (name) name.focus();
    });
  })();

  /* ------------------------------------------------------------ 回到顶部 */
  (function top() {
    var btn = $("[data-pa-top]");
    if (!btn) return;
    function sync() { btn.classList.toggle("is-on", window.scrollY > 620); }
    window.addEventListener("scroll", sync, { passive: true });
    btn.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: scrollBehavior() });
      var main = doc.getElementById("pa-main");
      if (main) { try { main.focus({ preventScroll: true }); } catch (e) {} }
    });
    sync();
  })();
})();
