(function() {
  if (window.EscCancel) return;
  var items = [], GRACE = 300;
  function blocked() {
    if (document.querySelector("#bc-panel,#bc-menu,#wc-menu,#bc-keys")) return true;
    for (var b = 0; b < E.blockers.length; b++) {
      try {
        if (E.blockers[b]()) return true;
      } catch (x) {
        console.error("EscCancel blocker", x);
      }
    }
    return false;
  }
  function on(it) {
    try {
      return !!it.active();
    } catch (x) {
      console.error("EscCancel active", x);
      return false;
    }
  }
  var E = window.EscCancel = {
    blockers: [],
    push: function(fn, active, commit) {
      var it = { fn, commit: commit || null, t0: Date.now(), active: active || function() {
        return true;
      } };
      items.push(it);
      return function() {
        var i = items.indexOf(it);
        if (i >= 0) items.splice(i, 1);
      };
    },
    fire: function() {
      if (blocked()) return false;
      for (var i = items.length - 1; i >= 0; i--) {
        var it = items[i];
        if (!on(it)) {
          items.splice(i, 1);
          continue;
        }
        try {
          it.fn();
        } catch (x) {
          console.error("EscCancel cancel", x);
        }
        return true;
      }
      return false;
    },
    /* Enter — 처리했거나(확정) 일부러 삼켰으면 true. 카운트가 없거나 양보할 때만 false(= 원래 Enter 동작). */
    fireCommit: function() {
      if (blocked()) return false;
      for (var i = items.length - 1; i >= 0; i--) {
        var it = items[i];
        if (!on(it)) {
          items.splice(i, 1);
          continue;
        }
        if (!it.commit) continue;
        if (Date.now() - it.t0 < GRACE) return true;
        try {
          it.commit();
        } catch (x) {
          console.error("EscCancel commit", x);
        }
        return true;
      }
      return false;
    }
  };
  window.addEventListener("keydown", function(e) {
    if (e.isComposing) return;
    if (e.key === "Escape") {
      if (E.fire()) {
        e.preventDefault();
        e.stopImmediatePropagation();
      }
      return;
    }
    if (e.key === "Enter") {
      var t = e.target;
      if (t && t.tagName === "INPUT" && !/^(button|submit|checkbox|radio)$/.test(t.type)) return;
      if (E.fireCommit()) {
        e.preventDefault();
        e.stopImmediatePropagation();
      }
    }
  }, true);
})();
(function() {
  "use strict";
  if (window.__BC_LOADED) return;
  window.__BC_LOADED = true;
  var wid = window.__BTN_WID || "", DATA = window.__BTN_DATA, KEYS = window.__BTN_KEYS || {};
  if (!DATA || typeof DATA !== "object") {
    try {
      DATA = JSON.parse(localStorage.getItem("btnCustom:" + wid) || "{}");
    } catch (_) {
      DATA = {};
    }
  }
  if (!DATA || typeof DATA !== "object") DATA = {};
  if (!DATA._opts || typeof DATA._opts !== "object") DATA._opts = {};
  var originals = /* @__PURE__ */ new WeakMap(), parents = /* @__PURE__ */ new Map(), panel = null, menu = null, selected = null;
  var saveTimer, observerTimer, undo = [], redo = [], selector = 'button,[role=button],input[type=button],input[type=submit],.chip,.btn,[class*="btn"],[data-btn-id]';
  var palette = ["#D97757", "#FFE4E1", "#FFE8CC", "#FFF3B0", "#E3F5E1", "#DDF1F5", "#E3E8FF", "#EEEEEE", "#222222", "#FFFFFF"];
  window.WIDGET_PULSE_K = 3;
  if (!document.documentElement.style.getPropertyValue("--pulse-k")) document.documentElement.style.setProperty("--pulse-k", "3");
  function ui(el) {
    return !!(el && el.closest && el.closest("[data-bc-ui],#bc-panel,#bc-menu"));
  }
  function isBtn(el) {
    if (el && el.nodeType !== 1) el = el.parentElement;
    if (!el || ui(el) || el.closest('[contenteditable]:not([contenteditable="false"])') || el.matches("input[type=text]")) return null;
    var b = el.closest(selector);
    if (!b || ui(b) || b.isContentEditable || b.matches("input[type=text]")) return null;
    var rect = b.getBoundingClientRect();
    return rect.width > innerWidth * 0.7 && rect.height > innerHeight * 0.7 ? null : b;
  }
  function hiddenNode(n, root) {
    for (var e = n.parentElement; e; e = e.parentElement) {
      var cs = getComputedStyle(e);
      if (cs.display === "none" || cs.visibility === "hidden" || +cs.opacity === 0 || cs.maxWidth === "0px" || e.getAttribute("aria-hidden") === "true" || e !== root && e.getBoundingClientRect().width < 1) return true;
      if (e === root) break;
    }
    return false;
  }
  function visible(el) {
    if (el.tagName === "INPUT") return (el.value || "").trim();
    var out = [], w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), n;
    while (n = w.nextNode()) {
      var t = n.data.replace(/\s+/g, " ").trim();
      if (t && !hiddenNode(n, el)) out.push(t);
    }
    return out.join(" ").trim();
  }
  function btnId(el) {
    if (!el) return "";
    if (!Object.prototype.hasOwnProperty.call(el.dataset, "bcOrig")) el.dataset.bcOrig = visible(el).slice(0, 40);
    if (el.dataset.btnId) return el.dataset.btnId;
    if (el.id) return "#" + el.id;
    var name = el.classList && el.classList[0] || el.tagName.toLowerCase();
    ["t", "k", "id"].forEach(function(key) {
      if (el.dataset[key] != null) name += "[data-" + key + "=" + el.dataset[key] + "]";
    });
    return name + ":" + el.dataset.bcOrig;
  }
  function save(id, cfg) {
    if (id === "_opts") DATA._opts = cfg;
    else if (cfg === null) delete DATA[id];
    else DATA[id] = cfg;
    var handler = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.btnCustom;
    if (handler && typeof handler.postMessage === "function") handler.postMessage({ wid, id, cfg });
    else {
      try {
        localStorage.setItem("btnCustom:" + wid, JSON.stringify(DATA));
      } catch (_) {
      }
    }
  }
  function remember(el) {
    if (originals.has(el)) return;
    var props = ["background", "background-color", "color", "font-size", "min-width", "min-height", "margin"];
    var styles = {};
    props.forEach(function(p) {
      styles[p] = [el.style.getPropertyValue(p), el.style.getPropertyPriority(p)];
    });
    var nodes = Array.from(el.childNodes).filter(function(n) {
      return n.nodeType === 3;
    });
    var longest = nodes.sort(function(a, b) {
      return b.data.length - a.data.length;
    })[0];
    originals.set(el, { styles, text: visible(el), raw: el.textContent, value: el.value, node: longest, nodeText: longest && longest.data });
  }
  function restoreParent(parent) {
    var old = parents.get(parent);
    if (!old) return;
    var has = Array.from(parent.children).some(function(child) {
      return !!(child.dataset && child.dataset.bcDone && DATA[btnId(child)]);
    });
    if (has && DATA._opts.fit !== false) return;
    ["flex-wrap", "row-gap", "align-items"].forEach(function(p) {
      if (old[p][0]) parent.style.setProperty(p, old[p][0], old[p][1]);
      else parent.style.removeProperty(p);
    });
    parents.delete(parent);
  }
  function restore(el) {
    var orig = originals.get(el);
    if (orig) {
      Object.keys(orig.styles).forEach(function(p) {
        var v = orig.styles[p];
        if (v[0]) el.style.setProperty(p, v[0], v[1]);
        else el.style.removeProperty(p);
      });
      if (el.tagName === "INPUT") el.value = orig.value;
      else if (orig.node && orig.node.parentNode === el) orig.node.data = orig.nodeText;
      else if (!el.children.length) el.textContent = orig.raw;
      originals.delete(el);
    }
    delete el.dataset.bcDone;
    if (el.parentElement) restoreParent(el.parentElement);
  }
  function applyOne(el) {
    var id = btnId(el), cfg = DATA[id];
    if (!cfg || typeof cfg !== "object") {
      if (el.dataset.bcDone) restore(el);
      return;
    }
    remember(el);
    var orig = originals.get(el);
    function prop(p, val) {
      if (val !== void 0 && val !== null && val !== "") el.style.setProperty(p, val, "important");
      else {
        var v = orig.styles[p];
        if (v[0]) el.style.setProperty(p, v[0], v[1]);
        else el.style.removeProperty(p);
      }
    }
    prop("background", cfg.bg);
    prop("background-color", cfg.bg);
    prop("color", cfg.fg);
    prop("font-size", cfg.fs == null || cfg.fs === "" ? null : cfg.fs + "px");
    prop("min-width", cfg.w == null || !cfg.w ? null : cfg.w + "px");
    prop("min-height", cfg.h == null || !cfg.h ? null : cfg.h + "px");
    prop("margin", Array.isArray(cfg.m) ? cfg.m.map(function(v) {
      return (Number(v) || 0) + "px";
    }).join(" ") : null);
    if (cfg.text !== void 0) {
      if (el.tagName === "INPUT") el.value = cfg.text;
      else if (!el.children.length) el.textContent = cfg.text;
      else if (orig.node && orig.node.parentNode === el) orig.node.data = cfg.text;
    } else if (el.tagName === "INPUT") el.value = orig.value;
    else if (orig.node && orig.node.parentNode === el) orig.node.data = orig.nodeText;
    else if (!el.children.length) el.textContent = orig.raw;
    el.dataset.bcDone = "1";
    var parent = el.parentElement;
    if (parent && DATA._opts.fit !== false) {
      var cs = getComputedStyle(parent);
      if (cs.display === "flex" && (cs.flexWrap === "nowrap" || parents.has(parent))) {
        if (!parents.has(parent)) parents.set(parent, { "flex-wrap": [parent.style.getPropertyValue("flex-wrap"), parent.style.getPropertyPriority("flex-wrap")], "row-gap": [parent.style.getPropertyValue("row-gap"), parent.style.getPropertyPriority("row-gap")], "align-items": [parent.style.getPropertyValue("align-items"), parent.style.getPropertyPriority("align-items")] });
        parent.style.flexWrap = "wrap";
        parent.style.rowGap = "0px";
        if (/^(normal|stretch)$/.test(cs.alignItems)) parent.style.alignItems = "center";
      }
    } else if (parent) restoreParent(parent);
  }
  function apply(root) {
    root = root || document;
    if (root.nodeType === 1 && root.matches(selector) && isBtn(root) === root) applyOne(root);
    if (root.querySelectorAll) root.querySelectorAll(selector).forEach(function(el) {
      if (isBtn(el) === el) applyOne(el);
    });
    Array.from(parents.keys()).forEach(restoreParent);
  }
  function injectStyle() {
    if (document.getElementById("bc-style")) return;
    var s = document.createElement("style");
    s.id = "bc-style";
    s.dataset.bcUi = "1";
    s.textContent = ":root{--bc-bg:#fff;--bc-fg:#222;--bc-border:#ddd;--bc-field:#fff;--bc-hover:#f4f1ef}@media(prefers-color-scheme:dark){:root{--bc-bg:#262626;--bc-fg:#f5f5f5;--bc-border:#555;--bc-field:#333;--bc-hover:#444}}html[data-theme=dark],html.dark,body[data-theme=dark],body.dark{--bc-bg:#262626;--bc-fg:#f5f5f5;--bc-border:#555;--bc-field:#333;--bc-hover:#444}#bc-panel,#bc-menu{box-sizing:border-box;position:fixed;z-index:2147483000;background:var(--bc-bg);color:var(--bc-fg);border:1px solid var(--bc-border);box-shadow:0 8px 30px #0003;font:14px/1.4 -apple-system,BlinkMacSystemFont,sans-serif}#bc-panel *,#bc-menu *{box-sizing:border-box}#bc-panel{width:min(300px,92vw);max-height:90vh;overflow-y:auto;border-radius:12px;padding:16px;animation:bc-in .2s ease}#bc-menu{min-width:190px;border-radius:9px;padding:5px;animation:bc-menu-in .15s ease}#bc-panel button,#bc-menu button{cursor:pointer;color:inherit;background:var(--bc-field);border:1px solid var(--bc-border);border-radius:6px;padding:5px 8px;font:inherit}#bc-panel input{color:inherit;background:var(--bc-field);border:1px solid var(--bc-border);border-radius:5px;font:inherit}#bc-panel input[type=text]{width:100%;padding:6px}#bc-panel input[type=number]{width:50px;text-align:center;padding:4px 0}#bc-panel input[type=color]{width:28px;height:27px;padding:0;cursor:pointer}#bc-panel input[type=checkbox],#bc-panel label{cursor:pointer}#bc-panel .bc-head{display:flex;justify-content:space-between;align-items:center;gap:6px}#bc-panel .bc-section{margin-top:12px}#bc-panel .bc-label{font-weight:600;margin-bottom:5px}#bc-panel .bc-swatches,#bc-panel .bc-controls,#bc-panel .bc-footer{display:flex;flex-wrap:wrap;align-items:center;gap:6px}#bc-panel .bc-swatch{width:24px;height:24px;padding:0;border:1px solid #888;border-radius:50%}#bc-panel .bc-swatch.active{outline:2px solid #D97757;outline-offset:2px}#bc-panel .bc-step{display:inline-flex;align-items:center;gap:4px}#bc-panel .bc-footer{justify-content:flex-end;margin-top:15px}#bc-menu button{display:block;width:100%;border:0;text-align:left;background:transparent;padding:8px}#bc-menu button:hover{background:var(--bc-hover)}@keyframes bc-in{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:translateY(0)}}@keyframes bc-menu-in{from{opacity:0}to{opacity:1}}";
    (document.head || document.documentElement).appendChild(s);
  }
  function closeMenu() {
    if (menu) menu.remove();
    menu = null;
  }
  function closePanel() {
    if (selected) {
      var o = selected.__bcOutline;
      if (o) {
        ["outline", "outline-offset"].forEach(function(p) {
          var v = o[p];
          if (v[0]) selected.style.setProperty(p, v[0], v[1]);
          else selected.style.removeProperty(p);
        });
        delete selected.__bcOutline;
      }
    }
    if (panel) panel.remove();
    panel = null;
    selected = null;
    undo = [];
    redo = [];
  }
  function clamp(el, x, y) {
    el.style.left = Math.max(0, Math.min(x, innerWidth - el.offsetWidth - 6)) + "px";
    el.style.top = Math.max(0, Math.min(y, innerHeight - el.offsetHeight - 6)) + "px";
  }
  function showMenu(btn, x, y) {
    injectStyle();
    closeMenu();
    menu = document.createElement("div");
    menu.id = "bc-menu";
    menu.dataset.bcUi = "1";
    function row(label, action) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.onclick = function() {
        closeMenu();
        action();
      };
      menu.appendChild(b);
    }
    row("🎨 단추 모양 바꾸기", function() {
      open(btn);
    });
    row("⌨️ 단축키 지정…" + (KEYS[btnId(btn)] ? "  (지금 " + KEYS[btnId(btn)] + ")" : ""), function() {
      openKey(btn);
    });
    if (DATA[btnId(btn)]) row("↺ 이 단추 기본으로", function() {
      save(btnId(btn), null);
      applyOne(btn);
    });
    document.body.appendChild(menu);
    clamp(menu, x, y);
  }
  function open(el) {
    var btn = isBtn(el);
    if (!btn) return;
    closeMenu();
    closePanel();
    injectStyle();
    selected = btn;
    var id = btnId(btn), rect = btn.getBoundingClientRect();
    selected.__bcOutline = {};
    ["outline", "outline-offset"].forEach(function(p) {
      selected.__bcOutline[p] = [selected.style.getPropertyValue(p), selected.style.getPropertyPriority(p)];
    });
    selected.style.setProperty("outline", "2px dashed #D97757", "important");
    selected.style.setProperty("outline-offset", "2px", "important");
    panel = document.createElement("div");
    panel.id = "bc-panel";
    panel.dataset.bcUi = "1";
    ["keydown", "keyup", "keypress", "paste"].forEach(function(type) {
      panel.addEventListener(type, function(e) {
        e.stopPropagation();
      });
    });
    panel.addEventListener("keydown", function(e) {
      if (e.key === "Escape") {
        e.preventDefault();
        closePanel();
      } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        var from = e.shiftKey ? redo : undo, to = e.shiftKey ? undo : redo;
        if (from.length) {
          to.push(snapshot());
          var state = from.pop();
          save(id, state.cfg);
          save("_opts", state.opts);
          apply(document);
          render();
        }
      }
    });
    document.body.appendChild(panel);
    function snapshot() {
      return { cfg: DATA[id] ? JSON.parse(JSON.stringify(DATA[id])) : null, opts: Object.assign({}, DATA._opts) };
    }
    function change(fn) {
      undo.push(snapshot());
      redo = [];
      var cfg = Object.assign({}, DATA[id] || {});
      fn(cfg);
      DATA[id] = cfg;
      applyOne(btn);
      clearTimeout(saveTimer);
      saveTimer = setTimeout(function() {
        save(id, DATA[id] || null);
      }, 200);
    }
    function element(tag, text, cls) {
      var n = document.createElement(tag);
      if (text != null) n.textContent = text;
      if (cls) n.className = cls;
      return n;
    }
    function button(text, fn) {
      var b = element("button", text);
      b.type = "button";
      b.onclick = fn;
      return b;
    }
    function section(label) {
      var s = element("div", null, "bc-section");
      s.appendChild(element("div", label, "bc-label"));
      panel.appendChild(s);
      return s;
    }
    function render() {
      if (!panel) return;
      panel.textContent = "";
      var cfg = DATA[id] || {}, head = element("div", null, "bc-head");
      head.appendChild(element("strong", "🎨 단추 모양 바꾸기"));
      head.appendChild(button("×", closePanel));
      panel.appendChild(head);
      var name = document.createElement("input");
      name.type = "text";
      name.value = visible(btn);
      name.addEventListener("focus", function() {
        name.select();
      });
      name.addEventListener("input", function() {
        var v = name.value;
        change(function(c) {
          c.text = v;
        });
      });
      section("이름").appendChild(name);
      function colors(label, key) {
        var wrap = element("div", null, "bc-swatches");
        section(label).appendChild(wrap);
        palette.concat([""]).forEach(function(color) {
          var b = button(color ? "" : "없음", function() {
            change(function(c) {
              if (color) c[key] = color;
              else delete c[key];
            });
            colorsRefresh();
          });
          if (color) {
            b.className = "bc-swatch";
            b.style.backgroundColor = color;
            b.title = color;
          } else b.title = "없음";
          b.dataset.color = color.toLowerCase();
          wrap.appendChild(b);
        });
        var picker = document.createElement("input");
        picker.type = "color";
        picker.value = /^#[0-9a-f]{6}$/i.test(cfg[key] || "") ? cfg[key] : "#D97757";
        picker.addEventListener("input", function() {
          var v = picker.value;
          change(function(c) {
            c[key] = v;
          });
          colorsRefresh();
        });
        wrap.appendChild(picker);
        function colorsRefresh() {
          var v = (DATA[id] && DATA[id][key] || "").toLowerCase();
          wrap.querySelectorAll("button").forEach(function(b) {
            b.classList.toggle("active", b.dataset.color === v);
          });
        }
        colorsRefresh();
        if (window.WidgetColors) WidgetColors.extend(wrap, { make: function(hex) {
          var b = button("", function() {
            change(function(c) {
              c[key] = hex;
            });
            colorsRefresh();
          });
          b.className = "bc-swatch";
          b.style.backgroundColor = hex;
          b.dataset.color = hex.toLowerCase();
          return b;
        } });
      }
      colors("배경색", "bg");
      colors("글자색", "fg");
      function step(container, label, key, min, max, index) {
        var box = element("label", null, "bc-step");
        if (label) box.appendChild(element("span", label));
        var input = document.createElement("input");
        input.type = "number";
        input.min = min;
        input.max = max;
        input.step = "1";
        var v = index == null ? cfg[key] : (cfg.m || [0, 0, 0, 0])[index];
        input.value = v == null ? "" : v;
        function update(value) {
          var n = value === "" ? null : Math.max(min, Math.min(max, Math.round(Number(value) || 0)));
          input.value = n == null ? "" : n;
          change(function(c) {
            if (index != null) {
              c.m = (c.m || [0, 0, 0, 0]).slice();
              c.m[index] = n || 0;
            } else if (n == null || key !== "fs" && n === 0) delete c[key];
            else c[key] = n;
          });
        }
        box.appendChild(button("−", function() {
          update((Number(input.value) || (min === 8 ? 16 : 0)) - 1);
        }));
        box.appendChild(input);
        box.appendChild(button("+", function() {
          update((Number(input.value) || (min === 8 ? 16 : 0)) + 1);
        }));
        box.appendChild(element("span", "px"));
        input.addEventListener("input", function() {
          update(input.value);
        });
        container.appendChild(box);
      }
      step(section("글자 크기"), "", "fs", 8, 40, null);
      var size = section("단추 크기");
      step(size, "너비", "w", 0, 9999, null);
      step(size, "높이", "h", 0, 9999, null);
      var margin = section("빈틈 (margin)");
      step(margin, "위", "m", 0, 60, 0);
      step(margin, "아래", "m", 0, 60, 2);
      step(margin, "왼", "m", 0, 60, 3);
      step(margin, "오른", "m", 0, 60, 1);
      var fit = element("label", null, "bc-section bc-controls"), check = document.createElement("input");
      check.type = "checkbox";
      check.checked = DATA._opts.fit !== false;
      check.onchange = function() {
        undo.push(snapshot());
        redo = [];
        DATA._opts = Object.assign({}, DATA._opts, { fit: check.checked });
        save("_opts", DATA._opts);
        apply(document);
      };
      fit.appendChild(check);
      fit.appendChild(document.createTextNode("어울림 모드 (주변 단추 자동 재배치)"));
      panel.appendChild(fit);
      var footer = element("div", null, "bc-footer");
      footer.appendChild(button("기본으로", function() {
        undo.push(snapshot());
        redo = [];
        clearTimeout(saveTimer);
        save(id, null);
        applyOne(btn);
        render();
      }));
      footer.appendChild(button("닫기", closePanel));
      panel.appendChild(footer);
    }
    render();
    clamp(panel, Math.min(rect.right + 8, innerWidth - panel.offsetWidth - 6), rect.top);
  }
  var KCODE = { Enter: "↩", NumpadEnter: "↩", Tab: "⇥", Space: "␣", Backspace: "⌫", Delete: "⌦", ArrowLeft: "←", ArrowRight: "→", ArrowUp: "↑", ArrowDown: "↓", Minus: "-", Equal: "=", Comma: ",", Period: ".", Slash: "/", Backquote: "`", BracketLeft: "[", BracketRight: "]", Semicolon: ";", Quote: "'", Backslash: "\\" };
  function keyCombo(e) {
    var k = KCODE[e.code] || (/^Key[A-Z]$/.test(e.code) ? e.code.slice(3) : /^Digit\d$/.test(e.code) ? e.code.slice(5) : /^F\d{1,2}$/.test(e.code) ? e.code : null);
    if (!k) return null;
    var m = (e.ctrlKey ? "⌃" : "") + (e.altKey ? "⌥" : "") + (e.shiftKey ? "⇧" : "") + (e.metaKey ? "⌘" : "");
    if (!/^F\d/.test(k) && !/[⌘⌥⌃]/.test(m)) return null;
    return m + k;
  }
  function normKey(c) {
    c = String(c || "");
    var m = "⌃⌥⇧⌘".split("").filter(function(x) {
      return c.indexOf(x) >= 0;
    }).join("");
    return m + c.replace(/[⌃⌥⇧⌘]/g, "");
  }
  Object.keys(KEYS).forEach(function(k) {
    KEYS[k] = normKey(KEYS[k]);
  });
  var RESERVED = ["⌘Q", "⌘W", "⌘H", "⌘M", "⌘C", "⌘V", "⌘X", "⌘A", "⇧⌘Z", "⌘,", "⌘␣"], kundo = [], kpanel = null, kstop = null;
  function builtinKeys() {
    var out = {};
    Array.prototype.forEach.call(document.querySelectorAll("[title]"), function(el) {
      var m = /\(([⌃⌥⇧⌘]+[^)\s]{1,3})\)/.exec(el.title);
      if (m) out[m[1].replace(/[⌃⌥⇧⌘]+/, function(x) {
        return "⌃⌥⇧⌘".split("").filter(function(c) {
          return x.indexOf(c) >= 0;
        }).join("");
      })] = el.title.replace(/\s*\(.*$/, "").trim() || el.title;
    });
    return out;
  }
  function setKey(id, combo, noUndo) {
    var old = KEYS[id] || null;
    if (combo) KEYS[id] = combo;
    else delete KEYS[id];
    if (!noUndo && old !== (combo || null)) kundo.push([[id, old]]);
    try {
      window.webkit.messageHandlers.btnCustom.postMessage({ op: "kset", wid, id, combo: combo || null });
    } catch (_) {
      try {
        localStorage.setItem("btnKeys:" + wid, JSON.stringify(KEYS));
      } catch (e2) {
      }
    }
  }
  function nameOf(id) {
    var f = null;
    Array.prototype.forEach.call(document.querySelectorAll("button,[role=button],.chip,.btn,[data-btn-id]"), function(x) {
      if (!f && !ui(x) && isBtn(x) === x && btnId(x) === id) f = x;
    });
    return f ? visible(f) || id : id;
  }
  function closeKey() {
    if (kstop) {
      kstop();
      kstop = null;
    }
    if (kpanel) {
      kpanel.remove();
      kpanel = null;
    }
  }
  function openKey(el) {
    var btn = isBtn(el);
    if (!btn) return;
    closeMenu();
    closePanel();
    closeKey();
    injectStyle();
    var id = btnId(btn), nm = visible(btn) || id, pend = null;
    kpanel = document.createElement("div");
    kpanel.id = "bc-keys";
    kpanel.dataset.bcUi = "1";
    kpanel.className = "bc-panelbox";
    kpanel.style.cssText = "position:fixed;z-index:2147483200;left:50%;top:18%;transform:translateX(-50%);width:min(340px,92vw);padding:16px;border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.28);background:var(--bc-bg,#fff);color:var(--bc-fg,#222);font:13px/1.5 sans-serif;box-sizing:border-box";
    var head = document.createElement("div");
    head.style.cssText = "display:flex;justify-content:space-between;align-items:center;margin-bottom:10px";
    var t = document.createElement("strong");
    t.textContent = "⌨️ 단축키 지정 — 「" + nm + "」";
    head.appendChild(t);
    var x = document.createElement("button");
    x.type = "button";
    x.textContent = "×";
    x.style.cssText = "cursor:pointer;border:1px solid #ccc;border-radius:6px;background:transparent;color:inherit;padding:2px 9px";
    x.onclick = closeKey;
    head.appendChild(x);
    kpanel.appendChild(head);
    var big = document.createElement("div");
    big.style.cssText = "font:700 24px sans-serif;text-align:center;padding:10px 0";
    kpanel.appendChild(big);
    var msg = document.createElement("div");
    msg.style.cssText = "min-height:40px;margin-bottom:10px";
    kpanel.appendChild(msg);
    var acts = document.createElement("div");
    acts.style.cssText = "display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px";
    kpanel.appendChild(acts);
    var foot = document.createElement("div");
    foot.style.cssText = "display:flex;gap:8px;justify-content:space-between";
    kpanel.appendChild(foot);
    function mk(parent, text, fn) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = text;
      b.style.cssText = "cursor:pointer;border:1px solid #ccc;border-radius:8px;background:transparent;color:inherit;padding:6px 12px;margin:0";
      b.onclick = fn;
      parent.appendChild(b);
      return b;
    }
    function paint(m) {
      big.textContent = KEYS[id] || "(없음)";
      msg.textContent = m == null ? "" : m;
      acts.textContent = "";
      applyTips();
    }
    mk(foot, "지우기", function() {
      setKey(id, null);
      pend = null;
      paint("지웠습니다 · ⌘Z 로 되돌릴 수 있습니다");
    });
    mk(foot, "닫기", closeKey);
    function ask(c, other) {
      pend = c;
      paint(c + " 는 「" + other + "」 와 겹침 — 바꿀까요?");
      mk(acts, "바꾸기", function() {
        var grp = [];
        Object.keys(KEYS).forEach(function(k) {
          if (KEYS[k] === c && k !== id) {
            grp.push([k, KEYS[k]]);
            setKey(k, null, true);
          }
        });
        grp.push([id, KEYS[id] || null]);
        setKey(id, c, true);
        kundo.push(grp);
        pend = null;
        paint(c + " 로 지정했습니다 — 바로 쓸 수 있습니다");
      });
      mk(acts, "그대로 두기", function() {
        pend = null;
        paint("그대로 두었습니다");
      });
    }
    function onKey(e) {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (e.key === "Escape") {
        closeKey();
        return;
      }
      if (e.isComposing || /^(Meta|Alt|Control|Shift)/.test(e.key)) return;
      var c = keyCombo(e);
      if (!c) {
        paint("이 키는 쓸 수 없습니다 — ⌘·⌥·⌃ 중 하나와 함께 눌러 주세요 (F키는 단독 가능)");
        return;
      }
      if (c === "⌘Z") {
        var u = kundo.pop();
        if (u) {
          u.slice().reverse().forEach(function(x2) {
            setKey(x2[0], x2[1], true);
          });
          paint("되돌렸습니다");
        } else paint("되돌릴 것이 없습니다");
        return;
      }
      if (RESERVED.indexOf(c) >= 0) {
        paint(c + " 는 시스템·글 편집 키라 못 씁니다");
        return;
      }
      var other = null;
      Object.keys(KEYS).forEach(function(k) {
        if (!other && KEYS[k] === c && k !== id) other = nameOf(k);
      });
      if (!other) {
        var bk = builtinKeys()[c];
        if (bk) other = bk;
      }
      if (other) {
        ask(c, other);
        return;
      }
      setKey(id, c);
      paint(c + " 로 지정했습니다 — 바로 쓸 수 있습니다");
    }
    window.addEventListener("keydown", onKey, true);
    kstop = function() {
      window.removeEventListener("keydown", onKey, true);
    };
    document.body.appendChild(kpanel);
    paint("지정할 키를 누르세요 — ⌘·⌥·⌃ 중 하나와 함께 (F키는 단독 가능) · Esc 닫기 · ⌘Z 되돌리기");
  }
  function findBtn(id) {
    var f = null;
    Array.prototype.forEach.call(document.querySelectorAll('button,[role=button],input[type=button],.chip,.btn,[class*="btn"],[data-btn-id]'), function(x) {
      if (!f && !ui(x) && x.offsetParent !== null && isBtn(x) === x && btnId(x) === id) f = x;
    });
    return f;
  }
  window.addEventListener("keydown", function(e) {
    if (kpanel || e.isComposing || e.repeat) return;
    var c = keyCombo(e);
    if (!c) return;
    for (var id in KEYS) if (KEYS[id] === c) {
      var b = findBtn(id);
      if (b) {
        e.preventDefault();
        e.stopImmediatePropagation();
        b.click();
        return;
      }
    }
  }, true);
  var tipEl = null, tipFor = null;
  function hideTip() {
    if (tipEl) {
      tipEl.remove();
      tipEl = null;
    }
    if (tipFor) {
      if (tipFor.dataset.bcT != null) {
        tipFor.title = tipFor.dataset.bcT;
        delete tipFor.dataset.bcT;
      }
      tipFor = null;
    }
  }
  function applyTips() {
    hideTip();
  }
  document.addEventListener("mouseover", function(e) {
    var b = e.target && e.target.closest ? isBtn(e.target) : null;
    if (!b || ui(b)) return;
    var k = KEYS[btnId(b)];
    if (!k) return;
    if (tipFor === b) return;
    hideTip();
    var base = b.title || b.getAttribute("data-tip") || "";
    if (b.title) {
      b.dataset.bcT = b.title;
      b.title = "";
    }
    tipFor = b;
    tipEl = document.createElement("div");
    tipEl.dataset.bcUi = "1";
    tipEl.textContent = (base && base.indexOf(k) < 0 ? base + " · " : "") + k;
    tipEl.style.cssText = "position:fixed;z-index:2147483400;background:#2B2B2B;color:#fff;padding:6px 10px;border-radius:7px;font:12px/1.4 sans-serif;pointer-events:none;max-width:320px;animation:none";
    document.body.appendChild(tipEl);
    var r = b.getBoundingClientRect(), h = tipEl.offsetHeight;
    tipEl.style.left = Math.max(4, Math.min(r.left, innerWidth - tipEl.offsetWidth - 4)) + "px";
    tipEl.style.top = (r.top - h - 6 >= 4 ? r.top - h - 6 : r.bottom + 6) + "px";
  }, true);
  document.addEventListener("mouseout", function(e) {
    if (tipFor && !(e.relatedTarget && tipFor.contains(e.relatedTarget))) hideTip();
  }, true);
  window.addEventListener("mousedown", hideTip, true);
  window.addEventListener("scroll", hideTip, true);
  window.BtnKeys = { combo: keyCombo, keys: function() {
    return KEYS;
  }, set: function(id, c) {
    setKey(id, c);
  }, _set: function(o) {
    KEYS = o || {};
  }, open: openKey };
  window.BtnCustom = { open, apply, btnId, PULSE_K: 3, data: function() {
    return DATA;
  } };
  function nearMenu(x, y) {
    var list = document.querySelectorAll('[id*="menu" i],[class*="menu" i],[class*="pop" i],[id*="pop" i],[class*="ctx" i],[id*="ctx" i]'), best = null;
    Array.prototype.forEach.call(list, function(el) {
      if (ui(el) || el.offsetWidth < 40 || el.offsetHeight < 20) return;
      var s = getComputedStyle(el);
      if (s.position !== "fixed" && s.position !== "absolute") return;
      if (s.visibility === "hidden" || s.display === "none") return;
      if (Array.from(el.children).filter(function(c) {
        return /^(DIV|BUTTON|LI|A|SPAN)$/.test(c.tagName);
      }).length < 2) return;
      var r = el.getBoundingClientRect();
      if (x < r.left - 14 || x > r.right + 14 || y < r.top - 14 || y > r.bottom + 14) return;
      if (!best || el.offsetWidth * el.offsetHeight < best.offsetWidth * best.offsetHeight) best = el;
    });
    return best;
  }
  function popup(node) {
    var candidates = [node].concat(node.querySelectorAll ? Array.from(node.querySelectorAll("*")) : []);
    return candidates.find(function(el) {
      var s = getComputedStyle(el);
      return (s.position === "fixed" || s.position === "absolute") && el.offsetWidth > 40 && Array.from(el.children).filter(function(c) {
        return /^(DIV|BUTTON|LI|A)$/.test(c.tagName);
      }).length >= 2;
    });
  }
  window.addEventListener("contextmenu", function(e) {
    var btn = isBtn(e.target);
    if (!btn) return;
    if (e.altKey) {
      e.preventDefault();
      e.stopPropagation();
      showMenu(btn, e.clientX, e.clientY);
      return;
    }
    var added = [], mo = new MutationObserver(function(records) {
      records.forEach(function(r) {
        r.addedNodes.forEach(function(n) {
          if (n.nodeType === 1 && !ui(n)) added.push(n);
        });
      });
    });
    mo.observe(document.body, { childList: true, subtree: true });
    setTimeout(function() {
      mo.disconnect();
      var found;
      added.some(function(n) {
        found = popup(n);
        return !!found;
      });
      if (!found) found = nearMenu(e.clientX, e.clientY);
      if (found) {
        var first = Array.from(found.children).find(function(c) {
          return /^(DIV|BUTTON|LI|A|SPAN)$/.test(c.tagName);
        });
        [["🎨 단추 모양 바꾸기", function() {
          open(btn);
        }], ["⌨️ 단축키 지정…" + (KEYS[btnId(btn)] ? "  (지금 " + KEYS[btnId(btn)] + ")" : ""), function() {
          openKey(btn);
        }]].forEach(function(it) {
          var row = document.createElement(first.tagName);
          row.className = first.className;
          row.dataset.bcUi = "1";
          row.textContent = it[0];
          row.style.cursor = "pointer";
          row.addEventListener("click", function() {
            it[1]();
            try {
              document.body.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
            } catch (_) {
            }
          });
          found.appendChild(row);
        });
        var rect = found.getBoundingClientRect();
        if (rect.bottom > innerHeight) found.style.top = Math.max(0, rect.top - (rect.bottom - innerHeight) - 6) + "px";
      } else if (!e.defaultPrevented) showMenu(btn, e.clientX, e.clientY);
    }, 90);
  }, true);
  document.addEventListener("mousedown", function(e) {
    if (menu && !menu.contains(e.target)) closeMenu();
  }, true);
  window.addEventListener("keydown", function(e) {
    if (e.key === "Escape") {
      closeMenu();
      if (panel) closePanel();
    }
  }, true);
  window.addEventListener("blur", closeMenu);
  function start() {
    apply(document);
    var mo = new MutationObserver(function(records) {
      if (!records.some(function(r) {
        return !ui(r.target) && Array.from(r.addedNodes).concat(Array.from(r.removedNodes)).some(function(n) {
          return n.nodeType === 1 && !ui(n);
        });
      })) return;
      clearTimeout(observerTimer);
      observerTimer = setTimeout(function() {
        apply(document);
      }, 120);
    });
    mo.observe(document.body, { childList: true, subtree: true });
  }
  if (document.body) start();
  else document.addEventListener("DOMContentLoaded", start, { once: true });
})();
(function() {
  if (window.WidgetColors) return;
  var LIST = (window.__CUSTOM_COLORS || []).slice(), hosts = [], lastOp = 0, HEX = /^#[0-9a-f]{6}$/i;
  function post(m) {
    m.wid = window.__BTN_WID;
    try {
      window.webkit.messageHandlers.btnCustom.postMessage(m);
      return true;
    } catch (e) {
      return false;
    }
  }
  var WC = window.WidgetColors = {
    list: function() {
      return LIST.slice();
    },
    _set: function(arr) {
      LIST = (arr || []).slice();
      hosts = hosts.filter(function(h) {
        return h.host.isConnected;
      });
      hosts.forEach(paint);
    },
    add: function(hex) {
      hex = String(hex || "").toUpperCase();
      if (!HEX.test(hex)) return;
      if (LIST.indexOf(hex) < 0) LIST.push(hex);
      lastOp = Date.now();
      post({ op: "cadd", hex });
      hosts.forEach(paint);
    },
    remove: function(hex) {
      LIST = LIST.filter(function(c) {
        return c !== hex;
      });
      lastOp = Date.now();
      post({ op: "cdel", hex });
      hosts.forEach(paint);
    },
    undo: function() {
      lastOp = 0;
      post({ op: "cundo" });
    },
    extend: function(host, opts) {
      hosts = hosts.filter(function(h2) {
        return h2.host !== host && h2.host.isConnected;
      });
      var h = { host, opts };
      hosts.push(h);
      paint(h);
      post({ op: "clist" });
    }
  };
  function menu(x, y, hex) {
    var old = document.getElementById("wc-menu");
    if (old) old.remove();
    var m = document.createElement("div");
    m.id = "wc-menu";
    m.setAttribute("data-bc-ui", "1");
    m.style.cssText = "position:fixed;z-index:2147483600;background:#fff;color:#222;border:1px solid #ccc;border-radius:8px;box-shadow:0 6px 20px rgba(0,0,0,.2);padding:4px;font:13px sans-serif;animation:none";
    function row(t, fn) {
      var r = document.createElement("div");
      r.textContent = t;
      r.style.cssText = "padding:7px 14px;cursor:pointer;border-radius:5px";
      r.onmouseenter = function() {
        r.style.background = "#f4f1ef";
      };
      r.onmouseleave = function() {
        r.style.background = "";
      };
      r.onclick = function(e) {
        e.stopPropagation();
        m.remove();
        fn();
      };
      m.appendChild(r);
    }
    row("🗑 이 색 지우기 (" + hex + ")", function() {
      WC.remove(hex);
    });
    row("↩ 방금 색 추가·지우기 되돌리기 (⌘Z)", function() {
      WC.undo();
    });
    document.body.appendChild(m);
    m.style.left = Math.min(x, innerWidth - m.offsetWidth - 6) + "px";
    m.style.top = Math.min(y, innerHeight - m.offsetHeight - 6) + "px";
    setTimeout(function() {
      document.addEventListener("mousedown", function f(e) {
        if (!m.contains(e.target)) {
          m.remove();
          document.removeEventListener("mousedown", f, true);
        }
      }, true);
    }, 0);
  }
  function paint(h) {
    var host = h.host;
    if (!host.isConnected) return;
    Array.prototype.slice.call(host.children).forEach(function(c) {
      if (c.hasAttribute && c.hasAttribute("data-wc")) c.remove();
    });
    LIST.forEach(function(hex) {
      var el = h.opts.make(hex);
      if (!el) return;
      el.setAttribute("data-wc", "1");
      el.title = hex + " · 추가한 색 — 오른쪽 마우스: 지우기";
      el.addEventListener("contextmenu", function(e) {
        e.preventDefault();
        e.stopPropagation();
        menu(e.clientX, e.clientY, hex);
      });
      host.appendChild(el);
    });
    var plus = h.opts.make("#FFFFFF");
    if (!plus) return;
    plus.setAttribute("data-wc", "1");
    plus.title = "＋ 색 추가 — 색을 골라 이 팔레트에 새 칸으로 저장";
    plus.textContent = "＋";
    plus.style.backgroundColor = "";
    plus.style.border = "1.5px dashed #999";
    plus.style.cursor = "pointer";
    plus.style.display = "inline-flex";
    plus.style.alignItems = "center";
    plus.style.justifyContent = "center";
    plus.style.color = "#666";
    plus.style.font = "bold 14px sans-serif";
    plus.style.fontSize = "16px";
    plus.style.lineHeight = "1";
    plus.style.textIndent = "0";
    var inp = document.createElement("input");
    inp.type = "color";
    inp.value = "#D97757";
    inp.style.cssText = "position:absolute;opacity:0;width:0;height:0;pointer-events:none";
    plus.style.position = plus.style.position || "relative";
    plus.appendChild(inp);
    plus.onclick = function(e) {
      e.preventDefault();
      e.stopPropagation();
      try {
        inp.showPicker ? inp.showPicker() : inp.click();
      } catch (x) {
        inp.click();
      }
    };
    inp.addEventListener("change", function() {
      WC.add(inp.value);
    });
    host.appendChild(plus);
  }
  window.addEventListener("keydown", function(e) {
    if (!(e.metaKey || e.ctrlKey) || e.shiftKey || e.key.toLowerCase() !== "z") return;
    if (Date.now() - lastOp > 6e4) return;
    if (!hosts.some(function(h) {
      return h.host.isConnected && h.host.offsetParent !== null;
    })) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    WC.undo();
  }, true);
})();
