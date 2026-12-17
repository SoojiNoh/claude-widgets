pass
import faulthandler as _fh; _FH_LOG = open("/tmp/qb-fault.log", "a"); _fh.enable(file=_FH_LOG, all_threads=True); __import__("os").dup2(_FH_LOG.fileno(), 2)
import json
import os
from pathlib import Path
import signal
import shutil
import tempfile
import threading

import tk_queue
import subprocess
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from math import ceil, cos, tau
from tkinter import filedialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

_TESTING = bool(os.environ.get("QB_FORCE")) or any(
    k.startswith("QB_") and k.endswith("_TEST") for k in os.environ) or bool(
    os.environ.get("QUICKBAR_IMG_TEST") or os.environ.get("QUICKBAR_HIDE_TEST"))
if _TESTING:
    import shutil
    os.environ["CLAUDE_HOOKS_TEST"] = "1"
    os.environ.setdefault("CLAUDE_HOOKS_OUTBOX", "/tmp/qb-test-outbox.json")
    os.environ.setdefault("QB_BOX", "/tmp/qb-test-box")
    os.environ.setdefault("QB_PIDFILE", "/tmp/qb-test.pid")
    if not os.environ.get("CLAUDE_HOOKS_CFG"):
        _tmp_cfg = "/tmp/qb-test-cfg.json"
        try:
            shutil.copyfile(
                os.path.expanduser("~/.claude/claude_hooks_sound.json"), _tmp_cfg)
        except Exception:
            pass
        os.environ["CLAUDE_HOOKS_CFG"] = _tmp_cfg

import entry_keys
from quickbar_attachments import DraftAttachments
_STARTED = time.time()
import app_identity
import gear_panel
import ui_chip
import esc_cancel
import sound_config as sc

_PRELOAD = ("send_ui", "quickbar_stt", "dictation_signal", "live_theme", "qb_targets", "popup_zoom", "win_drag", "edge_dock",
            "quickbar_codex", "delivery_log", "scroll_topics", "card_producer", "card_client", "topic_picker", "qb_topics",
            "custom_colors", "pulse_const", "cpu_cache", "focus_guard", "outbox_lock", "pending_asks", "ime_guard",
            "stt_shared", "screens", "qb_topics", "entry_keys", "mention_tags", "qb_mentions")
PRELOAD_FAIL = []
for _pm in _PRELOAD:
    try:
        __import__(_pm)
    except Exception as _pe:
        PRELOAD_FAIL.append((_pm, repr(_pe)[:80]))

PIDFILE = os.environ.get("QB_PIDFILE") or "/tmp/claude-quickbar.pid"

SLOT = int(sys.argv[sys.argv.index("--slot") + 1]) if "--slot" in sys.argv else 1
DRAFT_KEY = "quickbar-main" if SLOT == 1 else f"quickbar-{SLOT}"
DRAFT_FILE = Path(entry_keys._draft_path(DRAFT_KEY))
ATTACHMENTS = DraftAttachments(DRAFT_FILE.parent / "attachments" / DRAFT_KEY)

BASE_PIDFILE = PIDFILE

def slot_pidfile(n):
    return BASE_PIDFILE if n == 1 else BASE_PIDFILE[:-4] + f"-{n}.pid" if BASE_PIDFILE.endswith(".pid") \
        else f"{BASE_PIDFILE}-{n}"

if SLOT > 1:
    PIDFILE = slot_pidfile(SLOT)
REAL_BOX = os.path.expanduser("~/Documents/클로드_작업보관.nosync/비서함")
BOX = os.environ.get("QB_BOX") or REAL_BOX
if _TESTING and os.path.abspath(BOX) == os.path.abspath(REAL_BOX):
    raise SystemExit("시험 중에는 진짜 비서함에 쓰지 않습니다 — QB_BOX 로 사본을 주세요")
ROOM = os.environ.get("CLAUDE_ROOM", "")
ROOM_SID = os.environ.get("CLAUDE_ROOM_SID", "")
ROOM_LINK = "claude://claude.ai/epitaxy/" + ROOM
F = "Apple SD Gothic Neo"

_QB_HERE = os.path.dirname(os.path.abspath(__file__))
_QB_FILES = [os.path.abspath(__file__)] + [
    os.path.join(_QB_HERE, x) for x in
    ("entry_keys.py", "send_ui.py", "ui_chip.py", "sound_config.py", "quickbar_codex.py",
     "quickbar_attachments.py", "clip_image.py", "quickbar_stt.py", "stt/stt_helper", "ime_guard.py",
     "qb_topics.py", "mention_tags.py", "qb_mentions.py", "scroll_topics.py", "esc_cancel.py", "stt_shared.py", "topic_picker.py", "custom_colors.py", "popup_zoom.py",
     "win_drag.py", "live_theme.py", "dictation_signal.py", "delivery_log.py", "card_producer.py", "card_client.py", "focus_guard.py", "screens.py")]
_qb_pid = sc.alive_pid(PIDFILE, os.path.basename(__file__)) if SLOT == 1 else None
if _qb_pid == os.getpid():
    _qb_pid = None
if _qb_pid and sc.stale_window(_qb_pid, *_QB_FILES):

    _ok, _why = (True, "")
    try:
        _ok, _why = sc.can_restart([DRAFT_KEY], hidden_pid=_qb_pid)
    except Exception:
        _ok = True
    if os.environ.get("QB_FORCE_KILL"):
        _ok = True
    if _ok:

        try:
            os.kill(_qb_pid, signal.SIGTERM)
        except OSError:
            _qb_pid = None
        if _qb_pid:
            for _ in range(30):
                time.sleep(0.1)
                try:
                    os.kill(_qb_pid, 0)
                except OSError:
                    break
            else:
                try:
                    os.kill(_qb_pid, signal.SIGKILL)
                    time.sleep(0.3)
                except OSError:
                    pass
        _qb_pid = None
if _qb_pid and not os.environ.get("QB_FORCE"):
    try:
        os.kill(_qb_pid, signal.SIGUSR1)
    except Exception:
        pass
    sys.exit(0)

def _is_qb1(args):
    pass
    t = args.split()
    return (len(t) >= 2 and os.path.basename(t[0]).startswith("python")
            and os.path.abspath(t[1]) == os.path.abspath(__file__) and "--slot" not in t)

if not _TESTING and SLOT == 1:
    _kill_ok = True
    try:
        _kill_ok = sc.can_restart("quickbar")[0]
    except Exception:
        pass
    _others = []
    for _line in subprocess.run(["ps", "-Axo", "pid=,args="], capture_output=True,
                                text=True).stdout.splitlines():
        _pid, _, _args = _line.strip().partition(" ")
        if _is_qb1(_args) and _pid.isdigit() and int(_pid) != os.getpid():
            _others.append(int(_pid))
    if _others and not _kill_ok:
        try:
            os.kill(_others[0], signal.SIGUSR1)
            open(PIDFILE, "w").write(str(_others[0]))
        except Exception:
            pass
        sys.exit(0)
    for _line in subprocess.run(["ps", "-Axo", "pid=,args="], capture_output=True,
                                text=True).stdout.splitlines():
        _pid, _, _args = _line.strip().partition(" ")
        if (_is_qb1(_args) and _pid.isdigit()
                and int(_pid) != os.getpid() and _kill_ok):
            _p = int(_pid)
            try:
                os.kill(_p, signal.SIGTERM)
            except OSError:
                continue
            for _ in range(30):
                time.sleep(0.1)
                try:
                    os.kill(_p, 0)
                except OSError:
                    break
            else:
                try:
                    os.kill(_p, signal.SIGKILL)
                except OSError:
                    pass
if not _TESTING or SLOT > 1:
    open(PIDFILE, "w").write(str(os.getpid()))

PROVIDER = {"now": "codex" if sc.load_cfg().get("quickbar_provider") == "codex" else "claude"}
CODEX_SENDING = {"on": False, "attachments": []}
ACCEPTED = {}
ACCEPTED_ACTIVE = set()
ACCEPTED_FILE = DRAFT_FILE.with_suffix(".accepted.json")
ACCEPTED_READ_OK = True
RESTORED_ACCEPTED = None
P = sc.THEMES["sky" if PROVIDER["now"] == "codex" else sc.get_window_theme("quickbar")]
BG, PREV, BORDER = P["bg"], P["preview"], P["border"]
TEXT, GREY, ACCENT = P["text"], P["grey"], P["accent"]

app_identity.name_me("🧐 비서방 빠른 입력")

import focus_guard
WARM = "warm" in sys.argv[1:]
root = tk.Tk()
app_identity.icon_me(root, "quickbar")
app_identity.dock_hidden(True)
if WARM or (_TESTING and not os.environ.get("QB_ALLOW_FOCUS")):
    pass
root.title("비서방 빠른 입력" + (f" {SLOT}" if SLOT > 1 else ""))
entry_keys.enable(root)

root.resizable(True, True)
root.minsize(360, 70)

def _chromeless():
    pass
    try:
        import AppKit
        root.update_idletasks()
        for w in AppKit.NSApp.windows():
            w.setStyleMask_(AppKit.NSWindowStyleMaskTitled
                            | AppKit.NSWindowStyleMaskResizable
                            | AppKit.NSWindowStyleMaskFullSizeContentView)
            w.setTitlebarAppearsTransparent_(True)
            w.setTitleVisibility_(1)
            for i in (0, 1, 2):
                b = w.standardWindowButton_(i)
                if b is not None:
                    b.setHidden_(True)
            w.setMovableByWindowBackground_(True)
    except Exception:
        pass
root.configure(bg=BORDER)
_sz = sc.load_cfg().get("quickbar_size")
W, H = (_sz if isinstance(_sz, list) and len(_sz) == 2 else [720, 92])
_fs = sc.load_cfg().get("quickbar_font") or 18
import screens
_sx, _sy, sw, sh = screens.cursor_area(root)
root.geometry(f"{W}x{H}+{_sx + (sw - W) // 2}+{_sy + int(sh * 0.26)}")

def _clamp_window(full=False):
    pass
    x, y, w, h = root.winfo_x(), root.winfo_y(), root.winfo_width(), root.winfo_height()
    ms = screens.cached() or [(0, 0, root.winfo_screenwidth(), root.winfo_screenheight())]
    nx, ny = screens.clamp_to_any(x, y, w, h, full=full, ms=ms)
    if (nx, ny) != (x, y):
        root.geometry(f"+{nx}+{ny}")

def _clamp_configure(e):
    if e.widget is root:
        root.after_idle(_clamp_window)

root.update_idletasks()
sc.keep_on_top(root, "quickbar")

LAYOUT = {"edit": None}
SHOTS = []
PULSE = {"job": None, "thumbs": []}
FILES = []
UNDO_SHOTS = []

content = tk.Canvas(root, bg=BG, highlightthickness=0, bd=0)
content_bar = tk.Scrollbar(root, orient="vertical", command=content.yview)
content.configure(yscrollcommand=content_bar.set)
content.pack(fill="both", expand=True, padx=2, pady=2)
card = tk.Frame(content, bg=BG)
_card_window = content.create_window(0, 0, anchor="nw", window=card)

def _content_fit(_e=None):
    width, height = content.winfo_width(), content.winfo_height()
    needed = card.winfo_reqheight()
    content.itemconfigure(_card_window, width=width, height=max(height, needed))
    content.configure(scrollregion=(0, 0, width, max(height, needed)))
    if needed > height:
        if not content_bar.winfo_manager():
            content_bar.pack(side="right", fill="y", before=content)
    else:
        content_bar.pack_forget()

content.bind('<Configure>', _content_fit)
card.bind('<Configure>', _content_fit)
content.bind('<MouseWheel>', lambda e: content.yview_scroll(int(-e.delta or 0), 'units'))

topbar = tk.Frame(card, bg=BG)
topbar.pack(fill="x", padx=(16, 12), pady=(6, 0))

last_lbl = tk.Label(topbar, text="", font=(F, 9), fg=GREY, bg=BG,
                    anchor="w", width=1)
slot_lbl = tk.Label(topbar, text="", font=(F, 10, "bold"), fg="white", bg=ACCENT, padx=6)

SLOT_PINK = "#E0457B"

def paint_slot():
    pass
    if SLOT > 1 or sc.load_cfg().get("quickbar_multi", False):
        slot_lbl.config(text="❶❷❸❹❺❻❼❽❾"[SLOT - 1] if 1 <= SLOT <= 9 else str(SLOT),
                        font=(F, 20, "bold"), padx=2, fg=SLOT_PINK, bg=BG)
        if not slot_lbl.winfo_manager():
            slot_lbl.pack(side="left", padx=(0, 6), before=last_lbl)
    else:
        slot_lbl.pack_forget()

last_lbl.pack(side="left", fill="x", expand=True)
paint_slot()
provider_var = tk.StringVar(value="Codex" if PROVIDER["now"] == "codex" else "Claude")
provider_select = ttk.Combobox(topbar, textvariable=provider_var, values=("Claude", "Codex"),
                              state="readonly", width=8, takefocus=False)
provider_select.pack(side="left", before=last_lbl, padx=(0, 6))
provider_select.bind("<<ComboboxSelected>>", lambda _e: set_provider(provider_var.get().lower()))

_gear = gear_panel.attach(root, topbar, P, win="quickbar")
_gear.pack(side="left", padx=(0, 8), after=provider_select)

WIN_BTN_BG, WIN_BTN_HOVER = "#FFFFFF", "#D97757"
WIN_BTN_FG, WIN_BTN_EDGE = "#2A2F35", "#C9CED3"

def _win_btn(kind):
    h = tkfont.Font(font=(F, 10, "bold")).metrics("linespace") + 6
    w = h + 8
    cv = tk.Canvas(topbar, width=w, height=h, bg=BG, highlightthickness=0, bd=0, cursor="pointinghand")
    cv.kind = kind

    def paint(fill=WIN_BTN_BG):
        cv.delete("all")
        ui_chip._round_rect(cv, 1, 1, w - 1, h - 1, 7, fill=fill, outline=WIN_BTN_EDGE if fill == WIN_BTN_BG else fill)
        ink = "white" if fill == WIN_BTN_HOVER else WIN_BTN_FG
        cx, cy, r = w / 2, h / 2, h / 2 - 5
        kw = dict(fill=ink, width=2, capstyle="round", arrowshape=(5, 6, 3))
        if cv.kind == "fold":
            cv.create_line(cx - r - 1, cy, cx + r - 3, cy, arrow="last", **kw)
            cv.create_line(cx + r + 1, cy - r, cx + r + 1, cy + r, fill=ink, width=2, capstyle="round")
        else:
            end = "last" if cv.kind == "mini" else "first"
            cv.create_line(cx - r - 1, cy - r, cx - 1.5, cy - 0.5, arrow=end, **kw)
            cv.create_line(cx + r + 1, cy + r, cx + 1.5, cy + 0.5, arrow=end, **kw)
    cv.paint = paint
    cv.bind("<Enter>", lambda e: paint(WIN_BTN_HOVER), add="+")
    cv.bind("<Leave>", lambda e: paint(), add="+")
    paint()
    return cv

min_btn = _win_btn("fold")
min_btn.pack(side="right", before=provider_select)
min_btn.bind("<Button-1>", lambda e: fold())
ui_chip.tip(min_btn, "오른쪽 탭으로 접기 (⌥→ · 입력칸이 비었거나 커서가 글 맨 끝일 때) — 화면 오른쪽 끝 탭으로 최소화 (글·첨부는 그대로)")
mini_btn = _win_btn("mini")
mini_btn.pack(side="right", padx=(10, 6), before=provider_select)
mini_btn.bind("<Button-1>", lambda e: mini_toggle())
ui_chip.tip(mini_btn, lambda: "원래 크기로" if MINI["on"] else "미니 모드 — 제목줄 단추가 다 보이는 가로 · 글 4줄 높이")

_LBL = {"full": "", "font": tkfont.Font(font=(F, 9))}
_lbl_cfg = last_lbl.config

def _lbl_fit(_e=None):
    full = _LBL["full"]
    room = last_lbl.winfo_width() - 4
    if room < 20:
        return
    f, shown = _LBL["font"], full
    if f.measure(full) > room:
        lo, hi = 0, len(full)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if f.measure(full[:mid] + "…") <= room:
                lo = mid
            else:
                hi = mid - 1
        shown = full[:lo] + "…"
    if shown != last_lbl.cget("text"):
        _lbl_cfg(text=shown)

def _lbl_text():
    pass
    return _LBL["full"]

def _lbl_config(*a, **kw):
    if "text" not in kw:
        return _lbl_cfg(*a, **kw)
    _LBL["full"] = kw.pop("text") or ""
    if a or kw:
        _lbl_cfg(*a, **kw)
    return _lbl_fit()

last_lbl.config = _lbl_config
ui_chip.tip(last_lbl, lambda: _LBL["full"]
            if "…" in (last_lbl.cget("text") or "") else "")
last_lbl.bind("<Configure>", _lbl_fit, add="+")

def _blur_mode():
    pass
    c = sc.load_cfg()
    if c.get("quickbar_hide_on_blur", False):
        return "hide"
    return "stay" if c.get("quickbar_fold_on_blur", True) is False else "fold"

_BLUR = {"fold": ("📑 눌리면 접힘", "다른 창을 누르면 오른쪽 끝 탭으로 접힙니다 (글·첨부 그대로)"),
         "stay": ("📌 떠 있기", "다른 곳을 눌러도 안 사라집니다"),
         "hide": ("📌 눌리면 숨기기", "다른 곳을 누르면 숨습니다")}

def _stay_on():
    return _blur_mode() != "hide"

def _stay_paint():
    m = _blur_mode()
    stay_btn.set_text(_BLUR[m][0])
    stay_btn.set_bg(ACCENT if m == "stay" else PREV)
    stay_btn.set_fg("white" if m == "stay" else TEXT)
    if "_topbar_fit" in globals():
        root.after_idle(_topbar_fit)

def _stay_toggle(_e=None):
    m = {"fold": "stay", "stay": "hide", "hide": "fold"}[_blur_mode()]
    sc._set("quickbar_hide_on_blur", m == "hide")
    sc._set("quickbar_fold_on_blur", m == "fold")
    _stay_paint()
    last_lbl.config(text=_BLUR[m][1])
    _dy_pin_sync()
    return "break"

def _dy_pin_sync():
    pass
    try:
        import AppKit
        root.update_idletasks()
        on = _blur_mode() == "stay"
        lv = sc._real_level("quickbar")
        w0, h0 = root.winfo_width(), root.winfo_height()
        for w in AppKit.NSApp.windows():
            fr = w.frame().size
            if abs(fr.width - w0) < 3 and abs(fr.height - h0) < 40:
                n = int(w.windowNumber())
                if on:
                    sc.DY_KEEP.add(n)
                    if w.isVisible() and w.level() < lv:
                        w.setLevel_(lv)
                else:
                    sc.DY_KEEP.discard(n)
    except Exception as ex:
        _qlog(f"떠 있기 앱양보 제외 못 함 — {ex!r}")

stay_btn = ui_chip.chip(topbar, "📌 떠 있기", ACCENT, "white", (F, 10, "bold"),
                        BG, padx=8, pady=2, radius=8, cursor="pointinghand")
stay_btn.bind("<Button-1>", _stay_toggle)
stay_btn.pack(side="right")
ui_chip.tip(stay_btn, lambda: _BLUR[_blur_mode()][1] + " — 누르면 바뀝니다")
_stay_paint()

thumbs = thumbs_card = tk.Frame(card, bg=BG)

divider = tk.Frame(card, bg=BG, height=9)
_div_line = tk.Frame(divider, bg="#E3C4B8", height=1)
_div_line.place(relx=.2, relwidth=.6, rely=.5)

def _div_layout(_e=None):
    pass
    try:
        w = divider.winfo_width()
        if w < 60:
            return
        cv = globals().get("_div_cv")
        if cv is None:
            cv = globals()["_div_cv"] = tk.Canvas(divider, bg=BG, highlightthickness=0, bd=0, height=3)
            cv.place(x=0, y=0, relwidth=1, relheight=1)
        cv.place(x=0, y=0, relwidth=1, relheight=1)
        cv.delete("all")
        x0, x1 = 16, w - 16
        n = 48
        seg = (x1 - x0) / n
        h = max(1, divider.winfo_height())
        y = h // 2
        for i in range(n):
            t = (i + .5) / n
            k = max(0.0, 1 - abs(t - .5) * 2) ** .6
            cv.create_line(x0 + i * seg, y, x0 + (i + 1) * seg + 1, y, fill=_mix(BG, "#D97757", .08 + .34 * k))
        _div_line.place_forget()
    except Exception:
        pass

divider.bind("<Configure>", _div_layout)
_THUMB_EXTRA = 0
_GROW = 0
_GROW_ANIM = {"id": None, "busy": False}
row = tk.Frame(card, bg=BG)
row.pack(fill="both", expand=True)

def _shade(c, k):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * (1 - k)), int(g * (1 - k)), int(b * (1 - k)))

SHADOWS = []

def _add_shadow(ref):
    layers = []
    for i, k in enumerate((.13, .07, .03)):
        f = tk.Frame(card, bg=_shade(BG, k), height=1)
        f.place(in_=ref, x=0, y=i + (0 if ref is row else 1), rely=(0.0 if ref is row else 1.0), relwidth=1.0, height=1)
        layers.append((f, k))
    SHADOWS.append(layers)
    return layers

try:
    _add_shadow(topbar)
    _add_shadow(row)
except Exception as _sh_ex:
    print(f"[quickbar] 그림자 못 그림 {_sh_ex!r}", file=sys.stderr, flush=True)

TARGET = {"now": sc.get_qb_target()}
target_btn = tk.Label(row, text=TARGET["now"]["emoji"] or "🧐", font=(F, 22),
                      bg=BG, cursor="pointinghand")
target_btn.pack(side="left", padx=(14, 8))

entwrap = tk.Frame(row, bg=BG)
ent = tk.Text(entwrap, font=(F, _fs), fg=TEXT, bg=BG, relief="flat", height=2,
              insertbackground=TEXT, highlightthickness=0, wrap="word",
              padx=4, pady=6, undo=True, autoseparators=True, maxundo=-1)
ent_sb = tk.Scrollbar(entwrap, orient="vertical", command=ent.yview, width=12)

def _ent_scroll(lo, hi):
    pass
    try:
        if float(lo) <= 0.0 and float(hi) >= 1.0:
            ent_sb.pack_forget()
        elif not ent_sb.winfo_manager():

            ent_sb.pack(side="right", fill="y", before=ent)
        ent_sb.set(lo, hi)
    except Exception:
        pass
    jp = globals().get("_jump_paint")
    if jp:
        jp(lo, hi)

ent.configure(yscrollcommand=_ent_scroll)
for _ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
    ent.bind(_ev, lambda e: (ent.yview_scroll(
        int(-1 * (getattr(e, "delta", 0) / 3 or
                  (-3 if getattr(e, "num", 0) == 4 else 3))), "units"), "break")[1])

def _mix(c1, c2, t):
    a = [int(c1[k:k + 2], 16) for k in (1, 3, 5)]; z = [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(a[k] + (z[k] - a[k]) * t) for k in range(3))

_JUMP = {}

def _jump_go(where, _e=None):
    pass
    ent.mark_set("insert", "1.0" if where == "top" else "end-1c")
    ent.focus_set()
    y0, y1 = ent.yview()[0], (0.0 if where == "top" else 1.0)

    def step(i=1, n=8):
        ent.yview_moveto(y0 + (y1 - y0) * (1 - (1 - i / n) ** 2))
        if i < n:
            root.after(25, step, i + 1, n)
        else:
            ent.see("insert")
    step()
    return "break"

_JBG, _JBG_HOVER = _mix(BG, "#D97757", .30), _mix(BG, "#D97757", .55)
_div_line.config(bg=_mix(BG, "#D97757", .35))
for _w, _side, _txt in (("top", "n", "⤒ 맨 위"), ("end", "s", "⤓ 맨 아래")):
    _b = ui_chip.chip(root, _txt, _JBG, TEXT, (F, 12, "bold"), BG, padx=16, pady=4, radius=9, cursor="pointinghand",
                      border=_mix(BG, "#D97757", .7))
    _b.bind("<Button-1>", lambda e, w=_w: _jump_go(w))
    _b.bind("<Enter>", lambda e: e.widget.set_bg(_JBG_HOVER))
    _b.bind("<Leave>", lambda e: e.widget.set_bg(_JBG))
    _JUMP[_w] = {"w": _b, "side": _side, "on": False, "t": 0.0}
try:
    import tkinter.font as _tkf
    _JH = max(_JUMP["top"]["w"].winfo_reqheight(), _tkf.Font(root=root, font=(F, 12, "bold")).metrics("linespace") + 2 * 4 + 8) + 6
except Exception:
    _JH = _JUMP["top"]["w"].winfo_reqheight() + 10

def _jump_fade(k, i=0, n=6):
    d = _JUMP[k]
    if not d["on"]:
        d["w"].place_forget()

def _jump_paint(lo, hi):
    lo, hi = float(lo), float(hi)
    for k, want in (("top", lo > 0.001), ("end", hi < 0.999)):
        d = _JUMP[k]
        if want == d["on"]:
            continue
        d["on"] = want
        if d.get("aid"):
            root.after_cancel(d["aid"])
        if want:
            if k == "top":
                d["w"].place(in_=entwrap, relx=1.0, x=-22, rely=0.0, y=-2, anchor="se")
            else:
                d["w"].place(in_=entwrap, relx=1.0, x=-22, rely=1.0, y=2, anchor="ne")
            tk.Misc.lift(d["w"])
            d["w"].update_idletasks()
            d["w"].event_generate("<Expose>")
        _jump_fade(k)

def _cmd_edge(d):
    pass
    for _b in (globals().get("MENT"), globals().get("TOPICS")):
        if _b is not None and _b.edge(d):
            return "break"
    return _jump_go("top" if d < 0 else "end")

ent.bind("<Command-Up>", lambda e: _cmd_edge(-1))
ent.bind("<Command-Down>", lambda e: _cmd_edge(1))

send_btn = ui_chip.chip(root, "전송", ACCENT, "white", (F, 11, "bold"), BG,
                        padx=14, pady=3, radius=8, cursor="pointinghand")
EDIT_SEND_BUTTON = send_btn
COUNTDOWN_BUTTON = ui_chip.chip(root, "↩ 보내기 취소 3", ACCENT, "white", (F, 15, "bold"), BG,
                                padx=23, pady=7, radius=11, cursor="pointinghand")
_send_base_text = send_btn.set_text
send_slot = tk.Frame(topbar, bg=BG, width=send_btn.winfo_reqwidth(), height=send_btn.winfo_reqheight())
send_slot.pack(side="right", padx=(4, 0), before=provider_select)
sendcol = send_slot

def _place_send_btn(anchor):
    send_btn.place(in_=anchor, relx=.5, rely=.5, anchor="center")
    tk.Misc.tkraise(send_btn)

_place_send_btn(send_slot)
attach_btn = ui_chip.chip(topbar, "📎 파일 첨부", PREV, TEXT, (F, 10, "bold"), BG,
                          padx=8, pady=3, radius=7, cursor="pointinghand")
attach_btn.pack(side="right", padx=(4, 0), before=provider_select)
ui_chip.tip(attach_btn, "파일 여러 개를 골라 이 Mac에서 열 수 있게 전달합니다. 폴더는 첨부할 수 없습니다.")
HINT_TEXT = "⌘Enter 전송 · Enter 줄바꿈 · Esc 닫기"
ui_chip.tip(send_btn, HINT_TEXT)
entwrap.pack(side="left", fill="both", expand=True, pady=max(10, _JH), padx=(0, 4))
ent.pack(side="left", fill="both", expand=True)

from stt_shared import stt_tail, new_segment, AniText, enter_commits

def _restore_lost(w, old):
    pass
    try:
        new = w.get("1.0", "end-1c")
    except Exception:
        return ""
    if not old or len(new) >= len(old):
        return ""
    i = 0
    while i < len(new) and new[i] == old[i]:
        i += 1
    n = len(old) - len(new)
    if old[i + n:] != new[i:]:
        return ""
    lost = old[i:i + n]
    try:
        at = len(w.get("1.0", "insert"))
        w.insert(f"1.0 + {i}c", lost)
        w.mark_set("insert", f"1.0 + {at + (n if at >= i else 0)}c")
    except Exception:
        return ""
    return lost

CARET_F = os.path.join(os.environ.get("CLAUDE_DRAFT_DIR") or os.path.expanduser("~/.claude/drafts"), f"{DRAFT_KEY}.caret.json")

def _save_now(*_a):
    pass
    try:
        if PEND["on"]:
            return
        _finish_marked_draft()
        if not _draft_save():
            return
        t = ent.get("1.0", "end-1c")
        if t.strip():
            try:
                sel = list(ent.tag_ranges("sel"))
                st = {"t": time.time(), "text": t, "ins": ent.index("insert"),
                      "sel": [str(x) for x in sel], "y": ent.yview()[0]}
                os.makedirs(os.path.dirname(CARET_F), exist_ok=True)
                json.dump(st, open(CARET_F, "w"), ensure_ascii=False)
            except Exception:
                pass
    except Exception:
        pass

def _restore_caret():
    pass
    try:
        st = json.load(open(CARET_F))
    except Exception:
        return
    if time.time() - st.get("t", 0) > 600 or st.get("text") != ent.get("1.0", "end-1c"):
        return
    try:
        ent.mark_set("insert", st["ins"])
        ent.tag_remove("sel", "1.0", "end")
        if len(st.get("sel") or []) == 2:
            ent.tag_add("sel", *st["sel"])
        ent.yview_moveto(st.get("y", 0))
        ent.see("insert") if not st.get("sel") else None
        _qlog(f"커서·선택·스크롤 되살림 {st['ins']} sel={st.get('sel')} y={st.get('y'):.2f}")
    except Exception as ex:
        _qlog(f"커서 되살리기 실패 {ex}")

import atexit as _atexit
import signal as _signal
_atexit.register(_save_now)

def _shutdown(*_a):
    stop = globals().get("_stt_stop")
    try:
        if stop:
            stop()
    finally:
        _save_now()
        os._exit(0)

for _sig in (_signal.SIGTERM, _signal.SIGINT, _signal.SIGHUP):
    try:
        _signal.signal(_sig, _shutdown)
    except Exception:
        pass
try:
    import entry_keys as _ek
    _ek.click_commits_ime(ent)

    root.after(400, _restore_caret)
    if os.environ.get("QB_CARET_TEST") == "set":
        def _ct():
            ent.delete("1.0", "end"); ent.insert("1.0", "가나다라마바사\n둘째 줄 글자")
            ent.mark_set("insert", "2.2"); ent.tag_add("sel", "1.1", "1.4"); _qlog("시험 커서 2.2 선택 1.1-1.4")
        root.after(1200, _ct)
    if os.environ.get("QB_CARET_TEST") == "check":
        root.after(1500, lambda: _qlog(f"시험 확인 insert={ent.index('insert')} sel={[str(x) for x in ent.tag_ranges('sel')]}"))

    HIST = {"i": 0, "items": None, "home": None, "edits": {}, "shown": None}

    def _hist_items(limit=50, cur=""):
        pass
        import glob
        sent, seen = [], set()
        for r in ACCEPTED.values():
            c = dict(r["composition"])
            if (c.get("text") or "").strip() or c.get("shots") or c.get("files"):
                sent.append((r["at"], c, "sent"))
                seen.add((c.get("text") or "").strip())
        for fp in sorted(glob.glob(os.path.join(BOX, "*_사장님_빠른입력.md")), reverse=True)[:limit]:
            try:
                body = open(fp, encoding="utf-8").read().split("\n", 2)[-1].strip()
                at = time.mktime(time.strptime(os.path.basename(fp)[:15], "%Y%m%d_%H%M%S"))
            except (OSError, ValueError):
                continue

            if body and not any(k and body.startswith(k) for k in seen) and body not in seen:
                sent.append((at, {"text": body}, "sent"))
                seen.add(body)
        sent.sort(key=lambda r: r[0], reverse=True)
        sent = sent[:limit]

        def nz(t):
            return "".join((t or "").split())

        def part_of(a, b):
            return bool(a) and len(b) >= len(a) and b.startswith(a[:-1] if len(a) > 1 else a)
        sent_n = [nz((c.get("text") or "")) for _t, c, _k in sent]
        cur_n = nz(cur)
        kept, kept_n = [], []
        for t, txt in sorted(_ek.draft_history(DRAFT_KEY, limit=50), key=lambda r: r[0], reverse=True):
            n = nz(txt)
            if (not n or any(part_of(n, s) for s in sent_n) or (cur_n and part_of(n, cur_n))
                    or any(part_of(n, k) or part_of(k, n) for k in kept_n)):
                continue
            kept.append((t, {"text": txt}, "draft"))
            kept_n.append(n)
        return sent + kept[:10]

    def _hist_key(sn):
        return (sn.get("text", ""), tuple(sn.get("shots", [])), tuple(sn.get("files", [])), tuple(sn.get("topics", [])), tuple(sn.get("mentions", [])))

    def _hist_paint():
        n, i = len(HIST["items"] or []), HIST["i"]
        undo_btn.set_text(f"↩ 지난 글 {i}/{n}" if i else "↩ 지난 글")
        undo_btn.set_fg(GREY if (i and i >= n) else TEXT)
        fwd_btn.set_fg(TEXT if i else GREY)
        root.after_idle(_topbar_fit)

    def _hist_tip(older):
        n, i = len(HIST["items"] or []), HIST["i"]
        if older:
            if i and i >= n:
                return "더 지난 글 없음"
            return (f"지금 {i}/{n} · " + time.strftime("%m/%d %H:%M", time.localtime(HIST["items"][i - 1][0])) + (" 사라진 초안" if HIST["items"][i - 1][2] == "draft" else " 에 보낸 글") + " — 누르면 더 지난 글"
                    if i else "지난 글 불러오기 (⌘⇧Z) — 누를 때마다 한 칸씩 더 옛 글. 쓰던 글은 따로 보관됩니다")
        return "더 최근 글로 — 맨 끝은 불러오기 전에 쓰던 글" if i else "앞선 글 없음 — 지금이 쓰던 글입니다"

    def _hist_go(step):
        if PEND["on"] or CODEX_SENDING["on"]:
            return "break"
        cur = _pend_snap()
        if HIST["i"] == 0 or HIST["items"] is None or HIST["shown"] is None:
            if step < 0:
                last_lbl.config(text="앞선 글이 없습니다 — 지금이 쓰던 글입니다")
                return "break"
            HIST.update(i=0, items=[x for x in _hist_items(cur=cur["text"]) if (x[1].get("text") or "").strip() != cur["text"].strip()],
                        home=cur, edits={})
        elif _hist_key(cur) != HIST["shown"]:
            HIST["edits"][HIST["i"]] = cur
        items = HIST["items"]
        j = HIST["i"] + step
        if j > len(items) or j < 0:
            last_lbl.config(text="되살릴 지난 글이 없습니다" if not items else "더 지난 글 없음")
            _hist_paint()
            return "break"
        sn = HIST["home"] if j == 0 else (HIST["edits"].get(j) or items[j - 1][1])
        HIST["i"] = j
        DRAFT["paused"] += 1
        try:
            ent.delete("1.0", "end")
        finally:
            DRAFT["paused"] -= 1
        _pend_put(dict(sn))
        HELD["text"] = ""
        HIST["shown"] = _hist_key(_pend_snap())
        if j == 0:
            HIST["shown"] = None
            last_lbl.config(text="↩ 쓰던 글로 돌아왔습니다")
        else:
            last_lbl.config(text=f"↩ 지난 글 {j}/{len(items)} · " + ("📝 사라진 초안 " if items[j - 1][2] == "draft" else "") + time.strftime("%m/%d %H:%M", time.localtime(items[j - 1][0]))
                            + (" (고치던 그대로)" if j in HIST["edits"] else "") + " — 「앞선 글」로 돌아갑니다")
        _hist_paint()
        return "break"

    def _restore_draft(_e=None):
        return _hist_go(1)

    def _newer_draft(_e=None):
        return _hist_go(-1)

    def _hist_sent():
        pass
        home, i = HIST["home"], HIST["i"]
        HIST.update(i=0, items=None, home=None, edits={}, shown=None)
        _hist_paint()
        if i and home and ((home.get("text") or "").strip() or home.get("shots") or home.get("files")):
            _pend_put(dict(home))
            HELD["text"] = ""
            last_lbl.config(text="↩ 불러오기 전에 쓰던 글을 되살렸습니다")

    def _clip_on():
        v = sc.load_cfg().get("quickbar_clip")
        return False if v is None else bool(v)

    def _clip_save(_e=None):

        return

    def _clip_toggle(_e=None):
        on = not _clip_on()
        sc._set("quickbar_clip", on)
        clip_btn.set_text("📋 자동저장 켬" if on else "📋 자동저장 끔")
        clip_btn.set_bg(ACCENT if on else PREV)
        last_lbl.config(text="클립보드 자동저장을 "
                             + ("켰습니다 — 글자마다 클립보드에 들어갑니다"
                                if on else "껐습니다"))
        return "break"

    clip_btn = ui_chip.chip(topbar, "📋 자동저장 켬" if _clip_on() else "📋 자동저장 끔",
                            ACCENT if _clip_on() else PREV,
                            "white" if _clip_on() else TEXT, (F, 10, "bold"), BG,
                            padx=8, pady=3, radius=8, cursor="pointinghand")
    clip_btn.bind("<Button-1>", _clip_toggle)

    STT = {"proc": None, "start": None, "end": None}
    ent.tag_configure("stt", foreground=GREY)
    ANI = AniText(ent)

    def _stt_on():
        v = sc.load_cfg().get("quickbar_stt")
        return True if v is None else bool(v)

    def _stt_open():
        pass
        for m in ("stt_s", "stt_e"):
            ent.mark_set(m, "insert")
            ent.mark_gravity(m, "left")
        STT["start"], STT["end"] = "stt_s", "stt_e"
        STT["rendered"] = ""
        ANI.reset()

    def _stt_put(text, gap=None):
        pass
        if not text or not STT.get("proc"):
            return
        now = time.time()
        if STT["start"] is None:
            _stt_open()
        prev = STT.get("raw") or ""
        fresh = new_segment(prev, text, (now - STT.get("t", now)) if gap is None else gap)
        moved = ent.compare("insert", "!=", "stt_e")
        edited = ent.get("stt_s", "stt_e") != STT.get("rendered", "")
        if fresh or moved or edited:
            ANI.closed("stt_s", "stt_e") if not (moved or edited) else ANI.forget()
            ent.tag_remove("stt", "stt_s", "stt_e")
            if fresh and not moved and not edited and ent.get("stt_e - 1c", "stt_e").strip():
                ent.insert("stt_e", " ")
            ent.edit_separator()
            _stt_open()
            STT["done"] = "" if fresh else prev
        STT["raw"], STT["t"] = text, now
        tail = stt_tail(text, STT.get("done"))
        ent.replace("stt_s", "stt_e", tail, ("stt",))
        ent.mark_set("stt_e", f"stt_s + {len(tail)}c")
        STT["rendered"] = tail
        ent.see("insert")
        ANI.seen(tail, now)
        ANI.arm(_stt_ani)

    def _stt_ani():
        pass
        if STT["start"] is None or not STT.get("proc"):
            return False
        cut = ANI.hit()
        if cut is None:
            return False
        ANI.erase("stt_s", "stt_e", cut)
        STT["start"] = STT["end"] = None
        STT["done"] = STT.get("raw") or STT.get("done") or ""
        last_lbl.config(text="🎙️ 「아니」 — 방금 구를 지웠습니다 (⌘Z 되살리기)")
        root.after(400, _save_now)
        return True

    def _stt_commit(_e=None):
        pass
        if STT["start"] is None:
            return None
        if _stt_ani():
            return "break"
        ANI.closed("stt_s", "stt_e")
        ent.tag_remove("stt", "1.0", "end")
        end = STT["end"] or STT["start"]
        try:
            if ent.get(f"{end} - 1c", end).strip():
                ent.insert(end, " ")
                end = ent.index(f"{end} + 1c")
            ent.mark_set("insert", end)
            ent.edit_separator()
        except Exception:
            pass
        STT["start"] = STT["end"] = None
        STT["done"] = STT.get("raw") or STT.get("done") or ""
        _save_now()
        _clip_save()
        return "break"

    def _stt_cancel(_e=None):
        if STT["start"] is not None:
            if ent.get("stt_s", "stt_e") == STT.get("rendered", ""):
                ent.delete("stt_s", "stt_e")
        _stt_stop()
        return "break"

    def _stt_stop():
        session = STT.get("proc")
        if not session:
            return
        STT["proc"] = None
        session.stop()
        STT.update(start=None, end=None, done="", raw="", rendered="")
        mic_btn.set_text("🎙️ 받아쓰기")
        mic_btn.set_bg(PREV)
        last_lbl.config(text="받아쓰기 종료")
        try:
            ent.tag_remove("stt", "1.0", "end")
            ent.edit_separator()
            ent.config(autoseparators=True)
            _draft_save()
        except Exception:
            pass

    def _stt_start():
        from quickbar_stt import SpeechSession
        helper = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "stt", "stt_helper")
        if not os.access(helper, os.X_OK):
            last_lbl.config(text="⚠️ 받아쓰기 도우미가 없습니다")
            return
        ent.edit_separator()
        ent.config(autoseparators=False)
        STT.update(start=None, end=None, done="", raw="", rendered="")
        session = SpeechSession(helper)
        STT["proc"] = session
        mic_btn.set_text("🎙️ 시작 중…")
        mic_btn.set_bg(ACCENT)
        last_lbl.config(text="받아쓰기 시작 중 · 마이크와 음성 인식 확인")

        def handle(kind, txt):
            if STT.get("proc") is not session:
                return False
            if kind in ("partial", "final"):
                _stt_put(txt)
                if kind == "final":
                    _stt_commit()
                    STT["done"] = STT["raw"] = ""
            elif kind == "status" and txt == "듣는 중":
                mic_btn.set_text("🎙️ 듣는 중…")
                last_lbl.config(text="🎙️ 말씀하세요 — Enter·Space 로 확정, Esc 로 취소")
            elif kind == "error":
                _stt_stop()
                last_lbl.config(text="⚠️ " + txt)
                return False
        _q, _begin = tk_queue.reader(root, handle, lambda: STT.get("proc") is session)
        threading.Thread(target=session.run, args=(_q,), daemon=True, name="quickbar-speech").start()
        _begin()

    def _stt_toggle(_e=None):
        if STT.get("proc"):
            _stt_stop()
            return "break"
        if not SHOWN["vis"] or PEND["on"]:
            return "break"
        if not _stt_on():
            last_lbl.config(text="받아쓰기가 설정에서 꺼져 있습니다")
            return "break"
        _stt_start()
        return "break"

    URGENT = {"on": False}

    def _urgent_toggle(_e=None):
        URGENT["on"] = not URGENT["on"]
        urg_btn.set_text("⚡ 우선 켬" if URGENT["on"] else "⚡ 우선")
        urg_btn.set_bg("#D97757" if URGENT["on"] else PREV)
        root.after_idle(_topbar_fit)
        _draft_save()
        return "break"

    NEWVER = {"btn": None}

    def _do_restart(_e=None):
        if PEND["on"] or CODEX_SENDING["on"]:
            last_lbl.config(text="↩ 보내는 중입니다 — 몇 초 뒤에 다시 눌러 주세요")
            return "break"
        _stt_stop()
        if not _draft_save():
            return "break"
        _save_now()
        me = os.path.abspath(__file__)
        ok, why = sc.restart_window(me, draft_keys=[DRAFT_KEY], force=True)
        if ok:
            root.after(300, lambda: os._exit(0))
        else:
            last_lbl.config(text=f"⚠️ 새 버전으로 못 바꿨습니다 — {why}")
        return "break"

    def _watch_code():
        try:
            if any(sc.code_changed(f, _STARTED) for f in _QB_FILES):
                if NEWVER["btn"] is None:
                    b = ui_chip.chip(topbar, "🔄 새 버전 업데이트", "#E5484D", "white",
                                     (F, 10, "bold"), BG, padx=8, pady=3, radius=8,
                                     cursor="pointinghand")
                    b.bind("<Button-1>", _do_restart)
                    b.pack(side="right", padx=(6, 0), before=provider_select)
                    NEWVER["btn"] = b
                    root.after_idle(_topbar_fit)
        except Exception:
            pass
        root.after(5000, _watch_code)

    root.after(4000, _watch_code)

    urg_btn = ui_chip.chip(topbar, "⚡ 우선", PREV, TEXT, (F, 10, "bold"), BG,
                           padx=8, pady=3, radius=8, cursor="pointinghand")
    urg_btn.bind("<Button-1>", _urgent_toggle)
    urg_btn.pack(side="right", padx=(6, 4))

    mic_btn = ui_chip.chip(topbar, "🎙️ 받아쓰기", PREV, TEXT, (F, 10, "bold"), BG,
                           padx=8, pady=3, radius=8, cursor="pointinghand")
    mic_btn.bind("<Button-1>", _stt_toggle)
    mic_btn.pack(side="right", padx=(6, 4))
    try:
        import dictation_signal
        dictation_signal.register(ent, _stt_toggle)
    except Exception:
        pass
    ent.bind("<space>", lambda e: _stt_commit(e) if STT["start"] is not None else None,
             add="+")

    enter_commits(ent, lambda: STT["start"] is not None and STT.get("proc") is not None, _stt_commit)
    ent.bind("<Escape>", lambda e: _stt_cancel(e) if STT["start"] is not None else None,
             add="+")

    fwd_btn = ui_chip.chip(topbar, "앞선 글 ↪", PREV, GREY, (F, 10, "bold"), BG,
                           padx=8, pady=3, radius=8, cursor="pointinghand")
    fwd_btn.bind("<Button-1>", _newer_draft)
    fwd_btn.pack(side="right", padx=(6, 4))
    ui_chip.tip(fwd_btn, lambda: _hist_tip(False))
    undo_btn = ui_chip.chip(topbar, "↩ 지난 글", PREV, TEXT, (F, 10, "bold"), BG,
                            padx=8, pady=3, radius=8, cursor="pointinghand")
    undo_btn.bind("<Button-1>", _restore_draft)
    undo_btn.pack(side="right", padx=(6, 4))
    ui_chip.tip(undo_btn, lambda: _hist_tip(True))
    root.bind("<Command-Shift-z>", _restore_draft)
except Exception:
    pass

more_btn = ui_chip.chip(topbar, "⋯", PREV, TEXT, (F, 10, "bold"), BG,
                        padx=8, pady=3, radius=7, cursor="pointinghand")
ui_chip.tip(more_btn, "자리가 모자라 접힌 단추들")

_OPT = [(stay_btn, lambda: _stay_toggle())]
for _nm, _fn in (("urg_btn", "_urgent_toggle"), ("mic_btn", "_stt_toggle"), ("fwd_btn", "_newer_draft"), ("undo_btn", "_restore_draft")):
    if _nm in globals():
        _OPT.append((globals()[_nm], globals()[_fn]))
_OPT_KEEP = [c for c, _f in (_OPT[2:3] + _OPT[4:5] + _OPT[3:4] + _OPT[1:2] + _OPT[0:1])]
_FIT = {"key": None}

def _chip_text(c):
    try:
        return [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"][0]
    except Exception:
        return "?"

def _topbar_need():
    pass
    ws = [c for c in topbar.pack_slaves() if c not in (last_lbl, more_btn)] + [c for c, _f in _OPT if not c.winfo_manager()]
    return sum(c.winfo_reqwidth() + 10 for c in ws)

def _topbar_fit(_e=None):
    avail = topbar.winfo_width()
    if avail < 60:
        return
    opts = [c for c, _f in _OPT]
    fixed = sum(c.winfo_reqwidth() + 10 for c in topbar.pack_slaves() if c not in opts and c not in (last_lbl, more_btn))
    room = avail - fixed
    short = "📎" if room < more_btn.winfo_reqwidth() + 10 else "📎 파일 첨부"
    if _chip_text(attach_btn) != short:
        attach_btn.set_text(short)
        provider_select.configure(width=5 if short == "📎" else 8)
        return root.after_idle(_topbar_fit)
    keep = list(_OPT_KEEP)
    if sum(c.winfo_reqwidth() + 10 for c in keep) > room:
        room -= more_btn.winfo_reqwidth() + 10
        keep, used = [], 0
        for c in _OPT_KEEP:
            if used + c.winfo_reqwidth() + 10 > room:
                break
            keep.append(c); used += c.winfo_reqwidth() + 10
    key = tuple(id(c) for c in opts if c in keep)
    if key == _FIT["key"]:
        return
    _FIT["key"] = key
    for c in opts + [more_btn]:
        c.pack_forget()
    if len(keep) < len(opts):
        more_btn.pack(side="right", padx=(6, 0), before=provider_select)
    for c in opts:
        if c in keep:
            c.pack(side="right", padx=(6, 4))

def _more_menu(e=None):
    m = tk.Menu(root, tearoff=0)
    for c, fn in _OPT:
        if not c.winfo_manager():
            m.add_command(label=_chip_text(c), command=fn)
    m.tk_popup(more_btn.winfo_rootx(), more_btn.winfo_rooty() + more_btn.winfo_height())
    return "break"

more_btn.bind("<Button-1>", _more_menu)
topbar.bind("<Configure>", _topbar_fit, add="+")

def twin_note(title):
    pass
    try:
        rows = sc.qb_same_name(title)
        if len(rows) < 2:
            return ""
        sid = sc.qb_target_sid(title)
        st = {r["sid"]: (r.get("status") or "idle") for r in rows}.get(sid, "")
        kor = {"idle": "쉬는 중", "busy": "일하는 중"}.get(st, st or "상태 모름")
        return f"  ·  ⚠️ 같은 이름 {len(rows)}개 — {sid[:8]}({kor})로 보냄"
    except Exception:
        return ""

def paint_target():
    pass
    t = TARGET["now"]
    try:
        if PROVIDER["now"] == "codex":
            target_btn.config(text="◉")
            base = _lbl_text().split("  ·  보낼 곳:")[0]
            last_lbl.config(text=base + "  ·  보낼 곳: Codex · 맥북 코덱스 비서")
            return
        target_btn.config(text=t["emoji"] or "🧐")
        base = _lbl_text().split("  ·  보낼 곳:")[0]
        emo = (t["emoji"] + " ") if t["emoji"] else ""
        last_lbl.config(text=f'{base}  ·  보낼 곳: {emo}{t["title"][:24]}'
                             + twin_note(t["title"]))
    except Exception:
        pass

def set_target(title):
    if PEND["on"]:
        return
    _finish_marked_draft()
    TARGET["now"] = sc.set_qb_target(title)
    paint_target()
    _draft_save()

def _provider_theme():
    pass
    global P, BG, PREV, BORDER, TEXT, GREY, ACCENT
    key = "sky" if PROVIDER["now"] == "codex" else sc.get_window_theme("quickbar")
    new = sc.THEMES[key]
    if new != P:
        import live_theme
        live_theme.apply(root, live_theme.build_map(P, new))
        P = new
        BG, PREV, BORDER = P["bg"], P["preview"], P["border"]
        TEXT, GREY, ACCENT = P["text"], P["grey"], P["accent"]
        if "_TYPING_OUTLINE" in globals():
            _sync_typing_outline()
        if globals().get("TOPICS"):
            TOPICS.pal = P
            TOPICS.paint()
            if globals().get("MENT"):
                MENT.pal = P
                MENT.paint()
        for _ls in globals().get("SHADOWS", []):
            for _f, _k in _ls:
                try:
                    _f.config(bg=_shade(BG, _k))
                except Exception:
                    pass
    if "_THEME" in globals():
        _THEME["k"] = key

def set_provider(name, save=True):
    name = "codex" if str(name).lower() == "codex" else "claude"
    if globals().get("PEND", {}).get("on"):
        provider_var.set("Codex" if PROVIDER["now"] == "codex" else "Claude")
        last_lbl.config(text="보내기 취소 후 보낼 곳을 바꿔 주세요")
        return "break"
    if name != PROVIDER["now"]:
        _finish_marked_draft()
    PROVIDER["now"] = name
    provider_var.set("Codex" if name == "codex" else "Claude")
    if save:
        sc._set("quickbar_provider", name)
    _provider_theme()
    paint_target()
    _draft_save()
    ent.focus_set()
    return "break"

def provider_tab(_e=None):

    if globals().get("TOPICS") and (TOPICS.is_open() or (globals().get("MENT") and MENT.is_open())):
        return "break"
    return set_provider("claude" if PROVIDER["now"] == "codex" else "codex")

def cycle_target(step):
    pass
    if PROVIDER["now"] == "codex":
        return "break"
    favs = sc.get_qb_favs()
    if not favs:
        return "break"
    names = [f["title"] for f in favs]
    try:
        i = names.index(TARGET["now"]["title"])
    except ValueError:
        i = 0
    set_target(names[(i + step) % len(names)])
    return "break"

def open_targets(_e=None):
    if PROVIDER["now"] == "codex":
        last_lbl.config(text="Codex · 맥북 코덱스 비서로 보냅니다 · Tab으로 Claude 전환")
        return "break"
    import qb_targets
    qb_targets.pick(root, P, on_pick=set_target,
                    on_manage=lambda: qb_targets.manage(
                        root, P, on_done=lambda: set_target(
                            TARGET["now"]["title"])))
    return "break"

ICON = {"pptx": "📊", "ppt": "📊", "xlsx": "📈", "xls": "📈", "csv": "📈",
        "pdf": "📕", "docx": "📄", "doc": "📄", "hwp": "📄", "hwpx": "📄",
        "txt": "📄", "md": "📄", "zip": "🗜", "mp4": "🎬", "mov": "🎬",
        "mp3": "🎵", "m4a": "🎵", "wav": "🎵"}

def _open_attachment(path):
    if os.path.exists(path):
        subprocess.Popen(["open", "--", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        last_lbl.config(text="⚠️ 이 첨부 파일을 찾을 수 없습니다")

def drop_file(path):
    pass
    if path in FILES:
        FILES.remove(path)
        paint_thumbs()
        last_lbl.config(text=(f"📎 파일 {len(FILES)}개" if FILES else ""))
        _save_now()

BIG = {"win": None, "i": 0}

def show_big(i):
    pass
    if not SHOTS:
        return
    BIG["i"] = i = max(0, min(i, len(SHOTS) - 1))
    path = SHOTS[i]
    try:
        from PIL import ImageTk as _IT
        im = _open_preview_image(path)
    except Exception:
        last_lbl.config(text="⚠️ 이 그림은 못 엽니다 — " + os.path.basename(path))
        return
    bx, by, sw, sh = screens.area(root)
    im.thumbnail((int(sw * 0.8), int(sh * 0.75)))
    ph = _IT.PhotoImage(im)

    w = BIG["win"]
    if w is None or not w.winfo_exists():
        w = tk.Toplevel(root)
        BIG["win"] = w
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#111111")
        w.attributes("-alpha", 0.0)
        w.bind("<Escape>", lambda _e: close_big())
        w.bind("<Left>", lambda _e: show_big(BIG["i"] - 1))
        w.bind("<Right>", lambda _e: show_big(BIG["i"] + 1))
        w.bind("<Button-1>", lambda _e: close_big())

        def _fade(a=0.0):
            if not w.winfo_exists() or a > 1.0:
                return
            w.attributes("-alpha", min(a, 1.0))
            w.after(16, lambda: _fade(a + 0.12))
        w.after(1, _fade)
    for c in w.winfo_children():
        c.destroy()

    body = tk.Frame(w, bg="#111111")
    body.pack(fill="both", expand=True, padx=16, pady=14)
    head = tk.Frame(body, bg="#111111")
    head.pack(fill="x", pady=(0, 10))
    tk.Label(head, text=f"{i + 1}/{len(SHOTS)} · {os.path.basename(path)}",
             font=(F, 11), fg="#DDDDDD", bg="#111111").pack(side="left")
    xb = tk.Label(head, text="✕", font=(F, 13, "bold"), fg="#DDDDDD",
                  bg="#111111", cursor="pointinghand")
    xb.bind("<Button-1>", lambda _e: close_big())
    xb.pack(side="right")
    pic = tk.Label(body, image=ph, bg="#111111")
    pic.image = ph
    pic.pack()

    if len(SHOTS) > 1:
        nav = tk.Frame(body, bg="#111111")
        nav.pack(pady=(10, 0))
        for lab, step in (("◀ 이전", -1), ("다음 ▶", 1)):
            b = tk.Label(nav, text=lab, font=(F, 11), fg="#DDDDDD", bg="#2A2A2A",
                         padx=12, pady=5, cursor="pointinghand")
            b.bind("<Button-1>",
                   lambda _e, st=step: (show_big(BIG["i"] + st), "break")[1])
            b.pack(side="left", padx=6)

    w.update_idletasks()
    ww, hh = w.winfo_reqwidth(), w.winfo_reqheight()
    w.geometry(f"{ww}x{hh}+{bx + (sw - ww) // 2}+{by + max(20, (sh - hh) // 2)}")
    w.deiconify()
    w.lift()
    sc.keep_on_top(w, "quickbar")
    w.focus_set()

def close_big(_e=None):
    w = BIG["win"]
    if w is not None and w.winfo_exists():
        w.destroy()
    BIG["win"] = None
    try:
        ent.focus_set()
    except Exception:
        pass
    return "break"

def _open_preview_image(path):
    from PIL import Image
    try:
        return Image.open(path)
    except OSError:
        if not os.path.isfile(path):
            raise

        with tempfile.TemporaryDirectory(prefix="qb-preview-") as scratch:
            preview = Path(scratch) / "preview.png"
            subprocess.run(["/usr/bin/sips", "-s", "format", "png", path, "--out", str(preview)],
                           capture_output=True, check=True, timeout=10)
            with Image.open(preview) as image:
                return image.copy()

THUMB_SQ = 56
HOVER = {"win": None}

def _hover_hide(_e=None):
    w = HOVER["win"]
    HOVER["win"] = None
    if w is not None:
        try:
            w.destroy()
        except Exception:
            pass

def _hover_show(lb, path):
    pass
    _hover_hide()
    try:
        from PIL import ImageTk as _IT
        im = _open_preview_image(path)
        im.thumbnail((320, 320))
        ph = _IT.PhotoImage(im)
    except Exception:
        return
    w = tk.Toplevel(root)
    HOVER["win"] = w
    w.overrideredirect(True)
    w.attributes("-topmost", True)
    w.configure(bg=BORDER)
    pic = tk.Label(w, image=ph, bg=BG, bd=0)
    pic.image = ph
    pic.pack(padx=1, pady=1)
    w.update_idletasks()
    x, y = lb.winfo_rootx(), lb.winfo_rooty() - w.winfo_reqheight() - 6
    if y < 0:
        y = lb.winfo_rooty() + lb.winfo_height() + 6
    w.geometry(f"+{x}+{y}")
    try:
        sc.keep_on_top(w, "quickbar")
    except Exception:
        pass

def thumb_size(width, height, k=1.0):
    scale = min(220 * k / max(1, width), 120 * k / max(1, height))
    return max(1, round(width * scale)), max(1, round(height * scale))

def fit_thumbs():
    global _THUMB_EXTRA
    extra = thumbs.winfo_reqheight() + 8 + 11 if SHOTS or FILES else 0
    if extra != _THUMB_EXTRA:
        _THUMB_EXTRA = extra
        if LAYOUT["edit"] is None:
            root.minsize(360, 70)
            root.geometry(f"{W}x{H + extra + _GROW}")

def paint_thumbs():
    pass
    try:
        snap = (ent.get("1.0", "end-1c"), ent.yview()[0], ent.index("insert"), ent.tag_ranges("sel"))
    except Exception:
        snap = None
    _paint_thumbs_raw()
    if snap is None:
        return

    def back():
        try:
            if ent.get("1.0", "end-1c") != snap[0] or str(ent.cget("state")) != "normal" and not PEND["on"]:
                return
            ent.yview_moveto(snap[1])
            ent.mark_set("insert", snap[2])
            if snap[3]:
                ent.tag_remove("sel", "1.0", "end"); ent.tag_add("sel", snap[3][0], snap[3][1])
        except Exception:
            pass
    root.after_idle(back)
    root.after(90, back)

def _paint_thumbs_raw():
    pass
    if "DRAFT" in globals():
        _draft_save()
    for w in thumbs.winfo_children():
        w.destroy()
    if not SHOTS and not FILES:
        thumbs.pack_forget()
        divider.pack_forget()
        fit_thumbs()
        return
    _use_bar = bool(globals().get("TOPICS") and TOPICS.on and "thumbs_bar" in globals())
    thumbs_bar.pack_forget() if "thumbs_bar" in globals() else None
    thumbs_card.pack_forget()
    globals()["thumbs"] = thumbs_bar if _use_bar else thumbs_card
    for w in thumbs.winfo_children():
        w.destroy()
    if _use_bar:
        thumbs.pack(side="right", anchor="n", padx=(10, 0), before=TOPICS.chips)
    else:
        thumbs.pack(fill="x", before=row, padx=(16, 16), pady=(8, 0))
    if _use_bar and globals().get("hint") is not None:
        divider.configure(height=5)
        divider.pack(fill="x", before=hint, pady=0)
    else:
        divider.configure(height=9)
        divider.pack(fill="x", before=row, pady=(2, 0))
    try:
        import popup_zoom
        k = popup_zoom.ratio()
    except (ImportError, AttributeError):
        k = 1.0
    canvas = tk.Canvas(thumbs, bg=BG, highlightthickness=0, height=1)
    bar = tk.Scrollbar(thumbs, orient="horizontal", command=canvas.xview)
    canvas.configure(xscrollcommand=bar.set, xscrollincrement=max(1, round(20 * k)))
    canvas.pack(fill="x")
    strip = tk.Frame(canvas, bg=BG)
    canvas.create_window((0, 0), window=strip, anchor="nw")

    def scroll(e):
        delta = getattr(e, "delta", 0)
        step = (-1 if delta > 0 else 1) * max(1, int(abs(delta) / 120))
        if getattr(e, "num", 0) in (4, 5):
            step = -1 if e.num == 4 else 1
        canvas.xview_scroll(step, "units")
        return "break"

    def bind_scroll(w):
        for event in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            w.bind(event, scroll)
        for child in w.winfo_children():
            bind_scroll(child)

    def layout_strip(_e=None):
        canvas.configure(scrollregion=canvas.bbox("all"), height=strip.winfo_reqheight())
        _cw = canvas.winfo_width()
        if _use_bar:
            _cw = max(60, min(strip.winfo_reqwidth(), TOPICS.bar.winfo_width() - 200))
            canvas.configure(width=_cw)
        if strip.winfo_reqwidth() > _cw:
            bar.pack(fill="x")
        else:
            bar.pack_forget()
        root.after_idle(fit_thumbs)

    PULSE["thumbs"] = []
    for i, path in enumerate(list(SHOTS)):
        cell = tk.Frame(strip, bg=BG)
        cell.pack(side="left", padx=(0, 8))
        try:
            from PIL import Image as _I, ImageTk as _IT
            from PIL import ImageOps as _IO
            im = _open_preview_image(path)
            im = _IO.fit(im.convert("RGB"), (round(THUMB_SQ * k),) * 2, _I.Resampling.LANCZOS)
            ph = _IT.PhotoImage(im)
        except Exception:
            lb = tk.Label(cell, text=f"🖼 {os.path.basename(path)}", bg=BG, fg=TEXT, cursor="pointinghand")
            lb.pack(side="left", padx=(0, 15))
            lb.bind("<Button-1>", lambda _e, p=path: _open_attachment(p))
        else:
            lb = tk.Label(cell, image=ph, bg=BG, cursor="pointinghand", highlightthickness=2, highlightbackground=BG, highlightcolor=BG, bd=0)
            lb.image = ph
            PULSE["thumbs"].append(lb)
            lb.bind("<Button-1>", lambda _e, k=i: show_big(k))
            filename = os.path.basename(path)
            lb.bind("<Enter>", lambda _e, l=lb, p=path: _hover_show(l, p), add="+")
            lb.bind("<Leave>", _hover_hide, add="+")
            lb.bind("<Button-1>", _hover_hide, add="+")
            lb.pack()
        x = tk.Label(cell, text="✕", font=(F, 10), fg=GREY, bg=BG,
                     cursor="pointinghand")
        x.bind("<Button-1>", lambda e, p=path: drop_shot(p))
        x.place(relx=1.0, x=0, y=0, anchor="ne")
    if SHOTS:
        tk.Label(strip, text=f"그림 {len(SHOTS)}장", font=(F, 10), fg=GREY,
                 bg=BG).pack(side="left", padx=4)
    for path in list(FILES):
        ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
        chip = tk.Frame(strip, bg=PREV, highlightthickness=1,
                        highlightbackground=BORDER)
        chip.pack(side="left", padx=(0, 8))
        icon = ICON.get(ext, "📎") if os.path.exists(path) else "⚠️"
        name = tk.Label(chip, text=f"{icon} {os.path.basename(path)}",
                        font=(F, 11), fg=TEXT, bg=PREV, cursor="pointinghand")
        name.pack(side="left", padx=(8, 4), pady=3)
        name.bind("<Button-1>", lambda _e, p=path: _open_attachment(p))
        xx = tk.Label(chip, text="✕", font=(F, 10), fg=GREY, bg=PREV,
                      cursor="pointinghand")
        xx.bind("<Button-1>", lambda e, p=path: drop_file(p))
        xx.pack(side="left", padx=(0, 7))
    bind_scroll(canvas)
    if PULSE["thumbs"]:
        _pulse_kick()
    strip.bind("<Configure>", layout_strip)
    canvas.bind("<Configure>", layout_strip)
    layout_strip()

def _setup_chrome():
    pass
    _chromeless()
    import win_drag
    win_drag.enable_move(root, (card, row))
    return win_drag.add_resize_grip(root, card, GREY, BG, min_w=360, min_h=70,
                                    on_resize=lambda *_a: remember_size(user=True))

def drop_shot(path):
    pass
    if path in SHOTS:
        SHOTS.remove(path)
        UNDO_SHOTS.append(("빼기", path))
        del UNDO_SHOTS[:-20]
        paint_thumbs()

_grip = _setup_chrome()
root.bind('<Configure>', _clamp_configure, add='+')

X0, Y0 = _sx + (sw - W) // 2, _sy + int(sh * 0.26)

SHOWN = {"at": 0.0, "focused": False, "vis": False}
_WATCHING = {}
SEND_AGAIN = {"ok": False}

def _qlog(m):
    try:
        with open("/tmp/qb-test.log" if _TESTING else "/tmp/claude-quickbar.log", "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} [{SLOT}] {m}\n")
    except Exception:
        pass

def remember_size(_e=None, user=False):
    pass
    global W, H
    if MINI["on"] and user and not _TESTING:
        MINI["on"] = False
        sc._set("quickbar_mini", False)
        _mini_paint()
    if _TESTING or _GROW_ANIM["busy"] or LAYOUT["edit"] is not None or MINI["on"]:
        return
    try:
        w, h = root.winfo_width(), root.winfo_height() - _THUMB_EXTRA - _GROW
        if w > 200 and h > 50 and [w, h] != [W, H]:
            W, H = w, h
            sc._set("quickbar_size", [w, h])
    except Exception:
        pass

def _want_grow():
    pass
    try:
        import tkinter.font as _tf
        root.update_idletasks()
        lines = ent.count("1.0", "end-1c", "displaylines")
        lines = (lines[0] if isinstance(lines, tuple) else lines or 0) + 1
        ls = _tf.Font(font=ent.cget("font")).metrics("linespace")
        need_ent = lines * ls + 2 * int(ent.cget("pady")) + 4
        chrome = root.winfo_height() - ent.winfo_height()
        base = H + _THUMB_EXTRA
        cap = int(screens.area(root)[3] * 0.6)
        return max(0, min(cap, chrome + need_ent) - base)
    except Exception:
        return _GROW

_MANUAL = {"txt": None}
_DRAG = {}

def auto_grow(_e=None, animate=True):
    global _GROW
    if _DRAG.get("zone") or LAYOUT["edit"] is not None or MINI["on"]:
        return
    if _MANUAL["txt"] is not None:
        if ent.get("1.0", "end-1c") == _MANUAL["txt"]:
            return
        _MANUAL["txt"] = None
    if _GROW_ANIM["id"]:
        root.after_cancel(_GROW_ANIM["id"]); _GROW_ANIM["id"] = None
    want = _want_grow()
    h0 = root.winfo_height()
    h1 = H + _THUMB_EXTRA + want
    _GROW = want
    if h0 == h1:
        return
    x, y, w = root.winfo_x(), root.winfo_y(), root.winfo_width()
    steps = 6 if animate else 1
    _GROW_ANIM["busy"] = True

    def step(i=1):
        hh = round(h0 + (h1 - h0) * (1 - (1 - i / steps) ** 2))
        root.geometry(f"{w}x{hh}+{x}+{y}")
        if i < steps:
            _GROW_ANIM["id"] = root.after(25, step, i + 1)
        else:
            _GROW_ANIM["id"] = None
            root.update_idletasks()
            _GROW_ANIM["busy"] = False
            ent.see("insert")
    step()

ent.bind("<KeyRelease>", lambda e: root.after_idle(auto_grow), add="+")
ent.bind("<<Paste>>", lambda e: root.after(30, auto_grow), add="+")
ent.bind("<Configure>", lambda e: None if _GROW_ANIM["busy"] else root.after_idle(auto_grow, None, False), add="+")

MINI = {"on": False, "back": None}

def _mini_size():
    pass
    root.update_idletasks()
    ls = tkfont.Font(font=ent.cget("font")).metrics("linespace")
    extra = thumbs.winfo_reqheight() + 8 + 11 if thumbs.winfo_manager() else 0
    h = card.winfo_reqheight() + 4 - extra + (4 - int(ent.cget("height"))) * ls
    return max(360, _topbar_need() + 28 + 4 + 70), max(70, h)

def _mini_paint():
    mini_btn.kind = "big" if MINI["on"] else "mini"
    mini_btn.paint()

def _resize_to(w, h, after=None):
    pass
    if _GROW_ANIM["id"]:
        root.after_cancel(_GROW_ANIM["id"])
    x, y, w0, h0 = root.winfo_x(), root.winfo_y(), root.winfo_width(), root.winfo_height()
    _GROW_ANIM["busy"] = True

    def step(i=1, n=8):
        k = 1 - (1 - i / n) ** 2
        root.geometry(f"{round(w0 + (w - w0) * k)}x{round(h0 + (h - h0) * k)}+{x}+{y}")
        if i < n:
            _GROW_ANIM["id"] = root.after(25, step, i + 1)
        else:
            _GROW_ANIM.update(id=None, busy=False)
            if after:
                after()
    step()

def mini_toggle(_e=None):
    global W, H, _GROW
    if PEND["on"] or LAYOUT["edit"] is not None:
        return "break"
    if MINI["on"]:
        W, H = MINI["back"] or [720, 92]
    else:
        MINI["back"] = [W, H]
        W, H = _mini_size()
    MINI["on"] = not MINI["on"]
    sc._set("quickbar_mini", MINI["on"])
    _GROW = 0
    _MANUAL["txt"] = None
    _mini_paint()
    _resize_to(W, H + _THUMB_EXTRA, None if MINI["on"] else auto_grow)
    return "break"

FOLD = {"on": False, "busy": False, "geo": None, "tab": None, "gen": 0}
TAB_W, TAB_H, TAB_GAP = 170, 30, 6
_AMAX = {"v": 1.0}

def _fade(win, a0, a1, done=None, i=1, n=8, alive=None):
    pass
    if alive is not None and not alive():
        return
    try:
        win.attributes("-alpha", (a0 + (a1 - a0) * i / n) * _AMAX["v"])
    except tk.TclError:
        return
    if i < n:
        root.after(25, _fade, win, a0, a1, done, i + 1, n, alive)
    elif done:
        done()

def _tab_area():
    pass
    try:
        import AppKit
        s0 = AppKit.NSScreen.screens()[0]
        vf, full = s0.visibleFrame(), s0.frame().size.height
        return int(vf.origin.x + vf.size.width), int(full - vf.origin.y - vf.size.height), int(full - vf.origin.y)
    except Exception:
        sx, sy, sw, sh = screens.area(root)
        return sx + sw, sy, sy + sh

def _tab_busy():
    pass
    out = []
    try:
        import AppKit
        import edge_dock as ED
        s0 = AppKit.NSScreen.screens()[0]
        vf, full = s0.visibleFrame(), s0.frame().size.height
        top = vf.origin.y + vf.size.height
        ask = None
        for i, p in enumerate(("~/.claude/ask_widget.json", "~/.claude/bookmark_widget.json")):
            try:
                c = json.load(open(os.path.expanduser(p), encoding="utf-8"))
            except (OSError, ValueError):
                c = {}
            dk = c.get("dock") or {}
            pre = dk.get("pre") or ({k: c[k] for k in "xywh"} if all(c.get(k) is not None for k in "xywh") else None)
            if not pre:
                continue
            r = ED.tab_rect("right", pre, vf)
            if i == 0:
                ask = r.origin.y
            if dk.get("side") == "right":
                out.append((r.origin.y, r.origin.y + r.size.height))
        bp = sc.load_cfg().get("badge_tab_pos") or {}
        by = bp["y"] if isinstance(bp.get("y"), (int, float)) else (ask if ask is not None else top - 24 - ED.TAB_H) - 6 - 30
        out.append((by, by + 30))
        return sorted((int(full - b), int(full - a)) for a, b in out)
    except Exception as ex:
        _qlog(f"다른 탭 자리 못 읽음 — {ex}")
        return out

def _tab_others(n):
    pass
    out = []
    for m in range(1, n):
        try:
            y = int(open(slot_pidfile(m) + ".folded").read().strip() or "x")
        except (OSError, ValueError):
            continue
        if sc.alive_pid(slot_pidfile(m), "quickbar.py"):
            out.append((y, y + TAB_H))
    return out

def _tab_y(n=None):
    pass
    n = n or SLOT
    right, top, bot = _tab_area()
    saved = (sc.load_cfg().get("quickbar_tab_y") or {}).get(str(n))
    y = int(saved) if isinstance(saved, (int, float)) else bot - TAB_H - 4 - (n - 1) * (TAB_H + TAB_GAP)
    y = min(max(y, top + 4), bot - TAB_H - 4)
    busy = _tab_busy() + _tab_others(n)
    for _ in range(60):
        hit = next((a for a, b in busy if a - TAB_GAP < y + TAB_H and b + TAB_GAP > y), None)
        if hit is None:
            break
        y = hit - TAB_GAP - TAB_H
    return int(min(max(y, top + 4), bot - TAB_H - 4))

def _tab_text():
    t = " ".join(ent.get("1.0", "end-1c").split())
    k = len(SHOTS) + len(FILES)
    no = "❶❷❸❹❺❻❼❽❾"[SLOT - 1] if 1 <= SLOT <= 9 else str(SLOT)
    n = len(ent.get("1.0", "end-1c").strip())
    return f"{no} " + ((t[:5] + ("…" if len(t) > 5 else "")) if t else "빠른비서") + (f" {n}자" if n else "") + (f" 📎{k}" if k else "")

def _tab_down(e):
    FOLD["drag"] = [e.y_root, FOLD["tab"].winfo_y(), False]

def _tab_drag(e):
    d = FOLD.get("drag")
    if not d or (not d[2] and abs(e.y_root - d[0]) < 4):
        return
    d[2] = True
    right, top, bot = _tab_area()
    FOLD["tab"].geometry(f"+{right - TAB_W}+{min(max(d[1] + e.y_root - d[0], top + 4), bot - TAB_H - 4)}")

def _tab_up(_e=None):
    d = FOLD.pop("drag", None)
    if d and d[2]:
        ys = dict(sc.load_cfg().get("quickbar_tab_y") or {})
        ys[str(SLOT)] = FOLD["tab"].winfo_y()
        sc._set("quickbar_tab_y", ys)
        _fold_mark(True, ys[str(SLOT)])
    else:
        unfold()
    return "break"

def _tab_reset():
    ys = dict(sc.load_cfg().get("quickbar_tab_y") or {})
    ys.pop(str(SLOT), None)
    sc._set("quickbar_tab_y", ys)
    if FOLD["on"]:
        FOLD["tab"].geometry(f"+{_tab_area()[0] - TAB_W}+{_tab_y()}")

def _tab_menu(e):
    m = tk.Menu(root, tearoff=0)
    m.add_command(label="펼치기", command=unfold)
    m.add_command(label="↺ 기본 자리로", command=_tab_reset)
    m.add_command(label="닫기 (글은 초안에 남습니다)", command=hide)
    m.tk_popup(e.x_root, e.y_root)
    return "break"

def _tab_show():
    t = FOLD["tab"]
    if t is None:
        t = FOLD["tab"] = tk.Toplevel(root)
        t.withdraw()
        t.overrideredirect(True)
        t.lb = tk.Label(t, font=(F, 12, "bold"), anchor="w", padx=10, cursor="pointinghand")
        t.lb.pack(fill="both", expand=True, padx=(2, 0), pady=2)
        t.lb.bind("<ButtonPress-1>", _tab_down)
        t.lb.bind("<B1-Motion>", _tab_drag)
        t.lb.bind("<ButtonRelease-1>", _tab_up)
        for ev in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
            t.lb.bind(ev, _tab_menu)
        ui_chip.tip(t.lb, lambda: "빠른비서창 — 누르면 펼치기 · 끌면 자리 옮기기\n" + (ent.get("1.0", "end-1c").strip()[:120] or "(쓴 글 없음)"))
        try:
            import tkinterdnd2
            t.lb.drop_target_register(tkinterdnd2.DND_FILES)
            t.lb.dnd_bind("<<Drop>>", lambda e: (unfold(), drop_files(root.tk.splitlist(e.data)))[0])
        except Exception:
            pass
    t.configure(bg=BORDER)
    t.lb.config(text=_tab_text(), bg=ACCENT, fg="white")
    _y = _tab_y()
    t.geometry(f"{TAB_W}x{TAB_H}+{_tab_area()[0] - TAB_W}+{_y}")
    _fold_mark(True, _y)
    t.attributes("-alpha", 0.0)
    t.deiconify()
    app_identity.follow_active_space(t)
    sc.keep_on_top(t, "quickbar")
    try:
        import AppKit
        t.update_idletasks()
        for w in AppKit.NSApp.windows():
            fr = w.frame().size
            if abs(fr.width - TAB_W) < 2 and abs(fr.height - TAB_H) < 2:
                sc.DY_KEEP.add(int(w.windowNumber()))
                if w.level() < sc._real_level("quickbar"):
                    w.setLevel_(sc._real_level("quickbar"))
    except Exception as ex:
        _qlog(f"탭 앱양보 제외 못 함 — {ex!r}")
    _fade(t, 0.0, 1.0)
    root.after(3000, _tab_tick)
    _pulse_kick()

def _tab_tick():
    pass
    t = FOLD["tab"]
    if not FOLD["on"] or t is None:
        return
    if not FOLD.get("drag"):
        y = _tab_y()
        if t.winfo_y() != y:
            t.geometry(f"+{_tab_area()[0] - TAB_W}+{y}")
            _fold_mark(True, y)
        t.lb.config(text=_tab_text())
    root.after(3000, _tab_tick)

def _pulse_kick():
    if PULSE["job"] is None:
        PULSE["job"] = root.after(50, _pulse_tick)

def _pulse_tick():
    pass
    PULSE["job"] = None
    wave = .5 - .5 * cos(tau * time.monotonic() / 1.6)
    live = False
    t = FOLD["tab"]
    if FOLD["on"] and t is not None:
        try:
            t.lb.config(bg=ui_chip._mix(ACCENT, "#FFFFFF", .3 * wave))
            t.configure(bg=ui_chip._mix(BORDER, ACCENT, wave))
            live = True
        except tk.TclError:
            pass
    keep = []
    for lb in PULSE["thumbs"]:
        try:
            if lb.winfo_exists():
                lb.config(highlightbackground=ui_chip._mix(BG, ACCENT, .25 + .75 * wave))
                keep.append(lb)
        except tk.TclError:
            pass
    PULSE["thumbs"] = keep
    if live or (keep and SHOWN["vis"]):
        PULSE["job"] = root.after(50, _pulse_tick)

def _tab_hide():
    t = FOLD["tab"]
    if t is not None:
        try:
            t.withdraw()
        except tk.TclError:
            pass

def _snapshot():
    pass
    try:
        import AppKit, io
        from PIL import Image
        root.update_idletasks()
        w, h, x = root.winfo_width(), root.winfo_height(), root.winfo_rootx()
        for nw in AppKit.NSApp.windows():
            fr = nw.frame()
            if nw.isVisible() and abs(fr.size.width - w) < 3 and abs(fr.size.height - h) < 40 and abs(fr.origin.x - x) < 3:
                v = nw.contentView()
                rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                return Image.open(io.BytesIO(bytes(rp.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None)))).convert("RGB")
    except Exception as ex:
        _qlog(f"도르르 그림 못 뜸 — {ex}")
    return None

ROLL = {"ov": None, "frame_cb": None}
ROLL_N, ROLL_MS, ROLL_DUR = 22, 15, 0.34

def _roll_ov():
    ov = ROLL["ov"]
    if ov is None:
        ov = ROLL["ov"] = tk.Toplevel(root)
        ov.withdraw()
        ov.overrideredirect(True)
        ov.lb = tk.Label(ov, bd=0, highlightthickness=0, bg=BG)
        ov.lb.pack(fill="both", expand=True)
    return ov

def _roll_stop():
    ov = ROLL["ov"]
    if ov is not None:
        try:
            ov.withdraw()
            ov.lb.config(image="")
        except tk.TclError:
            pass

def _roll(snap, r0, r1, done, alive, closing):
    pass
    from PIL import Image, ImageTk
    ov = _roll_ov()

    def ease(t):
        return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2

    t_start = [None]

    def frame(i):
        if not alive():
            _roll_stop()
            return
        if t_start[0] is None:
            t_start[0] = time.time()
        t = min(1.0, (time.time() - t_start[0]) / ROLL_DUR)
        if ROLL.get("frame_cb"):
            t = i / ROLL_N
        e = ease(t)
        ew = e
        eh = min(1.0, e * 1.35) if closing else max(0.0, (e - .26) / .74)
        x = round(r0[0] + (r1[0] - r0[0]) * e)
        y = round(r0[1] + (r1[1] - r0[1]) * e)
        w = max(8, round(r0[2] + (r1[2] - r0[2]) * ew))
        h = max(8, round(r0[3] + (r1[3] - r0[3]) * eh))
        ph = ImageTk.PhotoImage(snap.resize((w, h), Image.BILINEAR))
        ov.lb.config(image=ph)
        ov.lb.ph = ph
        ov.geometry(f"{w}x{h}+{x}+{y}")
        if i == 0:
            ov.attributes("-alpha", _AMAX["v"])
            ov.deiconify()
            sc.keep_on_top(ov, "quickbar")
            ov.lift()
        cb = ROLL.get("frame_cb")
        if cb:
            cb(i, ov)
        if t < 1.0:
            root.after(ROLL_MS, frame, i + 1)
        else:
            done()
    frame(0)

def _fold_mark(on, y=None):
    pass
    try:
        if on:
            with open(PIDFILE + ".folded", "w") as f:
                f.write("" if y is None else str(int(y)))
        elif os.path.exists(PIDFILE + ".folded"):
            os.remove(PIDFILE + ".folded")
    except OSError:
        pass

def _tabcycle_cmd():
    pass
    try:
        cmd = open(PIDFILE + ".cmd").read().strip()
        os.remove(PIDFILE + ".cmd")
    except OSError:
        return
    if cmd == "unfold" and FOLD["on"]:
        unfold()
    elif cmd == "fold" and not FOLD["on"] and SHOWN["vis"]:
        fold()

signal.signal(signal.SIGWINCH, lambda *a: root.after(0, _tabcycle_cmd))
_fold_mark(False)

def fold(_e=None):
    pass
    if FOLD["on"] or FOLD["busy"] or not SHOWN["vis"] or PEND["on"] or LAYOUT["edit"] is not None:
        return "break"
    try:
        TOPICS.close()
        MENT.close()
    except Exception:
        pass
    stop = globals().get("_stt_stop")
    if stop:
        stop()
    _save_now()
    FOLD["gen"] += 1
    g = FOLD["gen"]
    FOLD.update(busy=True, geo=root.geometry())
    snap = _snapshot()
    FOLD["snap"] = snap

    def done():
        root.withdraw()
        try:
            root.attributes("-alpha", _AMAX["v"])
        except tk.TclError:
            pass
        FOLD.update(on=True, busy=False)
        _fold_mark(True)
        SHOWN["vis"] = False
        _sync_typing_outline()
        _order_set(False)
        _tab_show()
        root.after(90, lambda: _roll_stop() if FOLD["gen"] == g else None)
        _qlog("접힘 → 오른쪽 탭" + (" (도르르)" if snap is not None else ""))
    alive = lambda: FOLD["gen"] == g
    if snap is None:
        _fade(root, 1.0, 0.0, done, alive=alive)
        return "break"
    r0 = (root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height())
    r1 = (_tab_area()[0] - TAB_W, _tab_y(), TAB_W, TAB_H)
    _roll(snap, r0, r1, done, alive, True)
    root.after(ROLL_MS, lambda: root.attributes("-alpha", 0.0) if alive() else None)
    return "break"

def unfold(_e=None):
    pass
    show()
    return "break"

def _opt_arrow_act(side, text, folded, enabled=True, at_end=False):
    pass
    if not enabled:
        return None
    if side == "right":
        return "fold" if not folded and (not text.strip() or at_end) else None
    return "unfold" if folded else None

def _opt_arrow(side):
    act = _opt_arrow_act(side, ent.get("1.0", "end-1c"), FOLD["on"], sc.load_cfg().get("quickbar_opt_fold_keys") is not False,
                         at_end=ent.compare("insert", ">=", "end-1c") and not ent.tag_ranges("sel"))
    return fold() if act == "fold" else unfold() if act == "unfold" else None

def font_step(d):
    pass
    global _fs
    _fs = max(11, min(34, _fs + d))
    ent.config(font=(F, _fs))
    entwrap.pack_configure(padx=(0, 2 * _fs))
    sc._set("quickbar_font", _fs)
    root.after_idle(auto_grow)
    return "break"

root.bind("<Configure>", lambda e: remember_size() if e.widget is root else None, add="+")
root.bind("<Command-plus>", lambda e: font_step(1))
root.bind("<Command-equal>", lambda e: font_step(1))
root.bind("<Command-minus>", lambda e: font_step(-1))

def _slot_bubble():
    pass
    try:
        root.update_idletasks()
        b = tk.Label(topbar, text=f"({SLOT}번째 창)", font=(F, 10, "bold"), fg=BG, bg=BG, padx=6, pady=1)
        b.place(x=slot_lbl.winfo_x() + slot_lbl.winfo_width() + 4, y=max(0, slot_lbl.winfo_y() + (slot_lbl.winfo_height() - 22) // 2))
        b.lift()
    except Exception as ex:
        _qlog(f"창 번호 말풍선 실패 {ex}")
        return

    def mix(c1, c2, t):
        a = [int(c1[k:k + 2], 16) for k in (1, 3, 5)]; z = [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(round(a[k] + (z[k] - a[k]) * t) for k in range(3))
    seq = [i / 5 for i in range(1, 6)] + [1.0] * 8 + [i / 5 for i in range(4, -1, -1)]

    def step(i=0):
        if i >= len(seq):
            b.destroy(); return
        try:
            b.config(bg=mix(BG, SLOT_PINK, seq[i]), fg=mix(BG, "#ffffff", seq[i]))
        except Exception:
            return
        b.after(50 if i < 5 or i >= 13 else 125, step, i + 1)
    step()

def _fold_cancel(why):
    pass
    if FOLD["busy"] or FOLD.get("unrolling"):
        FOLD["gen"] += 1
        FOLD["busy"] = False
        FOLD["unrolling"] = False
        _roll_stop()
        try:
            root.attributes("-alpha", _AMAX["v"])
        except tk.TclError:
            pass
        _qlog(f"접거나 펴는 중 {why} — 애니메이션 멈춤")

def _sync_size():
    pass
    global W, H
    if LAYOUT["edit"] is not None:
        return
    c = sc.load_cfg()
    if MINI["on"] and not c.get("quickbar_mini"):
        MINI["on"] = False
        _mini_paint()
    if MINI["on"]:
        return
    sz = c.get("quickbar_size")
    if isinstance(sz, list) and len(sz) == 2:
        ms = screens.cached() or [(0, 0, root.winfo_screenwidth(), root.winfo_screenheight())]
        W = max(360, min(int(sz[0]), max(m[2] for m in ms) - 20))
        H = max(70, min(int(sz[1]), int(max(m[3] for m in ms) * 0.9)))

def show(*_a):
    _qlog("show 들어옴")
    root.after(300, lambda: _pulse_kick() if PULSE["thumbs"] else None)
    if not _TESTING or os.environ.get("QB_ALLOW_FOCUS"):
        focus_guard.release()
    _fold_cancel("다시 띄움")
    SHOWN["at"] = time.time()
    SHOWN["vis"] = True
    _unfold = FOLD["geo"] if FOLD["on"] else None
    _tabr = None
    if _unfold and FOLD.get("tab") is not None:
        try:
            _tabr = (FOLD["tab"].winfo_rootx(), FOLD["tab"].winfo_rooty(), TAB_W, TAB_H)
        except tk.TclError:
            pass
    FOLD["on"] = False
    _fold_mark(False)
    _tab_hide()

    _pf = slot_pidfile(SLOT) + ".pos"
    if SLOT > 1 and os.path.exists(_pf):
        try:
            os.environ["QB_POS"] = open(_pf).read().strip(); os.remove(_pf); SHOWN.pop("placed", None)
        except OSError:
            pass
    _first = SLOT > 1 and not SHOWN.get("placed")
    restoring = LAYOUT["edit"] is not None and not PEND["on"]
    if restoring:
        _restore_send_layout()
    if not restoring and LAYOUT["edit"] is None:
        if not _unfold:
            _sync_size()
        if _unfold:
            root.geometry(_unfold)
        elif SLOT > 1 and os.environ.get("QB_POS") and not SHOWN.get("placed"):
            _x, _y = (int(v) for v in os.environ["QB_POS"].split(","))
            root.geometry(f"{W}x{H + _THUMB_EXTRA}+{_x}+{_y}")
            SHOWN["placed"] = True
        elif SLOT == 1 or not SHOWN.get("placed"):
            app_identity.place_here(root, W, H + _THUMB_EXTRA, 0.26)
        else:
            root.geometry(f"{W}x{H + _THUMB_EXTRA + _GROW}")
    paint_slot()
    _stay_paint()
    _order_set(True)
    if _first:
        root.after(250, _slot_bubble)
    app_identity.follow_active_space(root)
    SHOWN["focused"] = False
    if _unfold:
        root.attributes("-alpha", 0.0)
    root.deiconify()
    root.update_idletasks()
    _clamp_window(full=True)
    if _unfold:
        root.update_idletasks()
        if FOLD.get("snap") is not None and _tabr:
            FOLD["gen"] += 1
            g = FOLD["gen"]
            FOLD["unrolling"] = True

            def _undone():
                FOLD["unrolling"] = False
                try:
                    root.attributes("-alpha", _AMAX["v"])
                except tk.TclError:
                    pass
                root.after(40, lambda: _roll_stop() if FOLD["gen"] == g else None)
            root.update_idletasks()
            _roll(FOLD["snap"], _tabr, (root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()),
                  _undone, lambda: FOLD["gen"] == g, False)
        else:
            _fade(root, 0.0, 1.0)
    root.lift()

    sc.keep_on_top(root, "quickbar")

    _nofocus = any(k.startswith("QB_") and k.endswith("_TEST") for k in os.environ) or bool(os.environ.get("QB_MULTI_TEST") or os.environ.get("QB_DIAG_TEST") or os.environ.get("QB_REFLOW_TEST") or os.environ.get("QB_HIST_TEST") or os.environ.get("QB_JUMP_TEST") or os.environ.get("QB_DIVIDER_TEST") or os.environ.get("QB_TOPICMENU_TEST") or os.environ.get("QB_ROLL_TEST") or os.environ.get("QB_TABCYCLE_TEST") or os.environ.get("QB_HASHNUM_TEST") or os.environ.get("QB_PEEL_TEST"))
    try:
        import AppKit
        if not _nofocus:
            AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    except Exception as _ex:
        _qlog(f"activate 실패: {_ex}")
    _last = sc.load_cfg().get("quickbar_last") or {}
    record = _latest_accepted()
    if any(not os.path.exists(path) for path in SHOTS + FILES):
        last_lbl.config(text="⚠️ 찾을 수 없는 첨부가 있습니다")
    elif record:
        last_lbl.config(text=_accepted_status(record))
        _watch_accepted(record)
    else:
        last_lbl.config(text=f"마지막 전송 {_last['at']}" if _last.get("at") else "")
    try:
        _on = bool(sc.load_cfg().get("quickbar_topics", True))
        if TOPICS and _on != TOPICS.on:
            TOPICS.enable(_on)
            if MENT:
                MENT.enable(_on)
    except Exception:
        pass
    paint_target()
    if _nofocus:
        return
    subprocess.Popen(
        ["osascript", "-e",
         'tell application "System Events" to set frontmost of '
         f'(first process whose unix id is {os.getpid()}) to true'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for _ms in (0, 30, 80, 150, 250, 400):
        root.after(_ms, _grab)
    _qlog(f"show 끝 state={root.state()}")
    root.after(450, _dy_pin_sync)

_ACT = {"t": 0.0}
_CLICK = {"t": 0.0}

def _click_fix(_e=None):
    pass
    now = time.time()
    if now - _CLICK["t"] < 0.25:
        return
    _CLICK["t"] = now
    _ensure_typable("click", force=True)

def _ensure_typable(why="", force=False):
    pass
    try:
        if PEND["on"] or LAYOUT["edit"] is not None:
            return False
        fixed = []
        if str(ent.cget("state")) != "normal":
            ent.config(state="normal"); fixed.append("state→normal")
        if int(float(ent.cget("insertwidth"))) < 1:
            ent.config(insertwidth=2); fixed.append("insertwidth→2")
        if str(ent.cget("insertbackground")).lower() == str(ent.cget("bg")).lower():
            ent.config(insertbackground=TEXT); fixed.append("커서색→TEXT")
        if (force or root.focus_get() is not ent) and root.winfo_viewable() and STT["start"] is None:
            if root.focus_get() is None and time.time() - _ACT["t"] > 1.0:
                _ACT["t"] = time.time()
                try:
                    subprocess.Popen(["osascript", "-e", 'tell application "System Events" to set frontmost of '
                                      f'(first process whose unix id is {os.getpid()}) to true'],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    fixed.append("앱 활성화(osascript)")
                except Exception:
                    pass
                force = True
            (root.focus_force() if force else None)
            ent.focus_set(); fixed.append("포커스→입력칸")
        if fixed:
            _qlog(f"[커서복구:{why}] " + " · ".join(fixed))
        return bool(fixed)
    except Exception as ex:
        _qlog(f"[커서복구] 실패 {ex!r}")
        return False

def _grab():
    _ensure_typable("show")
    try:
        root.focus_force()
        if LAYOUT["edit"] is not None:
            send_btn.focus_set()
        else:
            ent.focus_set()
            ent.icursor("end")
    except Exception:
        pass

def _has_text():
    try:
        return bool(ent.get("1.0", "end-1c").strip() or SHOTS or FILES)
    except Exception:
        return False

def hide(*_a, focus_next=True):

    if not PEND["on"] and not FOLD["on"] and not FOLD["busy"] and SHOWN.get("vis") and _has_text():
        _qlog("hide 대신 접힘 — 쓰던 글이 있음")
        fold()
        return "break"
    _qlog("hide 불림")
    pass
    try:
        TOPICS.close()
        MENT.close()
    except Exception:
        pass
    stop = globals().get("_stt_stop")
    if stop:
        stop()
    _save_now()
    _fold_cancel("닫음")
    FOLD["on"] = False
    _fold_mark(False)
    _tab_hide()
    root.withdraw()
    SHOWN["vis"] = False
    if not PEND["on"]:
        _restore_send_layout()
    _sync_typing_outline()
    _order_set(False)
    if focus_next:
        _focus_next()
    if SLOT > 1:
        if PEND["on"]:
            _pend_fire()
        _save_now()
        root.after(50, _close_hidden_slot)
    return "break"

def _close_hidden_slot():
    if (SLOT > 1 and not SHOWN["vis"] and not CODEX_SENDING["on"]
            and not ACCEPTED_ACTIVE):
        root.destroy()

def _warm_mark(n):
    return slot_pidfile(n) + ".warm"

def _spawn_slot(n, warm, pos=None):
    args = [sys.executable, os.path.abspath(__file__), "--slot", str(n)] + (["warm"] if warm else [])
    env = dict(os.environ, **({"QB_POS": pos} if pos else {}))
    pr = subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        open(slot_pidfile(n), "w").write(str(pr.pid))
        if warm:
            open(_warm_mark(n), "w").write(str(pr.pid))
    except OSError:
        pass
    return pr

def _ensure_warm():
    pass
    try:
        if any(sc.code_changed(f, _STARTED) for f in _QB_FILES):
            return
    except Exception:
        pass
    for m in range(2, 10):
        if os.path.exists(_warm_mark(m)) and sc.alive_pid(slot_pidfile(m), "quickbar.py"):
            return
    for m in range(2, 10):
        if not sc.alive_pid(slot_pidfile(m), "quickbar.py"):
            _spawn_slot(m, warm=True)
            _qlog(f"예비 창 {m}번 데움")
            return

def on_hotkey():
    pass
    paint_slot()
    if (SLOT == 1 and sc.load_cfg().get("quickbar_multi", False)
            and root.state() == "normal"):
        for n in range(2, 10):
            pf, wm = slot_pidfile(n), _warm_mark(n)
            if os.path.exists(wm) and sc.alive_pid(pf, "quickbar.py"):
                x, y = root.winfo_x() + 24 * (n - 1), root.winfo_y() + 24 * (n - 1)
                try:
                    open(pf + ".pos", "w").write(f"{x},{y}")
                    os.remove(wm)
                    os.kill(int(open(pf).read().strip()), signal.SIGUSR1)
                    _qlog(f"예비 창 {n}번 보임")
                    root.after(400, _ensure_warm)
                    return
                except (OSError, ValueError):
                    pass
        for n in range(2, 10):
            pf = slot_pidfile(n)
            if sc.alive_pid(pf, "quickbar.py"):
                continue
            x, y = root.winfo_x() + 24 * (n - 1), root.winfo_y() + 24 * (n - 1)
            pr = _spawn_slot(n, warm=False, pos=f"{x},{y}")
            _qlog(f"새 창 {n}번 띄움 pid={pr.pid}")
            root.after(1500, _ensure_warm)
            return
        last_lbl.config(text="빠른비서창은 9개까지 띄울 수 있습니다")
    show()
    if SLOT == 1 and sc.load_cfg().get("quickbar_multi", False) and not _TESTING:
        root.after(2000, _ensure_warm)

LAST_SENT = {"msg": "", "at": 0.0}

def toast(text, ok=True, on_click=None, fade_in=True, secs=2.0):
    if not sc.kind_on("toast"):
        return None
    pass
    t = tk.Toplevel(root)
    t.overrideredirect(True)
    t.attributes("-topmost", True)
    bgc = ACCENT if ok else "#d9534f"
    f = tk.Frame(t, bg=bgc)
    f.pack(fill="both", expand=True)
    tk.Label(f, text=text, font=(F, 12, "bold"), fg="white", bg=bgc,
             justify="left", wraplength=420).pack(padx=14, pady=10)
    t.update_idletasks()
    try:
        x = root.winfo_rootx() + 10
        y = root.winfo_rooty() + root.winfo_height() + 12
        t.geometry(f"+{int(x)}+{int(y)}")
    except Exception:
        pass
    if on_click:
        for w in (t, f) + tuple(f.winfo_children()):
            w.bind("<Button-1>", lambda e: (on_click(), t.destroy()))
            w.config(cursor="pointinghand")

    def fade(a=0.0, step=0.18, after=None):
        a = max(0.0, min(1.0, a))
        try:
            t.attributes("-alpha", a)
        except Exception:
            pass
        nxt = a + step
        if (step > 0 and nxt <= 1.0) or (step < 0 and nxt >= 0.0):
            t.after(20, lambda: fade(nxt, step, after))
        elif after:
            after()
    if fade_in:
        t.attributes("-alpha", 0.0)
        fade(0.0, 0.18)
    t.after(int(secs * 1000), lambda: fade(1.0, -0.18, t.destroy))
    return t

_SEND_KEY = {"at": 0.0}

PEND = {"on": False, "snap": None, "job": None, "end": 0.0, "n": 0}
_DRAFT_DIR = os.environ.get("CLAUDE_DRAFT_DIR") or ("/tmp/qb-test-drafts" if _TESTING else os.path.expanduser("~/.claude/drafts"))
PEND_F = os.path.join(_DRAFT_DIR, f"{DRAFT_KEY}.pendingsend.json")

def _send_delay():
    pass
    try:
        if _TESTING:
            v = os.environ.get("QB_SEND_DELAY")
            return 0.0 if v is None else max(0.0, min(10.0, float(v)))
        return max(0.0, min(10.0, float(sc.load_cfg().get("quickbar_send_delay", 3))))
    except Exception:
        return 3.0

def _pend_snap():
    try:
        caret = ent.index("insert")
    except Exception:
        caret = "end-1c"
    return {"text": ent.get("1.0", "end-1c"), "caret": caret, "shots": list(SHOTS), "files": list(FILES),
            "topics": list(TOPICS.sel) if TOPICS else [], "mentions": list(MENT.sel) if globals().get("MENT") else [], "urgent": bool(URGENT.get("on")),
            "provider": PROVIDER["now"], "target": dict(TARGET["now"]), "at": time.time()}

def _restore_attachment(path):

    try:
        return ATTACHMENTS.keep(path)
    except OSError:
        return path

HELD = {"text": ""}

def _hold_restore(append=False):
    pass
    t = HELD["text"]
    if not t:
        return
    HELD["text"] = ""
    try:
        ent.config(state="normal")
        if append and ent.get("1.0", "end-1c").strip():
            ent.insert("end", "\n" + t)
        else:
            ent.replace("1.0", "end-1c", t)
        ent.mark_set("insert", "end-1c")
        _draft_save()
    except Exception:
        pass

def _pend_put(sn):
    pass
    DRAFT["paused"] += 1
    try:
        set_provider(sn.get("provider", PROVIDER["now"]), save=False)
        if sn.get("target"):
            TARGET["now"] = dict(sn["target"])
            paint_target()
        ent.config(state="normal")
        _cur = ent.get("1.0", "end-1c")
        if _cur.strip() and _cur.strip() != (sn.get("text") or "").strip():
            HELD["text"] = _cur
        ent.replace("1.0", "end-1c", sn.get("text", ""))
        ent.edit_reset()
        ent.mark_set("insert", sn.get("caret") or "end-1c")
        ent.see("insert")
        missing = []
        def restore_paths(paths):
            restored = []
            for path in paths:
                try:
                    if not os.path.isfile(path):
                        raise OSError("missing attachment")
                    restored.append(_restore_attachment(path))
                except (OSError, ValueError, TypeError):
                    missing.append(str(path))
            return restored
        SHOTS[:] = restore_paths(sn.get("shots", []))
        FILES[:] = restore_paths(sn.get("files", []))
        topics = sn.get("topics", [])
        try:
            if TOPICS:
                TOPICS.set(topics, save=False)
            elif topics:
                raise ValueError("topic bar unavailable")
        except Exception:
            missing.extend('#' + str(topic) for topic in topics)
        try:
            _mn = sn.get("mentions", [])
            if MENT:
                MENT.set(_mn, save=False)
            elif _mn:
                raise ValueError("mention bar unavailable")
        except Exception:
            missing.extend('@' + str(m) for m in sn.get("mentions", []))
        if missing:
            ent.insert("end", ("\n" if ent.get("1.0", "end-1c") else "") + "\n".join(missing))
        URGENT["on"] = bool(sn.get("urgent"))
        urg_btn.set_text("⚡ 우선 켬" if URGENT["on"] else "⚡ 우선")
        urg_btn.set_bg("#D97757" if URGENT["on"] else PREV)
        paint_thumbs()
        root.after_idle(auto_grow)
    finally:
        DRAFT["paused"] -= 1
    _sync_typing_outline()
    return _draft_save()

def _pend_file_rm():
    try:
        os.remove(PEND_F)
    except OSError:
        pass

def _pend_stop():
    PEND["on"] = False
    send_btn._pulse_id = getattr(send_btn, "_pulse_id", 0) + 1
    send_btn._mode = ""
    send_btn.delete("glow")
    if PEND["job"]:
        try:
            root.after_cancel(PEND["job"])
        except Exception:
            pass
        PEND["job"] = None

def _pend_btn_reset():
    try:
        if getattr(send_btn, "_m", 0):
            send_btn.set_text = _send_base_text
            send_btn._m = send_btn._min_w = 0
            send_btn.configure(height=send_slot.cget("height"))
            send_btn.delete("emb")
        _place_send_btn(send_slot)
        send_btn.set_text("전송")
        send_btn.set_bg(ACCENT)
        send_btn.set_fg("white")
    except Exception:
        pass

def _compact_send_layout(n):
    global send_btn
    import send_ui
    edit_geometry = root.geometry()
    cx = entwrap.winfo_rootx() + entwrap.winfo_width() // 2
    cy = entwrap.winfo_rooty() + entwrap.winfo_height() // 2
    send_btn.place_forget()
    send_btn = COUNTDOWN_BUTTON
    send_btn._min_w = 0
    send_btn.set_text(f"↩ 보내기 취소 {n}")
    send_ui._margin(send_btn)
    send_btn._min_w = send_ui._dims(send_btn)[0]
    w, h = (int(float(send_btn.cget(key))) for key in ("width", "height"))
    x, y = screens.clamp_into(cx - w // 2, cy - h // 2, w, h, screens.area(root, (cx, cy)))
    if _GROW_ANIM["id"]:
        root.after_cancel(_GROW_ANIM["id"])
        _GROW_ANIM.update(id=None, busy=False)
    LAYOUT["edit"] = edit_geometry
    card.pack_forget()
    _place_send_btn(root)
    root.minsize(1, 1)
    root.geometry(f"{w}x{h}+{x}+{y}")
    send_btn.focus_set()
    if TOPICS:
        TOPICS.close()
    if MENT:
        MENT.close()

def _restore_send_layout():
    global send_btn
    geometry = LAYOUT["edit"]
    if geometry is None:
        return
    return_focus = root.focus_displayof() is send_btn
    root.minsize(360, 70)
    root.geometry(geometry)
    card.pack(fill="both", expand=True, padx=2, pady=2)
    send_btn.place_forget()
    send_btn = EDIT_SEND_BUTTON
    _pend_btn_reset()
    root.update_idletasks()
    LAYOUT["edit"] = None
    if return_focus and SHOWN["vis"]:
        ent.focus_set()

def _pend_begin(d):
    sn = _pend_snap()
    if not _draft_save():
        return
    PEND.update(on=True, snap=sn, end=time.monotonic() + d, n=0, t0=time.time())
    if d > 0 and SHOWN["vis"] and root.winfo_viewable():
        _compact_send_layout(ceil(d))
    else:
        _place_send_btn(entwrap)
    ent.delete("1.0", "end")
    ent.config(state="disabled")
    _sync_typing_outline()
    del SHOTS[:]
    del FILES[:]
    try:
        if TOPICS:
            TOPICS.set([], save=False)
        if MENT:
            MENT.set([], save=False)
    except Exception:
        pass
    paint_thumbs()
    try:
        send_btn.set_bg(PREV)
        send_btn.set_fg(TEXT)
    except Exception:
        pass
    last_lbl.config(text=f"↩ Tab = 지금 바로 전송 · Enter·Esc·⌘Z = 취소하고 다시 고치기 · {int(d) if d == int(d) else d}초 뒤 자동 전송")
    _pend_tick()

def _pend_tick():
    if not PEND["on"]:
        return
    left = PEND["end"] - time.monotonic()
    if left <= 0:
        _pend_fire()
        return
    n = ceil(left)
    if n != PEND["n"]:
        PEND["n"] = n
        try:
            send_btn.set_text(f"↩ 보내기 취소 {n}")
            if n <= 3:
                import send_ui
                send_ui._margin(send_btn)
                send_ui._style(send_btn, "raised")
                send_ui.pulse(send_btn, root)
        except Exception:
            pass
    PEND["job"] = root.after(100, _pend_tick)

def _pend_fire():
    pass
    if not PEND["on"]:
        return
    sn = PEND["snap"]
    _pend_stop()
    if LAYOUT["edit"] is None:
        _pend_btn_reset()
    try:
        if _pend_put(sn):
            send(_ready=True, _commit=True)
    finally:
        if not CODEX_SENDING["on"]:
            _restore_send_layout()
        root.after(200, _hold_restore)
        root.after(300, lambda: _ensure_typable("보내기끝"))

def _pend_now():
    pass
    toast("초 대기 없이 즉시 전송합니다", ok=True, secs=1.2)
    _pend_fire()

def _pend_edit_again():
    pass
    if _pend_cancel():
        toast("다시 창을 불러옵니다", ok=True, secs=1.2)

def _pend_cancel():
    pass
    if not PEND["on"]:
        return False
    sn = PEND["snap"]
    _pend_stop()
    _pend_put(sn)
    _hold_restore(append=True)
    if LAYOUT["edit"] is None:
        _pend_btn_reset()
    else:
        _restore_send_layout()
    last_lbl.config(text="↩ 보내기를 취소했습니다 — 글·그림이 보내기 전 그대로 돌아왔습니다")
    try:
        ent.focus_force()
    except Exception:
        pass
    _ensure_typable("보내기취소")
    return True

DRAFT = {"ready": False, "paused": 0, "revision": 0, "seen": None, "saved": None,
         "mirrored": None, "mirror_busy": False}

def _draft_content():
    sn = _pend_snap()
    sn.pop("at")
    sn.pop("caret")
    if sn["provider"] == "codex":

        sn["target"] = None
    return sn

def _finish_marked_draft():
    if DRAFT["ready"] and not DRAFT["paused"]:
        if ent.focus_get() is ent and entry_keys._marked_state()[0]:
            _commit_draft_ime()
        entry_keys.recover_ime_clear(ent)

def _commit_draft_ime():
    if DRAFT["paused"]:
        return
    DRAFT["paused"] += 1
    try:
        entry_keys.commit_ime(ent)
    finally:
        DRAFT["paused"] -= 1
    _draft_save()

def _draft_save(*, cleared=False):
    if not DRAFT["ready"] or DRAFT["paused"] or PEND["on"]:
        return False
    sn = _draft_content()
    if sn != DRAFT["seen"]:
        DRAFT["seen"] = sn
        DRAFT["revision"] += 1
    before = DRAFT["saved"] or {}
    if sn == before.get("composition") or (not before and sn == DRAFT["baseline"]):
        return True
    try:
        DRAFT["saved"] = entry_keys.save_quickbar_draft(DRAFT_KEY, sn, dict(before, cleared=True) if cleared else before)
        old = before.get("composition") or {}
        if any(sn[key] != old.get(key, []) for key in ("shots", "files")):
            _prune_draft_attachments()
        return True
    except Exception as ex:
        _qlog("초안 저장 실패: " + type(ex).__name__)
        last_lbl.config(text="⚠️ 초안을 디스크에 저장하지 못했습니다")
        return False

def _prune_draft_attachments():
    if not ACCEPTED_READ_OK:
        return
    retained = SHOTS + FILES + CODEX_SENDING["attachments"]
    for record in ACCEPTED.values():
        snapshot = record["composition"]
        retained.extend(snapshot["shots"] + snapshot["files"])
    retained.extend(path for _, path in UNDO_SHOTS[-20:] + REDO_SHOTS[-20:])
    if PEND["on"]:
        retained.extend(PEND["snap"]["shots"] + PEND["snap"]["files"])
    try:
        with open(str(DRAFT_FILE) + ".previous", encoding="utf-8") as f:
            previous = json.load(f).get("composition") or {}
        retained.extend(previous.get("shots", []) + previous.get("files", []))
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError):
        return
    try:
        ATTACHMENTS.prune(retained)
    except OSError as ex:
        _qlog("첨부 보관소 정리 실패: " + type(ex).__name__)

def _draft_tick():

    saved = DRAFT["saved"]
    if saved and saved["t"] != DRAFT["mirrored"] and not DRAFT["mirror_busy"]:
        DRAFT["mirror_busy"] = True
        poster = tk_queue.ensure(root)

        def complete(ok):
            DRAFT["mirror_busy"] = False
            if ok:
                DRAFT["mirrored"] = saved["t"]

        def mirror():
            ok = False
            try:
                ok = entry_keys.mirror_quickbar_draft(DRAFT_KEY, saved)
            finally:
                poster.post(lambda: complete(ok))

        threading.Thread(target=mirror, daemon=True, name="quickbar-draft-mirror").start()
    root.after(1000, _draft_tick)

def _draft_restore():
    saved = entry_keys.load_quickbar_draft(DRAFT_KEY)
    sn = saved.get("composition")
    pending = None
    if sn is None:

        try:
            with open(PEND_F, encoding="utf-8") as f:
                pending = json.load(f)
        except (OSError, ValueError):
            pass
        sn = dict(_pend_snap(), text=saved["text"])
        if isinstance(pending, dict) and (not sn["text"] or pending.get("text") == sn["text"]):
            sn.update(pending)
    _pend_put(sn)
    content = _draft_content()
    baseline = content if not any(content[k] for k in ("text", "files", "shots", "topics", "mentions", "urgent")) else None
    DRAFT.update(ready=True, saved=saved if saved.get("composition") and not saved.get("repair") else None,
                 baseline=baseline, seen=content)
    entry_keys.watch_text_edits(ent, _draft_save)

    if saved.get("t") and any(r["draft_t"] == saved["t"] and r["composition"] == content for r in ACCEPTED.values()):
        _clear_sent(DRAFT["revision"], content)
    if _draft_save():
        if isinstance(pending, dict) and pending.get("text") == sn["text"]:
            _pend_file_rm()
        _prune_draft_attachments()
    root.after(1000, _draft_tick)

def _clear_sent(revision, composition):
    if revision != DRAFT["revision"] or composition != _draft_content():
        return False
    DRAFT["paused"] += 1
    try:
        ent.delete("1.0", "end")
        ent.edit_reset()
        del SHOTS[:]
        del FILES[:]
        del UNDO_SHOTS[:]
        del REDO_SHOTS[:]
        if TOPICS:
            TOPICS.set([], save=False)
        if MENT:
            MENT.set([], save=False)
        URGENT["on"] = False
        urg_btn.set_text("⚡ 우선")
        urg_btn.set_bg(PREV)
        paint_thumbs()
    finally:
        DRAFT["paused"] -= 1
    ok = _draft_save(cleared=True)
    if "_hist_sent" in globals():
        _hist_sent()
    return ok

STUCK = {}

def stuck_notice(sid, title):
    pass
    try:
        twin = next((r["sid"] for r in sc.session_registry()
                     if (r.get("name") or "").strip() == title
                     and r["sid"] != sid), "")
    except Exception:
        twin = ""
    try:
        busy = sc.room_status(sid) == "busy"
    except Exception:
        busy = False
    why = (f"{title[:18]} 방이 일하는 중이라 턴이 끝나야 봅니다" if busy else
           f"{title[:18]} 방이 우편함을 아직 안 열었습니다")
    more = " · 같은 이름 방이 둘입니다" if twin else ""
    if not STUCK.get(sid):
        STUCK[sid] = True
        try:
            if _TESTING:
                raise RuntimeError("시험")
            subprocess.Popen(
                ["osascript", "-e",
                 'display notification '
                 f'"{why}{more} — 파일로만 저장됨" '
                 'with title "⚠️ 빠른비서 — 글이 아직 안 갔습니다"'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    return f"⚠️ 비서방에 못 감 — 파일로만 저장됨 · {why}{more}"

def _send_label_reset():
    pass
    try:
        send_btn.set_text("전송")
    except Exception:
        pass

def _load_accepted():
    global ACCEPTED_READ_OK
    try:
        with ACCEPTED_FILE.open(encoding="utf-8") as f:
            records = json.load(f)
        valid = {r["id"]: r for r in records if r["composition"]["provider"] in ("codex", "claude")
                 and isinstance(r["receipt"], dict) and isinstance(r["draft_t"], (int, float))
                 and isinstance(r["at"], (int, float)) and r["state"] in ("queued", "unknown", "received")
                 and isinstance(r["received"], int) and all(isinstance(r["composition"][k], list)
                     for k in ("files", "shots", "topics"))}
        if len(valid) != len(records):
            raise ValueError("invalid accepted drafts")
        ACCEPTED.update(valid)
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError, KeyError) as ex:
        ACCEPTED_READ_OK = False
        _qlog("접수본 읽기 실패: " + type(ex).__name__)

def _save_accepted():
    if not ACCEPTED_READ_OK:
        return False
    temp = None
    try:
        ACCEPTED_FILE.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ACCEPTED_FILE.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump(list(ACCEPTED.values()), f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, ACCEPTED_FILE)
        return True
    except (OSError, ValueError, TypeError) as ex:
        _qlog("접수본 저장 실패: " + type(ex).__name__)
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        return False

def _latest_accepted():
    return max(ACCEPTED.values(), key=lambda r: r["at"], default=None)

def _accepted_status(record):
    state, got = record["state"], record["received"]
    count = len(record["composition"]["files"]) + len(record["composition"]["shots"])
    label = "Codex" if record["composition"]["provider"] == "codex" else "Claude"
    if state == "received":
        return "마지막 전송 " + time.strftime("%H:%M", time.localtime(record["at"])) + " · ↩ 지난 글"
    if state == "unknown":
        detail = f"첨부 {got}/{count}개 수신" if got else "수신 미확인"
        return f"{label} {detail} · 원본 보관 · ↩ 지난 글"
    return f"{label} 접수 · 수신 대기 · ↩ 지난 글"

def _accept_send(ident, receipt, composition, revision, draft_t, shown_at):
    record = dict(id=ident, receipt=receipt, composition=composition, draft_t=draft_t,
                  at=time.time(), state="queued", received=0)
    ACCEPTED[ident] = record
    saved = _save_accepted()
    latest = revision == DRAFT["revision"] and composition == _draft_content() and not PEND["on"]
    if saved and latest:
        _clear_sent(revision, composition)
    last_lbl.config(text=_accepted_status(record) if saved else "⚠️ 접수됨 · 복구본 저장 실패 · 현재 초안 보존")
    _watch_accepted(record)
    if saved and latest and SHOWN["vis"] and SHOWN["at"] == shown_at:
        hide(focus_next=False)

def _watch_accepted(record):
    ident = record["id"]
    if record["state"] == "received" or ident in ACCEPTED_ACTIVE:
        return
    ACCEPTED_ACTIVE.add(ident)
    poster = tk_queue.ensure(root)
    receipt = dict(record["receipt"])
    codex = record["composition"]["provider"] == "codex"
    if codex:
        receipt["home"] = Path(receipt["home"])
        receipt["rollout"] = Path(receipt["rollout"]) if receipt.get("rollout") else None
    started = time.monotonic()
    unknown_at = None

    def checked(state, received):
        nonlocal unknown_at
        if ACCEPTED.get(ident) is not record:
            return
        if state != record["state"] or received != record["received"]:
            record.update(state=state, received=received)
            if state == "received":
                done = sorted((r for r in ACCEPTED.values() if r["state"] == "received"),
                              key=lambda r: r["at"], reverse=True)
                current_stamp = (DRAFT["saved"] or {}).get("t")
                older_records = {r["id"]: r for r in done[1:] if r["id"] != RESTORED_ACCEPTED
                                 and not (current_stamp and r.get("restored_t") == current_stamp)}
                for key in older_records:
                    ACCEPTED.pop(key, None)
                if not _save_accepted():
                    ACCEPTED.update(older_records)
            else:
                _save_accepted()
            if _latest_accepted() is record:
                last_lbl.config(text=_accepted_status(record))
        if state == "unknown":
            unknown_at = unknown_at or time.monotonic()
        else:
            unknown_at = None
        if state == "received" or (unknown_at is not None and time.monotonic() - unknown_at > 10) or (
                not codex and time.monotonic() - started > 600):
            ACCEPTED_ACTIVE.discard(ident)
            if state != "received" and not SHOWN["vis"] and toast(_accepted_status(record), ok=False, on_click=show):
                root.after(2300, _close_hidden_slot)
            else:
                _close_hidden_slot()
        else:
            root.after(1600 if codex else 5000, check)

    def check():
        def work():
            state, received = "unknown", 0
            try:
                if codex:
                    import quickbar_codex
                    state, received = quickbar_codex.receipt_status(receipt)
                else:
                    import delivery_log
                    matched = any(row["sent"] == receipt["sent"] and row["to"] == receipt["sid"]
                                  and row.get("picked_at") for row in delivery_log.records(since=receipt["sent"]))
                    state = "received" if matched else "queued"
            except Exception:
                pass
            poster.post(lambda: checked(state, received))
        threading.Thread(target=work, daemon=True, name="quickbar-receipt").start()

    check()

def _send_codex(msg):
    pass
    import quickbar_codex
    if not _draft_save():
        _send_label_reset()
        return "break"
    sn, composition, revision = _pend_snap(), _draft_content(), DRAFT["revision"]
    draft_t = (DRAFT["saved"] or {}).get("t", 0)
    shown_at = SHOWN["at"]
    CODEX_SENDING.update(on=True, attachments=sn["shots"] + sn["files"])
    send_btn.set_text("대기열 접수 중…")
    last_lbl.config(text="Codex 비서방 대기열에 보내는 중…")
    poster = tk_queue.ensure(root)

    def finished(result=None, error=""):
        CODEX_SENDING.update(on=False, attachments=[])
        _send_label_reset()
        if error or not isinstance(result, dict) or not result.get("queue_id") or result.get("thread_id") != quickbar_codex.THREAD_ID:
            last_lbl.config(text="⚠️ Codex 전송 확인 실패 · 초안 보존"
                            + (" · " + error if error else ""))
            _restore_send_layout()
            root.after(50, _close_hidden_slot)
            return
        receipt = dict(result)
        for key in ("home", "rollout"):
            if receipt.get(key) is not None:
                receipt[key] = str(receipt[key])
        _accept_send(result["queue_id"], receipt, composition, revision, draft_t, shown_at)
        _restore_send_layout()

    def work():
        try:
            if _TESTING:
                raise RuntimeError("시험 창에서는 Codex에 실제 전송하지 않습니다")
            folder = Path.home() / ".codex/quickbar/attachments"
            files = [ATTACHMENTS.publish(path, folder) for path in sn["files"]]
            result = quickbar_codex.queue_message(msg, topics=sn["topics"], files=files,
                                                  images=sn["shots"], urgent=sn["urgent"], track=True)
            poster.post(lambda: finished(result=result))

            try:
                import scroll_topics, qb_topics
                for name in quickbar_codex.topic_names("", sn["topics"], qb_topics.canon):
                    scroll_topics.ensure(name)
            except Exception:
                pass
        except Exception as ex:
            error = str(ex)[:180]
            poster.post(lambda error=error: finished(error=error))

    threading.Thread(target=work, daemon=True, name="quickbar-codex-send").start()
    return "break"

def send(*_a, _ready=False, _commit=False):

    if CODEX_SENDING["on"]:
        last_lbl.config(text="Codex 대기열 접수를 확인 중입니다 · 초안 보존")
        return "break"
    if PEND["on"] and not _commit:
        return "break"
    if not _ready:
        now = time.time()
        if now - _SEND_KEY["at"] < 0.5:
            return "break"
        _SEND_KEY["at"] = now
        try:
            _commit_draft_ime()
        except Exception:
            pass
        root.after(30, lambda: send(_ready=True))
        return "break"
    composition = _draft_content()
    current_stamp = (DRAFT["saved"] or {}).get("t")
    duplicate = next((r for r in ACCEPTED.values() if r["composition"] == composition
                      and (r["state"] != "received" or (current_stamp and r.get("restored_t") == current_stamp))), None)
    if duplicate:
        last_lbl.config(text="이미 " + _accepted_status(duplicate))
        _send_label_reset()
        return "break"
    _SEND_KEY["at"] = 0.0
    stop = globals().get("_stt_stop")
    if stop:
        stop()
    _d = 0.0 if _commit else _send_delay()
    if _d <= 0:
        try:
            send_btn.set_text("보내는 중…")
            root.update_idletasks()
        except Exception:
            pass
    msg = ent.get("1.0", "end").strip()
    if not msg and not SHOTS and not FILES:
        _send_label_reset()
        return hide()
    _msg0 = msg

    if (not _commit and _msg0 == LAST_SENT.get("base") and time.time() - LAST_SENT["at"] < 10
            and LAST_SENT.get("provider", "claude") == PROVIDER["now"]
            and not SEND_AGAIN.get("ok")):
        SEND_AGAIN["ok"] = True
        last_lbl.config(text="방금 보낸 글과 같아요 — 전송을 한 번 더 누르면 보냅니다")
        root.after(6000, lambda: (SEND_AGAIN.update(ok=False),
                                  last_lbl.config(text="")))
        _send_label_reset()
        return "break"
    if SEND_AGAIN.get("ok"):
        LAST_SENT["resend_ok"] = time.time()
    SEND_AGAIN["ok"] = False
    if _d > 0:
        _pend_begin(_d)
        return "break"
    if PROVIDER["now"] == "codex":
        return _send_codex(msg)
    if not _draft_save():
        _send_label_reset()
        return "break"
    composition, revision = _draft_content(), DRAFT["revision"]
    draft_t = (DRAFT["saved"] or {}).get("t", 0)
    tgt = dict(TARGET["now"])
    try:
        sid = sc.qb_target_sid(tgt["title"])
        if not sid and tgt["title"] == sc.QB_SECRETARY["title"]:
            sid = ROOM_SID
        if not sid:
            raise ValueError("대상을 찾지 못했습니다")
    except Exception:
        _send_label_reset()
        last_lbl.config(text="⚠️ Claude 채팅을 찾지 못했습니다 · 초안 보존")
        return "break"
    try:
        files = [ATTACHMENTS.publish(path, Path(BOX) / "첨부") for path in FILES]
    except OSError:
        last_lbl.config(text="⚠️ 첨부 파일을 열지 못했습니다 · 초안 보존")
        _send_label_reset()
        return "break"
    for _i, _src in enumerate(list(SHOTS)):
        try:
            gdir = os.path.join(BOX, "그림")
            os.makedirs(gdir, exist_ok=True)
            suffix = Path(_src).suffix.lower()
            dst = os.path.join(gdir, f"{time.time_ns()}_빠른입력_{_i + 1}{suffix}")
            shutil.copyfile(_src, dst)
            msg += f"\n![]({dst})"
        except Exception:
            last_lbl.config(text="⚠️ 그림 첨부를 읽지 못했습니다 · 초안 보존")
            _send_label_reset()
            return "break"
    for _f in files:
        msg += f"\n📎 {_f}"
    try:
        import re as _rt
        _badge = [n for n in (list(TOPICS.sel) if TOPICS and TOPICS.on else []) if n]
        _need = [n for n in _badge if not _rt.search(r"(?<![\w가-힣])#" + _rt.escape(n) + r"(?![\w가-힣])", msg)]
        if _need:
            msg = msg.rstrip() + "\n\n" + " ".join("#" + n for n in _need)
    except Exception as _e:
        print("배지 주제 해시태그 붙이기 실패:", _e)
    try:
        import mention_tags as _mt
        _have = set(_mt.parse(msg))
        _mneed = [n for n in (list(MENT.sel) if MENT and MENT.on else []) if n and n not in _have]
        if _mneed:
            _last = msg.rstrip().split("\n")[-1].split()
            _sep = " " if _last and all(w[0] in "#@" for w in _last) else "\n\n"
            msg = msg.rstrip() + _sep + " ".join("@" + n for n in _mneed)
    except Exception as _e:
        print("배지 @태그 붙이기 실패:", _e)

    if (_msg0 == LAST_SENT.get("base") and time.time() - LAST_SENT["at"] < 5
            and time.time() - LAST_SENT.get("resend_ok", 0.0) > 30):
        _qlog(f"중복 전송 막음 — 같은 글이 {time.time() - LAST_SENT['at']:.1f}초 만에 또 기록되려 함")
        last_lbl.config(text="방금 같은 글을 보냈습니다 — 중복 전송을 막았습니다")
        _send_label_reset()
        return "break"
    os.makedirs(BOX, exist_ok=True)
    fp = os.path.join(BOX, time.strftime("%Y%m%d_%H%M%S") + "_사장님_빠른입력.md")
    _n = 2
    while os.path.exists(fp):
        fp = os.path.join(BOX, time.strftime("%Y%m%d_%H%M%S") + f"_{_n}_사장님_빠른입력.md"); _n += 1
    _qb_txt = f"# 사장님 빠른 입력 ({time.strftime('%Y-%m-%d %H:%M')})\n\n{msg}\n"
    with open(fp, "w", encoding="utf-8") as f:
        f.write(_qb_txt)
    try:
        import card_producer
        _tp = list(TOPICS.sel) if TOPICS and TOPICS.on else []
        _picked = list(_tp)
        try:
            import scroll_topics as _stp
            for _h in _stp.hash_topics(msg):
                if _h not in _tp:
                    _tp.append(_h)
        except Exception as _e:
            print("해시태그 주제 뽑기 실패:", _e)

        def _emit(_tp=_tp, _picked=_picked):

            if _picked and not _TESTING:
                try:
                    import topic_picker
                    for _n in _picked:
                        topic_picker.add_topic(_n)
                except Exception:
                    pass
                try:
                    import scroll_topics
                    for _n in _picked:
                        scroll_topics.ensure(_n)
                except Exception as _e:
                    print("두루마리 주제 합치기 실패:", _e)
            _room = "비서방"
            try:
                if tgt["title"] == sc.QB_SECRETARY["title"]:
                    _to, _nm = sc.owner_route(sc.SECRETARY_SID, msg, "비서방")
                    _room = _nm if _to != sc.SECRETARY_SID else "비서방"
            except Exception:
                pass
            card_producer.emit_quick(fp, _qb_txt, room=_room, src="quickbar", topics=_tp or None)

        import threading as _th
        _th.Thread(target=_emit, daemon=True).start()
    except Exception as _ex:
        _qlog(f"카드 바로 올리기 실패 — {_ex!r}")
    if URGENT["on"]:
        msg = "⚡ 우선 처리 — 지금 하던 일을 한 단계만 마치고 이것부터\n\n" + msg
    try:
        routed_sid, queued_at = sc.outbox_add(sid, msg, title=tgt["title"], card=False, receipt=True)
    except Exception:
        _send_label_reset()
        last_lbl.config(text="⚠️ Claude 우편함 전송 실패 · 초안 보존")
        return "break"
    try:
        sc.qb_remember_sid(tgt["title"], sid)
    except Exception:
        pass
    LAST_SENT.update(msg=msg, base=_msg0, at=time.time(), provider="claude")
    try:
        sc._set("quickbar_pending", {"q": msg.split("\n")[0][:120],
                                     "at": time.time()})
    except Exception:
        pass
    sc._set("quickbar_last", {"at": time.strftime("%H:%M"),
                              "first": msg.split("\n")[0][:40]})
    _send_label_reset()
    _accept_send(f"claude:{routed_sid}:{queued_at}", {"sid": routed_sid, "sent": queued_at},
                 composition, revision, draft_t, SHOWN["at"])
    if sc.room_status(routed_sid) == "idle" and sc.load_cfg().get("quickbar_wake", True):
        def wake():
            try:
                app_id = next((r["app_id"] for r in sc.session_registry() if r["sid"] == routed_sid), "")
                sc.wake_room(app_id, msg, keep_quickbar_draft=False)
            except Exception:
                pass

        threading.Thread(target=wake, daemon=True, name="quickbar-claude-wake").start()
    return "break"

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".heic", ".heif", ".gif", ".webp",
                  ".tif", ".tiff", ".bmp"}
FILE_PICKER = {"open": False}

def _remember_shot(path):
    SHOTS.append(path)
    UNDO_SHOTS.append(("붙이기", path))
    del UNDO_SHOTS[:-20]

def choose_attachments(_e=None):
    if PEND["on"] or FILE_PICKER["open"]:
        return "break"
    _save_now()
    FILE_PICKER["open"] = True
    try:
        paths = filedialog.askopenfilenames(parent=root, title="빠른 비서창에 첨부할 파일",
                                            filetypes=[("모든 파일", "*")])
        if paths:
            drop_files(paths)
    finally:
        FILE_PICKER["open"] = False
        root.after_idle(ent.focus_set)
    return "break"

attach_btn.bind("<Button-1>", choose_attachments)

def paste_image(_e=None):
    pass
    if PEND["on"]:
        return "break"
    scratch = tempfile.TemporaryDirectory(prefix="qb-clipboard-")
    tmp = os.path.join(scratch.name, "붙여넣은 그림.png")
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "clip_image.py")
    out, err = "", ""
    for _try in range(2):
        try:

            _env = dict(os.environ)
            if os.environ.get("QB_TEST_PB"):
                _env["CLIP_TEST_PB"] = os.environ["QB_TEST_PB"]
            r = subprocess.run([sys.executable, helper, tmp, "--file-list-json"],
                               capture_output=True, text=True, timeout=12,
                               env=_env)
            out, err = r.stdout.strip(), (r.stderr or "").strip()
        except Exception as ex:
            out, err = "", str(ex)
        if out or not err:
            break
        time.sleep(0.3)
    if out.startswith("["):
        try:
            paths = json.loads(out)
        except ValueError:
            last_lbl.config(text="⚠️ 붙임판의 파일 목록을 읽지 못했습니다")
            return "break"
        drop_files(paths)
        return "break"
    if not out and not err and not os.environ.get("QB_TEST_PB"):

        try:
            if root.clipboard_get():
                return None
        except tk.TclError:
            pass
    if not out and not err and not os.environ.get("QB_TEST_PB"):

        txt, kinds = _pb_text_fallback()
        if txt:
            try:
                ent.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
            ent.insert("insert", txt)
            ent.see("insert")
            _qlog(f"붙여넣기 — 서식 글을 글자로 바꿔 넣음 ({len(txt)}자) 종류 {kinds[:6]}")
            return "break"
        err = f"붙임판 종류: {', '.join(k.split('.')[-1] for k in kinds[:4]) or '비어 있음'}"
        _qlog(f"붙여넣기 — 읽을 것 없음, 종류 {kinds[:12]}")
    if not out:
        why = err[:50] or "붙임판에 그림도 파일도 없습니다"
        last_lbl.config(text=f"⚠️ 이 붙여넣기는 못 받았습니다 — {why}")
        _qlog(f"붙여넣기 실패 — {why}")
    if out and os.path.exists(out):
        drop_files([out])
        return "break"
    return None

def _pb_text_fallback():
    pass
    try:
        import AppKit
        pb = AppKit.NSPasteboard.generalPasteboard()
        kinds = [str(t) for t in (pb.types() or [])]
        s = pb.stringForType_(AppKit.NSPasteboardTypeString)
        if s:
            return str(s), kinds
        for t, kind in (("public.rtf", AppKit.NSRTFTextDocumentType), ("public.html", AppKit.NSHTMLTextDocumentType)):
            d = pb.dataForType_(t)
            if d:
                a, _attrs, _e = AppKit.NSAttributedString.alloc().initWithData_options_documentAttributes_error_(
                    d, {AppKit.NSDocumentTypeDocumentAttribute: kind, AppKit.NSCharacterEncodingDocumentAttribute: 4}, None, None)
                if a is not None and str(a.string()).strip():
                    return str(a.string()), kinds
        return "", kinds
    except Exception as ex:
        return "", [f"읽기 실패 {type(ex).__name__}"]

ent.bind("<Command-v>", paste_image)
entry_keys.set_paste_hook(ent, paste_image)

def drop_files(paths):
    pass
    if PEND["on"]:
        return
    images, files, skipped, failed = 0, 0, 0, 0
    for path in paths:
        try:
            if not os.path.isfile(path) or "\n" in path or "\r" in path:
                failed += 1
                continue
            saved = ATTACHMENTS.keep(path)
        except (OSError, ValueError) as ex:
            _qlog("첨부 저장 실패: " + type(ex).__name__)
            failed += 1
            continue
        if saved in SHOTS or saved in FILES:
            skipped += 1
        elif Path(path).suffix.lower() in IMAGE_SUFFIXES:
            _remember_shot(saved)
            images += 1
        else:
            FILES.append(saved)
            files += 1
    paint_thumbs()
    parts = [text for n, text in (
        (images, f"그림 {images}장"), (files, f"파일 {files}개"),
        (skipped, f"이미 붙인 항목 {skipped}개"), (failed, f"⚠️ 첨부하지 못한 항목 {failed}개"),
    ) if n]
    if parts:
        last_lbl.config(text="📎 " + " · ".join(parts))
    _save_now()

def _wire_drop():
    pass
    try:
        import tkinterdnd2
        tkinterdnd2.TkinterDnD._require(root)
        def _enter(_e=None):
            _DND["over"] = True
            root.configure(bg=ACCENT)
            last_lbl.config(text="여기에 놓으세요")
            return "copy"

        def _leave(_e=None):
            _DND["over"] = False
            root.configure(bg=BORDER)
            last_lbl.config(text="")

        def _dropped(e):
            _leave()
            drop_files(root.tk.splitlist(e.data))

        for w in (ent, card):
            w.drop_target_register(tkinterdnd2.DND_FILES)
            w.dnd_bind("<<Drop>>", _dropped)
            w.dnd_bind("<<DropEnter>>", _enter)
            w.dnd_bind("<<DropLeave>>", _leave)
        _qlog("끌어놓기 받을 준비됨")
        return True
    except Exception as ex:
        _qlog(f"끌어놓기 못 켬 — {ex}")
        return False

_DND = {"over": False}
DROP_OK = _wire_drop()
ent.bind("<Return>", lambda e: None)
sc.bind_send(ent, send)

ent.bind("<Command-KeyRelease-Return>", send)
ent.bind("<KeyRelease-Return>",
         lambda e: send(e) if (getattr(e, "state", 0) & 0x8) else None)
for _button in (EDIT_SEND_BUTTON, COUNTDOWN_BUTTON):
    _button.bind("<Button-1>", lambda e: (_pend_cancel() and "break") or send(e))
ent.bind("<Shift-Return>", lambda e: None)

TOPIC_KEY = DRAFT_KEY + "-topics"
try:
    import qb_topics

    def _topics_save(sel):
        _draft_save()

    TOPICS = qb_topics.TopicBar(root, card, ent, P, F, before=row,
                                regrow=lambda: root.after_idle(auto_grow),
                                on_change=_topics_save, side="top")
    thumbs_bar = tk.Frame(TOPICS.bar, bg=BG)
    hint = tk.Label(card, text=HINT_TEXT, font=(F, 9), fg=GREY, bg=BG, anchor="w")
    hint.pack(fill="x", padx=(18, 16), before=row)
    hint.bind("<Configure>", _div_layout, add="+")
    TOPICS.pack_kw["before"] = hint; TOPICS.before = hint
    try:
        TOPICS.set(json.loads(entry_keys.load_draft(TOPIC_KEY) or "[]"), save=False)
    except Exception:
        pass
    TOPICS.anchor = None
    TOPICS.enable(sc.load_cfg().get("quickbar_topics", True))
except Exception as _ex:
    TOPICS = None
    _qlog(f"주제 배지 못 켬 — {_ex}")

MENT = None
if TOPICS:
    try:
        import qb_mentions
        MENT = qb_mentions.MentionBar(root, ent, P, F, TOPICS, regrow=lambda: root.after_idle(auto_grow), on_change=lambda sel: _draft_save())
        MENT.enable(sc.load_cfg().get("quickbar_topics", True))
    except Exception as _ex:
        MENT = None
        _qlog(f"@ 태그 배지 못 켬 — {_ex}")
ent.bind("<Tab>", provider_tab, add="+")
def undo_all(_e=None):
    pass
    if PEND["on"]:
        _pend_cancel()
        return "break"
    if LAYOUT["edit"] is not None:
        return "break"
    if PEEL["undo"] and peel_undo():
        return "break"
    if UNDO_SHOTS:
        what, path = UNDO_SHOTS.pop()
        if what == "붙이기" and path in SHOTS:
            SHOTS.remove(path)
        elif what == "빼기" and path not in SHOTS:
            SHOTS.append(path)
        REDO_SHOTS.append((what, path))
        paint_thumbs()
        return "break"
    try:
        ent.edit_undo()
    except Exception:
        pass
    return "break"

def redo_all(_e=None):
    if PEND["on"]:
        return "break"
    if REDO_SHOTS:
        what, path = REDO_SHOTS.pop()
        if what == "붙이기" and path not in SHOTS:
            SHOTS.append(path)
        elif what == "빼기" and path in SHOTS:
            SHOTS.remove(path)
        UNDO_SHOTS.append((what, path))
        paint_thumbs()
        return "break"
    try:
        ent.edit_redo()
    except Exception:
        pass
    return "break"

REDO_SHOTS = []

def _cmdkey(e):
    pass
    ks = (getattr(e, "keysym", "") or "").lower()
    vk = (getattr(e, "keycode", 0) >> 24) & 0xFF
    shift = bool(getattr(e, "state", 0) & 0x0001)
    if shift and (ks in ("m", "ㅡ") or vk == 46):
        return _stt_toggle(e)
    if ks in ("z", "ㅋ") or vk == 6:
        return redo_all(e) if shift else undo_all(e)
    if ks in ("y", "ㅛ") or vk == 16:
        return redo_all(e)
    if ks in ("w", "ㅈ") or vk == 13:
        return hide(e)
    return None

root.bind("<Command-KeyPress>", _cmdkey, add="+")

target_btn.bind("<Button-1>", open_targets)
for _w in (root, ent):
    _w.bind("<Option-Up>", lambda e: cycle_target(-1))
    _w.bind("<Option-Down>", lambda e: cycle_target(1))
    _w.bind("<Alt-Up>", lambda e: cycle_target(-1))
    _w.bind("<Alt-Down>", lambda e: cycle_target(1))
    for _k, _sd in (("Right", "right"), ("Left", "left")):
        _w.bind(f"<Option-{_k}>", lambda e, s=_sd: _opt_arrow(s))
        _w.bind(f"<Alt-{_k}>", lambda e, s=_sd: _opt_arrow(s))
paint_target()

ORDER_F = "/tmp/claude-quickbar-order" + (".test" if _TESTING else "")

def _order_read():
    try:
        return [int(x) for x in open(ORDER_F).read().split() if x.isdigit()]
    except OSError:
        return []

def _order_set(on):
    o = [n for n in _order_read() if n != SLOT and (n == 1 or sc.alive_pid(slot_pidfile(n), "quickbar.py"))]
    if on:
        o.append(SLOT)
    try:
        open(ORDER_F, "w").write(" ".join(map(str, o)))
    except OSError:
        pass

def _focus_next():
    pass
    o = _order_read()
    if not o:
        return
    nxt = o[-1]
    try:
        pid = int(open(slot_pidfile(nxt)).read().strip())
        if pid == os.getpid() or not sc.alive_pid(slot_pidfile(nxt), "quickbar.py"):
            return
        if _TESTING:
            _qlog(f"닫힌 뒤 {nxt}번 창을 앞으로(시험: 기록만, pid={pid})")
            return
        import AppKit
        ra = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        if ra is not None:
            ra.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
            _qlog(f"닫힌 뒤 {nxt}번 창을 앞으로")
    except (OSError, ValueError, Exception):
        pass

PEEL = {"undo": []}
ESCB = {"n": 0, "t": 0.0, "z": 0}
ESC_GAP = 0.6

def _peel_on():
    try:
        return bool(TOPICS and TOPICS.on and sc.load_cfg().get("quickbar_esc_peel", True) is not False)
    except Exception:
        return False

def _esc_stage(now=None):
    pass
    now = time.time() if now is None else now
    ESCB["n"] = ESCB["n"] + 1 if now - ESCB["t"] < ESC_GAP else 1
    if ESCB["n"] == 1:
        ESCB["z"] = 0
    ESCB["t"] = now
    n = ESCB["n"]
    _MO = MENT.is_open() if MENT else False
    _MS = list(MENT.sel) if MENT else []
    if n == 1 and not (TOPICS.is_open() or TOPICS.sel or SHOTS or _MO or _MS):
        ESCB["n"] = 0
        hide()
        return "hide"
    txt = ent.get("1.0", "end-1c")
    i = TOPICS._cur() if TOPICS.is_open() else None
    j = MENT._cur() if _MO else None
    if j is not None:
        MENT._select(None)
        MENT.armed = False
        PEEL["undo"].append((("mhl", j), 0, txt, time.time()))
        toast("선택 해제", ok=True, secs=0.8)
        return "선택"
    if i is not None:
        TOPICS._select(None)
        TOPICS.armed = False
        PEEL["undo"].append((("hl", i), 0, txt, time.time()))
        toast("선택 해제", ok=True, secs=0.8)
        return "선택"
    if SHOTS:
        ESCB["z"] = 0
        drop_shot(SHOTS[-1])
        toast(f"그림 뗌 · 남은 {len(SHOTS)} · ⌘Z 되붙임", ok=True, secs=0.8)
        return "그림"
    if TOPICS.sel:
        ESCB["z"] += 1
        if ESCB["z"] < 2:
            return None
        name, idx = TOPICS.sel[-1], len(TOPICS.sel) - 1
        TOPICS.set(TOPICS.sel[:-1])
        PEEL["undo"].append((("p", name), idx, txt, time.time()))
        toast(f"주제 {name} 뗌 · 남은 {len(TOPICS.sel)}", ok=True, secs=0.8)
        return "주제"
    if _MS:
        ESCB["z"] += 1
        if ESCB["z"] < 2:
            return None
        name, idx = _MS[-1], len(_MS) - 1
        MENT.set(_MS[:-1])
        PEEL["undo"].append((("m", name), idx, txt, time.time()))
        toast(f"@태그 {name} 뗌 · 남은 {len(MENT.sel)}", ok=True, secs=0.8)
        return "@태그"
    if TOPICS.is_open() or TOPICS.frag or _MO:
        TOPICS.close()
        if MENT:
            MENT.close()
        toast("검색 해제", ok=True, secs=0.8)
        return "키워드"
    return None

def peel_undo():
    pass
    while PEEL["undo"]:
        what, idx, txt, t = PEEL["undo"].pop()
        if time.time() - t > 20 or txt != ent.get("1.0", "end-1c"):
            continue
        if what[0] == "p" and TOPICS:
            if what[1] not in TOPICS.sel:
                sel = list(TOPICS.sel); sel.insert(min(idx, len(sel)), what[1]); TOPICS.set(sel)
                toast(f"주제 {what[1]} 되붙임", ok=True, secs=0.8)
                return True
            continue
        if what[0] == "m" and MENT:
            if what[1] not in MENT.sel:
                sel = list(MENT.sel); sel.insert(min(idx, len(sel)), what[1]); MENT.set(sel)
                toast(f"@태그 {what[1]} 되붙임", ok=True, secs=0.8)
                return True
            continue
        if what[0] == "mhl" and MENT and MENT.is_open():
            MENT._select(what[1]); MENT.armed = True
            toast("선택 되돌림", ok=True, secs=0.8)
            return True
        if what[0] == "hl" and TOPICS and TOPICS.is_open():
            TOPICS._select(what[1]); TOPICS.armed = True
            toast("선택 되돌림", ok=True, secs=0.8)
            return True
    return False

def esc_top(*_a):
    o = _order_read()
    top = o[-1] if o else SLOT
    if top != SLOT:
        try:
            pid = int(open(slot_pidfile(top)).read().strip())
            if sc.alive_pid(slot_pidfile(top), "quickbar.py"):
                os.kill(pid, signal.SIGUSR2)
                _qlog(f"Esc → 맨 위 {top}번 창 닫으라고 보냄")
                return "break"
        except (OSError, ValueError):
            pass
    if STT["start"] is not None or PEND["on"]:
        return None
    if _peel_on():
        _esc_stage()
        return "break"
    return hide()

esc_cancel.add(lambda: bool(PEND["on"]), lambda: _pend_edit_again(), lambda: _pend_now(), since=lambda: PEND.get("t0"), tab_commits=True)
esc_cancel.install(root)
if TOPICS:
    TOPICS.esc_owner = True
    if MENT:
        MENT.esc_owner = True
esc_cancel.block(lambda: STT["start"] is not None)
root.bind("<Escape>", esc_top)
ent.bind("<Escape>", lambda e: root.after(60, lambda: _ensure_typable("Esc") if SHOWN["vis"] and root.winfo_viewable() else None), add="+")
root.bind("<FocusIn>", lambda e: root.after_idle(_ensure_typable, "FocusIn") if e.widget is root else None, add="+")
for _w in (card, row, entwrap, ent):
    _w.bind("<Button-1>", _click_fix, add="+")
if os.environ.get("QB_ESC_TEST") == str(SLOT):
    root.after(int(os.environ.get("QB_ESC_AT", "4000")), esc_top)
signal.signal(signal.SIGUSR2, lambda *a: root.after(0, hide))

root.bind("<Command-KeyRelease>", lambda e: hide(e)
          if root.state() == "normal" and ((e.keycode >> 24) & 0xFF) == 13 else None)
root.bind("<Command-q>", hide)
root.protocol("WM_DELETE_WINDOW", hide)

def on_focus_out(_e=None):
    pass
    def later():
        try:

            if time.time() - SHOWN["at"] < 1.2:
                return
            if FILE_PICKER["open"] or root.state() == "withdrawn":
                return

            mode = _blur_mode()
            if mode == "stay" or FOLD["on"] or FOLD["busy"]:
                return

            if not SHOWN.get("focused"):
                _qlog("숨김 보류 - 아직 포커스를 한 번도 못 받음")
                return
            if root.focus_displayof() is not None:
                return
            if mode == "hide":
                hide()
                return

            if ((globals().get("STT") or {}).get("proc") or _DRAG.get("zone") or _DRAG.get("mv")
                    or _DND["over"] or PEND["on"] or CODEX_SENDING["on"]):
                return
            fold()
        except Exception:
            pass
    root.after(120, later)

EDGE = 10
_ZCUR = {"n": "resizeupdown", "s": "resizeupdown",
         "w": "resizeleftright", "e": "resizeleftright",
         "nw": "top_left_corner", "ne": "top_right_corner",
         "sw": "bottom_left_corner", "se": "bottom_right_corner"}
_MOVE_FN = {}

def _edge_strips():
    pass
    made = []
    B = 0
    for z in ("n", "s", "w", "e", "nw", "ne", "sw", "se"):
        f = tk.Canvas(root, bg=BORDER, cursor=_ZCUR[z], borderwidth=0, highlightthickness=0)

        f.rim = [f.create_rectangle(0, 0, 0, 0, outline="", fill=BORDER if i < 2 else BG)
                 for i in range(8)]
        def layout(e, edge=z, strip=f):
            for inset, item in enumerate(strip.rim):
                strip.coords(item, inset if "w" in edge else 0, inset if "n" in edge else 0,
                             e.width - (inset if "e" in edge else 0), e.height - (inset if "s" in edge else 0))
        f.bind("<Configure>", layout)
        if z == "n":
            f.place(x=B + EDGE, y=B, relwidth=1.0,
                    width=-2 * (B + EDGE), height=EDGE)
        elif z == "s":
            f.place(x=B + EDGE, rely=1.0, y=-(B + EDGE), relwidth=1.0,
                    width=-2 * (B + EDGE), height=EDGE)
        elif z == "w":
            f.place(x=B, y=B + EDGE, relheight=1.0,
                    height=-2 * (B + EDGE), width=EDGE)
        elif z == "e":
            f.place(relx=1.0, x=-(B + EDGE), y=B + EDGE, relheight=1.0,
                    height=-2 * (B + EDGE), width=EDGE)
        elif z == "nw":
            f.place(x=B, y=B, width=EDGE, height=EDGE)
        elif z == "ne":
            f.place(relx=1.0, x=-(B + EDGE), y=B, width=EDGE, height=EDGE)
        elif z == "sw":
            f.place(x=B, rely=1.0, y=-(B + EDGE), width=EDGE, height=EDGE)
        else:
            f.place(relx=1.0, x=-(B + EDGE), rely=1.0, y=-(B + EDGE),
                    width=EDGE, height=EDGE)
        tk.Misc.tkraise(f)
        _wire_resize(f, z)
        made.append((z, f))
    return made

def _wire_resize(w, z):
    def down(e):
        _DRAG.update(zone=z, px=e.x_root, py=e.y_root,
                     gx=root.winfo_x(), gy=root.winfo_y(),
                     gw=root.winfo_width(), gh=root.winfo_height())
        return "break"

    def move(e):
        if _DRAG.get("zone") != z:
            return "break"
        dx, dy = e.x_root - _DRAG["px"], e.y_root - _DRAG["py"]
        x, y = _DRAG["gx"], _DRAG["gy"]
        ww, hh = _DRAG["gw"], _DRAG["gh"]
        mw, mh = 360, 70 + _THUMB_EXTRA
        if "w" in z:
            ww, x = max(mw, ww - dx), x + min(dx, ww - mw)
        if "e" in z:
            ww = max(mw, ww + dx)
        if "n" in z:
            hh, y = max(mh, hh - dy), y + min(dy, hh - mh)
        if "s" in z:
            hh = max(mh, hh + dy)
        root.geometry(f"{ww}x{hh}+{x}+{y}")
        return "break"

    def up(_e):
        global _GROW, H
        _DRAG.pop("zone", None)

        _GROW = 0
        _MANUAL["txt"] = ent.get("1.0", "end-1c")
        H = max(70, root.winfo_height() - _THUMB_EXTRA)
        remember_size(user=True)
        return "break"
    w.bind("<ButtonPress-1>", down)
    w.bind("<B1-Motion>", move)
    w.bind("<ButtonRelease-1>", up)
    _MOVE_FN[z] = move

def _wire_move(w):
    pass
    w.configure(cursor="fleur")

    def down(e):
        _DRAG.update(mv=True, px=e.x_root, py=e.y_root,
                     gx=root.winfo_x(), gy=root.winfo_y())

    def move(e):
        if not _DRAG.get("mv"):
            return
        root.geometry(f"+{_DRAG['gx'] + e.x_root - _DRAG['px']}"
                      f"+{_DRAG['gy'] + e.y_root - _DRAG['py']}")

    def up(_e):
        _DRAG.pop("mv", None)
    w.bind("<ButtonPress-1>", down, add="+")
    w.bind("<B1-Motion>", move, add="+")
    w.bind("<ButtonRelease-1>", up, add="+")
    _MOVE_FN["mv"] = move

def _hand_everywhere(w=None):
    pass
    fixed = 0
    for c in (w or root).winfo_children():
        try:
            clickable = bool(c.bind("<Button-1>") or c.bind("<ButtonPress-1>"))
            if clickable and not str(c.cget("cursor")) and c not in _MOVERS:
                c.configure(cursor="pointinghand")
                fixed += 1
        except Exception:
            pass
        fixed += _hand_everywhere(c)
    return fixed

_MOVERS = [card, topbar, row, thumbs, entwrap]
for _w in _MOVERS:
    _wire_move(_w)
_STRIPS = _edge_strips()
_HANDED = _hand_everywhere()
_TYPING_OUTLINE = {"job": None, "start": None}
try:
    from AppKit import NSWorkspace
    _TYPING_STILL = bool(NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion())
except (ImportError, AttributeError):
    _TYPING_STILL = False

def _sync_typing_outline(_event=None):

    if _TYPING_OUTLINE["job"] is None:
        _TYPING_OUTLINE["job"] = root.after_idle(_tick_typing_outline)

def _tick_typing_outline():
    _TYPING_OUTLINE["job"] = None
    active = (SHOWN["vis"] and not PEND["on"] and ent.winfo_viewable()
              and ent.cget("state") == "normal" and root.focus_displayof() is ent)
    start = _TYPING_OUTLINE["start"]
    if active:
        now = time.monotonic()
        if start is None:
            start = _TYPING_OUTLINE["start"] = now
        wave = .5 - .5 * cos(tau * (now - start) / 2.6)
        level = .8 if _TYPING_STILL else .65 + .35 * wave
        colors = [ui_chip._mix(BG, ACCENT, level * weight)
                  for weight in (.55, 1., .88, .58, .36, .2, .1, 0.)]
        if not _TYPING_STILL:
            _TYPING_OUTLINE["job"] = root.after(50, _tick_typing_outline)
    elif start is not None:
        _TYPING_OUTLINE["start"] = None
        colors = [BORDER, BORDER] + [BG] * 6
    else:
        return
    for _, strip in _STRIPS:
        for item, color in zip(strip.rim, colors):
            strip.itemconfigure(item, fill=color)

_THEME = {"k": "sky" if PROVIDER["now"] == "codex" else sc.get_window_theme("quickbar")}

def _watch_theme():
    pass
    global P, BG, PREV, BORDER, TEXT, GREY, ACCENT
    try:
        v = (sc.load_cfg().get("window_themes") or {}).get("quickbar")
        effective = "sky" if PROVIDER["now"] == "codex" else v
        if v in sc.THEMES and effective != _THEME["k"]:
            _provider_theme()
            _qlog(f"창 색 → {effective}")
    except Exception as _ex:
        _qlog(f"창 색 다시 칠하기 실패: {_ex}")
    root.after(5000, _watch_theme)

root.after(1000, _watch_theme)
_load_accepted()
_draft_restore()
for _record in ACCEPTED.values():
    _watch_accepted(_record)
root.bind("<FocusOut>", on_focus_out)
if os.environ.get("QB_NO_FOCUS") or os.environ.get("QB_REFLOW_TEST"):
    root.focus_force = ent.focus_force = lambda *a, **k: None
root.bind("<FocusIn>", lambda _e=None: SHOWN.update(focused=True))
ent.bind("<FocusIn>", _sync_typing_outline, add="+")
ent.bind("<FocusOut>", _sync_typing_outline, add="+")
root.bind("<Unmap>", _sync_typing_outline, add="+")
root.bind("<Map>", _sync_typing_outline, add="+")
signal.signal(signal.SIGUSR1, lambda *a: root.after(0, on_hotkey))

if os.environ.get("QUICKBAR_IMG_TEST"):
    def _it():
        root.withdraw()
        ent.delete("1.0", "end")
        ent.insert("1.0", "그림 시험")
        r = paste_image()
        print(f"⌘V(그림) → {'그림으로 받음 ✅' if r == 'break' else '글자로 넘김'} "
              f"· 붙은 그림 {len(SHOTS)}장", flush=True)
        send()
        files = sorted(os.listdir(BOX))
        print("비서함에 남은 파일:", [f for f in files][-2:], flush=True)
        gdir = os.path.join(BOX, "그림")
        print("그림 폴더:", sorted(os.listdir(gdir)) if os.path.isdir(gdir) else "없음",
              flush=True)
        os._exit(0)
    root.after(1200, _it)

if os.environ.get("QB_HASHNUM_TEST"):
    def _hn():
        import AppKit as AK
        import types
        from PIL import Image as _Im
        d = os.environ["QB_HASHNUM_TEST"]; os.makedirs(d, exist_ok=True)
        root.attributes("-alpha", 0.0); TOPICS.alpha_max = 0.0
        TOPICS.set([], save=False)
        root.geometry("760x440+120+120"); root.deiconify(); root.update()
        ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", "내용 쓰는 중 #"); ent.mark_set("insert", "end-1c")
        TOPICS.refresh(); root.update(); time.sleep(0.3); root.update()
        rows = list(TOPICS.lst.get(0, "end")); expected = TOPICS.items[1][1]

        def grab(win_filter):
            for w in AK.NSApp.windows():
                if win_filter(w):
                    v = w.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    return rp
            return None

        rpr = grab(lambda w: abs(w.frame().size.width - root.winfo_width()) < 4 and w.isVisible())
        rpp = grab(lambda w: abs(w.frame().size.width - TOPICS.pop.winfo_width()) < 4 and abs(w.frame().size.height - TOPICS.pop.winfo_height()) < 4 and abs(w.frame().size.width - root.winfo_width()) > 20)
        if rpr is not None:
            a = _Im.open(__import__("io").BytesIO(bytes(rpr.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None)))).convert("RGB")
            if rpp is not None:
                b = _Im.open(__import__("io").BytesIO(bytes(rpp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None)))).convert("RGB")
                b.save(os.path.join(d, "2_목록만.png"))
                sc2 = a.width / max(1, root.winfo_width())
                ox, oy = int((TOPICS.pop.winfo_rootx() - root.winfo_rootx()) * sc2), int((TOPICS.pop.winfo_rooty() - root.winfo_rooty()) * sc2)
                x0, y0 = min(0, ox), min(0, oy)
                c = _Im.new("RGB", (max(a.width, ox + b.width) - x0, max(a.height, oy + b.height) - y0), "white")
                c.paste(a, (-x0, -y0)); c.paste(b, (ox - x0, oy - y0)); a = c
            a.save(os.path.join(d, "1_번호목록.png"))

        ent.event_generate("<KeyPress>", keysym="1"); root.update()
        path = "event_generate"
        if not TOPICS.sel and not TOPICS._num:
            TOPICS._digit(types.SimpleNamespace(char="1", state=0, keysym="1")); path = "_digit"
        deadline = time.monotonic() + 1.2
        while time.monotonic() < deadline:
            root.update(); time.sleep(0.01)
        selected = list(TOPICS.sel); text_after = ent.get("1.0", "end-1c")
        TOPICS.set([], save=False); ent.delete("1.0", "end"); ent.insert("1.0", "글 #배"); ent.mark_set("insert", "end-1c")
        TOPICS.refresh(); root.update()
        search_ok = TOPICS._digit(types.SimpleNamespace(char="3", state=0, keysym="3")) is None
        TOPICS.close(); TOPICS.set([], save=False); ent.delete("1.0", "end"); ent.insert("1.0", "#"); ent.mark_set("insert", "end-1c")
        TOPICS.refresh(); root.update()
        two_ok = False
        if len(TOPICS.items) >= 13:
            twelfth = TOPICS.items[12][1]
            TOPICS._digit(types.SimpleNamespace(char="1", state=0, keysym="1"))
            TOPICS._digit(types.SimpleNamespace(char="2", state=0, keysym="2"))
            two_ok = TOPICS.sel == [twelfth]
        print(json.dumps(dict(rows_first5=rows[:5], expected_2nd=expected, sel_after_2=selected, text_after_2=text_after,
                              ok_2=selected == [expected] and "#" not in text_after, path=path,
                              search_digit_returns_none=search_ok, two_digit_ok=two_ok), ensure_ascii=False), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _hn)

if os.environ.get("QB_PEEL_TEST"):

    def _pt():
        global toast
        root.title("🔴 [일꾼] 빠른비서 시험 중")
        R, log = {}, []
        toast = lambda text, ok=True, **k: log.append(text)
        _hide0 = globals()["hide"]
        globals()["hide"] = lambda *a, **k: log.append("HIDE")
        L = {"open": False, "cur": None}
        TOPICS.is_open = lambda: L["open"]
        TOPICS._cur = lambda: L["cur"]
        TOPICS._select = lambda i: L.update(cur=i)
        TOPICS.close = lambda: (L.update(open=False, cur=None), setattr(TOPICS, "frag", None))
        tn = qb_topics.names()[:2]
        ent.delete("1.0", "end"); ent.insert("1.0", "시험 글")
        def burst(k, t0=1000.0):
            out = []
            for i in range(k):
                log.clear(); r = _esc_stage(t0 + i * 0.2); out.append((r, list(log)))
            return out
        def reset():
            ESCB.update(n=0, t=0.0, z=0); log.clear(); PEEL["undo"].clear(); SHOTS[:] = []
            TOPICS.set(tn, save=False); L.update(open=True, cur=1); TOPICS.frag = "배"
        tn3 = (tn + qb_topics.names()[2:3])[:3]
        from PIL import Image as _I
        imgs = []
        for k in range(2):
            pth = f"/tmp/qb_peel_img{k}.png"; _I.new("RGB", (60, 60), (200, 80 + k * 60, 80)).save(pth); imgs.append(pth)
        def reset3(pics=2, hl=None):
            reset(); TOPICS.set(tn3, save=False); L.update(cur=hl); SHOTS[:] = imgs[:pics]; ESCB.update(z=0); UNDO_SHOTS.clear()
        out = {}
        reset3(); o = burst(8)
        out["그림2+배지3, Esc×1..8"] = [{"n": k + 1, "결과": x[0], "남은그림": None, "토스트": x[1]} for k, x in enumerate(o)]

        reset3(); st = []
        for k in range(9):
            log.clear(); r = _esc_stage(1000.0 + k * 0.2); st.append((k + 1, r, len(SHOTS), len(TOPICS.sel), L["open"]))
        R["그림2+배지3 (Esc번호,결과,남은그림,남은배지,목록열림)"] = st
        reset3(0); st = []
        for k in range(6):
            r = _esc_stage(2000.0 + k * 0.2); st.append((k + 1, r, len(SHOTS), len(TOPICS.sel), L["open"]))
        R["그림0+배지3"] = st
        reset3(2, hl=1); r = _esc_stage(3000.0); R["고른줄 있으면 Esc1=선택해제"] = (r, len(SHOTS), L["cur"])
        r = _esc_stage(3000.2); R["그다음 Esc=그림"] = (r, len(SHOTS))
        reset3(1); burst(1); okp = False
        try:
            UNDO_SHOTS_n = len(UNDO_SHOTS); undo_all(); okp = len(SHOTS) == 1
        except Exception as ex:
            okp = repr(ex)
        R["⌘Z 그림 되붙임"] = {"UNDO 기록": UNDO_SHOTS_n, "그림 복원": okp}
        reset3(0); burst(4); okb = peel_undo(); R["⌘Z 배지 하나 되붙임"] = {"되돌림": okb, "배지": len(TOPICS.sel)}
        R["본문"] = ent.get("1.0", "end-1c")
        reset(); TOPICS.set([], save=False); L.update(open=False, cur=None); TOPICS.frag = None; log.clear()
        R["풀게없음 1번"] = {"결과": _esc_stage(2000.0), "기록": list(log)}
        reset(); _esc_stage(3000.0); r = _esc_stage(3001.0)
        R["간격 1초 뒤 새묶음"] = {"결과": _esc_stage(3002.5), "n": ESCB["n"]}
        reset(); TOPICS.set([], save=False); L.update(open=False, cur=None); TOPICS.frag = None
        STT["start"] = 1.0; log.clear(); rr = esc_top(); STT["start"] = None
        R["받아쓰기 중 esc_top"] = {"반환": rr, "기록": list(log), "n": ESCB["n"]}
        PEND["on"] = True; log.clear(); rr = esc_top(); PEND["on"] = False
        R["전송 카운트다운 중 esc_top"] = {"반환": rr, "기록": list(log)}
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _pt)

if os.environ.get("QB_KEYNUM_TEST"):
    def _kn():
        import types
        R = {}
        TOPICS.alpha_max = 0.0
        st = {"open": True}
        TOPICS.is_open = lambda: st["open"]
        names = ["t%02d" % k for k in range(20)]
        took = []
        TOPICS.take = lambda i: took.append(i)
        def openlist(nitems=20):
            TOPICS.frag = ""; TOPICS.items = [("pick", x) for x in names[:nitems]]
            TOPICS.lst.delete(0, "end")
            for x in names[:nitems]: TOPICS.lst.insert("end", x)
            TOPICS._select(0); TOPICS.armed = True; st["open"] = True; took.clear()
        def E(vk=0, ch="", state=0):
            return types.SimpleNamespace(keycode=vk << 24, char=ch, state=state, keysym=ch)
        vks = [50, 18, 19, 20, 21, 23, 22, 26, 28, 25, 29, 27, 24]
        res = []
        for idx, vk in enumerate(vks):
            openlist(); r = TOPICS._digit(E(vk, "x")); res.append((idx + 1, took[:] == [idx + 1], r))
        R["키자리 ₩1..=  → 줄 1..13"] = all(x[1] for x in res)
        openlist(); TOPICS._digit(E(0, "₩")); R["글자 ₩(한글) → 줄1"] = took == [1]
        openlist(); TOPICS._digit(E(0, "`")); R["글자 ` → 줄1"] = took == [1]
        openlist(); TOPICS._digit(E(0, "0")); R["글자 0 → 줄11"] = took == [11]
        openlist(5); r = TOPICS._digit(E(24, "=")); R["범위 밖 = (5줄) → 안 고르고 break"] = (took == [] and r == "break")
        openlist(); TOPICS.frag = "ab"; r = TOPICS._digit(E(18, "1")); R["거르는 중엔 글자 그대로"] = (r is None and took == [])
        openlist(); r = TOPICS._digit(E(18, "1", state=0x8)); R["⌘1 은 안 건드림"] = r is None
        openlist(); r = TOPICS._digit(E(0, "a")); R["일반 글자 a"] = r is None
        st["open"] = False; r = TOPICS._digit(E(18, "1")); R["목록 닫힘"] = r is None
        openlist(); R["라벨"] = [TOPICS.lst.get(0)]

        lab = [(" ⏎   x" if i == 0 else f" {qb_topics.NUM_KEYS[i - 1]}.  x" if i <= 13 else "     x") for i in range(15)]
        R["라벨 미리보기"] = [l.split("x")[0].strip() for l in lab]

        openlist(); ent.focus_set(); root.update()
        def gen(seq, want):
            for _ in range(15):
                ent.event_generate(seq, when="now"); root.update()
                if TOPICS._cur() == want: return True
            return False
        R["↑ 첫줄→끝(19)"] = gen("<Up>", 19) and TOPICS.lst.yview()[1] >= 0.999
        R["↓ 끝→첫줄"] = gen("<Down>", 0) and TOPICS.lst.yview()[0] <= 0.001
        TOPICS._select(7)
        R["⌘↓ → 끝"] = gen("<Command-Down>", 19)
        R["⌘↑ → 첫줄"] = gen("<Command-Up>", 0)
        st["open"] = False; TOPICS._select(None)
        ent.delete("1.0", "end"); ent.insert("1.0", "a\nb\nc"); ent.mark_set("insert", "1.0")
        for _ in range(15):
            ent.event_generate("<Command-Down>", when="now"); root.update()
            if ent.index("insert") != "1.0": break
        R["목록 닫힘 ⌘↓ = 입력칸 끝"] = ent.index("insert") == ent.index("end-1c")
        bad = [k for k, v in R.items() if v is False]
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        print("RESULT", "FAIL " + str(bad) if bad else "PASS", flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _kn)

if os.environ.get("QB_DIVR_TEST"):

    def _dv():
        from PIL import Image as _I
        img = "/tmp/qb_divr_test.png"; _I.new("RGB", (200, 200), (200, 80, 80)).save(img)
        R = {}
        root.geometry("760x300+200+200")
        def m(tag):
            root.update(); root.update_idletasks(); _div_layout(); root.update_idletasks()
            rx = root.winfo_rootx()
            lx0 = _div_line.winfo_rootx() - rx; lw = _div_line.winfo_width()
            R[tag] = {"창폭": root.winfo_width(), "카드폭": card.winfo_width(), "구분줄 보임": bool(_div_line.winfo_ismapped()),
                      "줄 x시작": lx0, "줄 x끝": lx0 + lw, "카드 오른쪽끝-줄끝": card.winfo_rootx() - rx + card.winfo_width() - (lx0 + lw),
                      "안내글 끝 x": hint.winfo_rootx() - rx + hint.winfo_reqwidth(), "줄시작-안내글끝": lx0 - (hint.winfo_rootx() - rx + hint.winfo_reqwidth()),
                      "divider폭,부모": (divider.winfo_width(), str(divider.master), divider.winfo_manager()), "hint x,req": (hint.winfo_x(), hint.winfo_reqwidth()), "그림칸 x시작": thumbs_bar.winfo_rootx() - rx, "그림 아래끝-구분줄 세로간격": _div_line.winfo_rooty() - (thumbs_bar.winfo_rooty() + thumbs_bar.winfo_height())}
        SHOTS[:] = [img]; paint_thumbs(); m("넓음")
        root.geometry("300x300+200+200"); m("좁음 300")
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _dv)

if os.environ.get("QB_FOCUS_TEST"):

    def _ft():
        R = {}
        ent.delete("1.0", "end"); ent.insert("1.0", "시험 글")
        def last():
            try:
                return str(root.tk.call("focus", "-lastfor", str(root)))
            except Exception as ex:
                return repr(ex)
        def snap(tag):
            R[tag] = {"state": str(ent.cget("state")), "포커스=입력칸": last() == str(ent), "insertwidth": int(float(ent.cget("insertwidth"))), "커서색≠배경": str(ent.cget("insertbackground")).lower() != str(ent.cget("bg")).lower()}
        def break_all():
            PEND["on"] = False; ent.config(state="disabled", insertwidth=0, insertbackground=str(ent.cget("bg"))); send_btn.focus_set()

        _pend_begin(1.0); R["대기 중"] = {"state": str(ent.cget("state"))}
        _pend_cancel(); root.update(); snap("1_보내기취소 뒤")

        break_all(); snap("2_잠김+커서0+포커스딴곳(복구 전)")
        root.winfo_viewable = lambda: True
        root.focus_get = lambda: root.nametowidget(last()) if last().startswith(".") else None
        r = _ensure_typable("시험"); snap("2_복구 뒤"); R["2_복구했나"] = r

        break_all(); TOPICS.set(["가"], save=False); TOPICS.frag = None; _esc_stage(5000.0); _ensure_typable("Esc"); snap("3_Esc단계 뒤")

        break_all(); TOPICS.close(); _ensure_typable("목록닫음"); snap("4_# 목록 닫은 뒤")

        break_all(); STT["start"] = None; _ensure_typable("받아쓰기취소"); snap("5_받아쓰기 취소 뒤")

        break_all(); SHOWN["vis"] = True; _grab(); snap("6_보이기(_grab) 뒤")

        PEND["on"] = True; ent.config(state="disabled"); _ensure_typable("대기중"); R["7_대기 중엔 그대로 잠김"] = str(ent.cget("state")) == "disabled"; PEND["on"] = False

        ent.config(state="normal"); send_btn.focus_set(); STT["start"] = 1.0; _ensure_typable("받아쓰는중"); R["8_받아쓰기 중 포커스 안 건드림"] = last() == str(send_btn); STT["start"] = None

        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _ft)

if os.environ.get("QB_KEY_TEST"):

    def _kt():
        globals()["toast"] = lambda *a, **k: None
        errs = []
        root.report_callback_exception = lambda *a: errs.append(repr(a[1]))
        def pump(t=0.15):
            t0 = time.time()
            while time.time() - t0 < t:
                root.update(); time.sleep(0.01)
        def txt(): return ent.get("1.0", "end-1c")
        def lines(): return int(ent.index("end-1c").split(".")[0])
        def key(k):
            m = lambda: (txt(), ESCB["t"])
            b = m()
            for _ in range(20):
                ent.event_generate(k, when="now"); pump(0.08)
                if m() != b:
                    return
        def fresh():
            ent.config(state="normal"); ent.delete("1.0", "end"); ent.focus_set(); pump()
            for _ in range(40):
                ent.event_generate("<Key-z>", when="now"); pump(0.05)
                if txt():
                    break
            ent.delete("1.0", "end"); pump(0.05)
        res = []
        def check(name, got, want_text, want_lines):
            ok = got == want_text and lines() == want_lines
            res.append(ok)
            print(f"{'PASS' if ok else 'FAIL'}  {name}: 글={got!r} (기대 {want_text!r}) 줄수={lines()} (기대 {want_lines})", flush=True)
        fresh(); key("<Key-a>"); key("<Return>"); key("<Key-b>")
        check("a,Return,b", txt(), "a\nb", 2)

        fresh(); TOPICS.set(qb_topics.names()[:2], save=False); SHOTS[:] = []; ESCB.update(n=0, t=0.0, z=0)
        for _ in range(3):
            key("<Escape>")
        print("  [진단] Esc 뒤", {"배지": len(TOPICS.sel), "state": str(ent.cget("state")), "창": root.state(), "PEND": PEND["on"], "STT": STT["start"], "ESCB": dict(ESCB)}, flush=True)
        fresh(); key("<Key-x>"); key("<Return>"); key("<Key-y>")
        print("  [진단] x,Return,y 뒤", {"state": str(ent.cget("state")), "lastfor": root.tk.call("focus","-lastfor",str(root)), "ent": str(ent), "글": txt()}, flush=True)
        check("Esc 3번 뒤 x,Return,y", txt(), "x\ny", 2)
        fresh(); key("<Key-p>"); key("<Return>"); key("<Return>"); key("<Key-q>")
        check("p,Return,Return,q", txt(), "p\n\nq", 3)
        res.append(not errs); print(f"{'PASS' if not errs else 'FAIL'}  Tk 콜백 오류 {len(errs)}건 {errs[:2]}", flush=True)
        print("RESULT", "PASS" if all(res) else "FAIL", f"{sum(res)}/{len(res)}", flush=True)
        os._exit(0 if all(res) else 1)
    root.withdraw()
    root.after(700, _kt)

if os.environ.get("QB_RELOAD_TEST"):

    def _rt():
        globals()["toast"] = lambda *a, **k: None
        here = os.path.dirname(os.path.abspath(__file__))
        assert os.environ.get("QB_RELOAD_TEST") == "copy" and "claude_hooks" not in here.split(os.sep)[-1:], "복사본에서만 돌린다"
        res = []
        def check(name, ok, extra=""):
            res.append(bool(ok)); print(f"{'PASS' if ok else 'FAIL'}  {name} {extra}", flush=True)
        def pump(t=0.15):
            t0 = time.time()
            while time.time() - t0 < t:
                root.update(); time.sleep(0.01)
        txt = lambda: ent.get("1.0", "end-1c")
        loaded = {m: (m in sys.modules) for m in _PRELOAD}
        check("미리 읽은 모듈", all(loaded.values()), f"{sum(loaded.values())}/{len(loaded)} 안 읽힌 것={[m for m, v in loaded.items() if not v]} 실패={PRELOAD_FAIL}")
        before = {m: id(sys.modules.get(m)) for m in _PRELOAD}
        for f in ("send_ui.py", "esc_cancel.py", "qb_topics.py", "stt_shared.py", "ui_chip.py", "popup_zoom.py"):
            pth = os.path.join(here, f)
            with open(pth, "a", encoding="utf-8") as fh:
                fh.write("\nraise RuntimeError('섞이면 안 되는 새 코드')\n")
        time.sleep(1.6)
        check("코드 바뀐 걸 감지", any(sc.code_changed(f, _STARTED) for f in _QB_FILES))
        spawned = []
        globals()["_spawn_slot"] = lambda n, warm, pos=None: spawned.append((n, warm))
        _ensure_warm(); check("바뀐 뒤 예비 창 안 데움", spawned == [], f"spawn={spawned}")
        try:
            import send_ui, popup_zoom, stt_shared; ok = True
        except Exception as ex:
            ok = False; print("  늦은 import 오류", repr(ex))
        check("늦은 import 가 새 코드를 안 읽음", ok and before["send_ui"] == id(sys.modules["send_ui"]))
        try:
            TOPICS.paint(); paint_thumbs(); _pend_begin(1.0); _pend_cancel(); pump(); ok = True
        except Exception as ex:
            ok = False; print("  경로 오류", repr(ex))
        check("보내기 대기→취소·배지·그림 경로 정상", ok)
        def key(k):
            b = txt()
            for _ in range(20):
                ent.event_generate(k, when="now"); pump(0.08)
                if txt() != b:
                    return
        ent.config(state="normal"); ent.delete("1.0", "end"); ent.focus_set(); pump()
        for _ in range(40):
            ent.event_generate("<Key-z>", when="now"); pump(0.05)
            if txt(): break
        ent.delete("1.0", "end"); pump(0.05)
        key("<Key-a>"); key("<Return>"); key("<Key-b>")
        check("바뀐 뒤 a,Return,b → 'a\\nb' 2줄", txt() == "a\nb" and int(ent.index("end-1c").split(".")[0]) == 2, repr(txt()))
        print("RESULT", "PASS" if all(res) else "FAIL", f"{sum(res)}/{len(res)}", flush=True)
        os._exit(0 if all(res) else 1)
    root.withdraw()
    root.after(900, _rt)

if os.environ.get("QB_ALIGN_TEST"):

    def _al():
        from PIL import Image as _I
        img = "/tmp/qb_align_test.png"; _I.new("RGB", (200, 200), (200, 80, 80)).save(img)
        R = {}
        root.geometry("768x300+200+200"); tn = qb_topics.names()[:6]
        def m(tag):
            root.update(); root.update_idletasks()
            bx = TOPICS.bar.winfo_rootx(); bw = TOPICS.bar.winfo_width()
            ch = sorted({(w.winfo_rooty() - TOPICS.bar.winfo_rooty(), w.winfo_rootx() - bx) for w in TOPICS.chips.winfo_children()})
            th = thumbs_bar
            R[tag] = {"bar폭": bw, "태그(줄y,x)": ch, "그림칸 x": (th.winfo_rootx() - bx) if th.winfo_ismapped() else None,
                      "그림칸 오른쪽끝": (th.winfo_rootx() - bx + th.winfo_width()) if th.winfo_ismapped() else None,
                      "태그 줄 수": len({c[0] for c in ch})}
        TOPICS.set(tn[:2], save=False); SHOTS[:] = [img]; paint_thumbs(); m("넓음 태그2 그림1")
        TOPICS.set(tn, save=False); SHOTS[:] = [img, img, img]; paint_thumbs(); m("태그6 그림3")
        root.geometry("420x300+200+200"); m("좁음 420px")
        SHOTS[:] = []; paint_thumbs(); m("그림 없음")
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _al)

if os.environ.get("QB_TOPICLIST_TEST"):

    def _tl():
        import AppKit as AK
        from PIL import Image as _Im
        d = os.environ["QB_TOPICLIST_TEST"]; os.makedirs(d, exist_ok=True)
        R = {}
        root.attributes("-alpha", 0.0)
        TOPICS.alpha_max = 0.0
        TOPICS.set([], save=False)

        def grab(win_filter):
            for w in AK.NSApp.windows():
                if not w.isVisible() and not win_filter(w):
                    continue
                if win_filter(w):
                    v = w.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    return rp
            return None

        def png(rp, path):
            rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(path, True)

        def case(tag, geo, text, sel=()):
            root.geometry(geo); root.deiconify(); root.update(); time.sleep(0.2); root.update()
            TOPICS.set(list(sel), save=False)
            ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", text); ent.mark_set("insert", "end-1c"); root.update()
            TOPICS.refresh(); root.update(); time.sleep(0.3); root.update()
            rr = lambda w: (w.winfo_rootx(), w.winfo_rooty(), w.winfo_rootx() + w.winfo_width(), w.winfo_rooty() + w.winfo_height())
            sendr, entr, barr, chr_, popr = rr(sendcol), rr(entwrap), rr(TOPICS.bar), rr(TOPICS.chips), (TOPICS.pop.winfo_rootx(), TOPICS.pop.winfo_rooty(), TOPICS.pop.winfo_rootx() + TOPICS.pop.winfo_width(), TOPICS.pop.winfo_rooty() + TOPICS.pop.winfo_height())
            opened = TOPICS.is_open()
            ov = lambda a, b: not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
            R[tag] = {"목록 열림": opened, "목록 칸": popr, "전송 단추 칸": sendr, "입력칸": entr, "배지 줄": barr, "배지 묶음": chr_,
                      "목록이 입력칸 가림": ov(popr, entr), "목록이 전송 칸 가림": ov(popr, sendr),
                      "목록 위치": "전송 칸 아래·배지 줄 위" if (popr[1] >= sendr[3] and popr[3] <= barr[1] + 1) else ("배지 줄 아래(창 밖)" if popr[1] >= barr[3] else "창 위/기타"),
                      "목록 왼쪽 = 전송 칸 왼쪽": abs(popr[0] - sendr[0]) <= 2,
                      "배지 묶음 오른쪽 끝 ≈ 배지 줄 오른쪽 끝": abs(chr_[2] - barr[2]) <= 3}
            rpr = grab(lambda w: abs(w.frame().size.width - root.winfo_width()) < 4 and w.isVisible()); rpp = grab(lambda w: w.isVisible() and abs(w.frame().size.width - TOPICS.pop.winfo_width()) < 4 and w.frame().size.height < 500 and abs(w.frame().size.width - root.winfo_width()) > 20)
            if rpr is not None:
                a = _Im.open(__import__("io").BytesIO(bytes(rpr.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None)))).convert("RGB")
                sc2 = a.width / max(1, root.winfo_width())
                if opened and rpp is not None:
                    b = _Im.open(__import__("io").BytesIO(bytes(rpp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None)))).convert("RGB")
                    a.paste(b, (int((popr[0] - root.winfo_rootx()) * sc2), int((popr[1] - root.winfo_rooty()) * sc2)))
                a.save(os.path.join(d, tag + ".png")); R[tag]["그림"] = tag + ".png"
            TOPICS.close(); root.update(); time.sleep(0.4); root.update()

        case("A_배지없음_#입력_높은창", "760x440+120+120", "내용 쓰는 중 #")
        case("B_배지있음_#입력_높은창", "760x440+120+120", "내용 쓰는 중 #", sel=("위젯", "학교A"))
        case("C_#말풍_걸러보기", "760x440+120+120", "내용 #말풍")
        case("D_낮은창_#입력", "760x230+120+120", "한 줄 #")
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(700, _tl)

if os.environ.get("QB_UNDOSEND_TEST"):

    def _us():
        import AppKit as AK
        from PIL import Image as _Im
        d = os.environ["QB_UNDOSEND_TEST"]; os.makedirs(d, exist_ok=True)
        source_png = os.path.join(d, "첨부.png")
        _Im.new("RGB", (120, 80), (217, 119, 87)).save(source_png)
        source_doc = os.path.join(d, "문서.pdf")
        Path(source_doc).write_text("x")
        got = []
        import delivery_log as _dl
        acked = []
        def mock_outbox(sid, message, **_k):
            stamp = time.time()
            got.append((stamp, message))
            acked.append({"sent": stamp, "to": sid, "picked_at": stamp})
            return sid, stamp
        sc.outbox_add = mock_outbox
        sc.qb_target_sid = lambda _title: "test-quickbar"
        _dl.records = lambda **_k: acked
        import card_producer as _cp
        _cp.emit_quick = lambda *a, **k: (True, 0.0)
        sc.room_status = lambda sid: "busy"
        bad = 0
        _pend_file_rm()
        shotdir = os.environ.get("QB_UNDOSEND_SHOT")
        if shotdir:
            os.makedirs(shotdir, exist_ok=True)

        def snap(name):
            if not shotdir:
                return
            try:
                root.update(); card.update_idletasks()
                for w in AK.NSApp.windows():
                    if not w.isVisible():
                        continue
                    v = w.contentView()
                    rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    if rp.size().width > 300:
                        out = os.path.join(shotdir, name)
                        rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(out, True)
                        print("그림:", out, flush=True)
                        return
            except Exception as ex:
                print("그림 못 만듦 —", ex, flush=True)

        def pump(cond, tmax=6.0):
            t0 = time.time()
            while not cond() and time.time() - t0 < tmax:
                root.update(); time.sleep(0.01)
            return time.time() - t0

        fixture_shots, fixture_files = [], []

        def fill(text="보내기 취소 시험 글\n둘째 줄 가나다"):
            ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", text)
            ent.mark_set("insert", "2.3")
            del SHOTS[:]; del FILES[:]
            SHOTS.append(ATTACHMENTS.keep(source_png))
            FILES.append(ATTACHMENTS.keep(source_doc))
            fixture_shots[:] = SHOTS
            fixture_files[:] = FILES
            if TOPICS:
                TOPICS.set(["시험주제"], save=False)
            paint_thumbs(); root.update()

        def label():
            return getattr(send_btn, "_t", None)

        def btn_text():
            try:
                return [send_btn.itemcget(i, "text") for i in send_btn.find_all() if send_btn.type(i) == "text"][0]
            except Exception:
                return "?"

        root.attributes("-alpha", 0.0)
        root.geometry("820x230+-6000+-6000"); root.deiconify(); root.update(); SHOWN["focused"] = True
        os.environ["QB_SEND_DELAY"] = "3"

        fill(); orig = ent.get("1.0", "end-1c")
        send()
        pump(lambda: PEND["on"], 1.0); root.update()
        ok1 = PEND["on"] and ent.get("1.0", "end-1c") == "" and str(ent.cget("state")) == "disabled" and not SHOTS and not FILES and not got and entry_keys.load_quickbar_draft(DRAFT_KEY)["text"] == orig
        bad += 0 if ok1 else 1
        print(f"① ⌘Enter → 기다림 {PEND['on']} · 입력칸 비움 {ent.get('1.0','end-1c')==''} · 잠금 {ent.cget('state')} · 우편함 {len(got)}건 · 보관본 파일 {os.path.exists(PEND_F)} · 단추 「{btn_text()}」 {'✅' if ok1 else '❌'}", flush=True)
        snap("1_보내기취소_3초_단추.png")

        class _Ev:
            keysym = "z"; keycode = 6 << 24; state = 0x8
        _cmdkey(_Ev())
        root.update()
        ok2 = (not PEND["on"] and ent.get("1.0", "end-1c") == orig and ent.index("insert") == "2.3" and SHOTS == fixture_shots
               and FILES == fixture_files and (not TOPICS or TOPICS.sel == ["시험주제"]) and not got and not os.path.exists(PEND_F)
               and str(ent.cget("state")) == "normal")
        bad += 0 if ok2 else 1
        print(f"② ⌘Z → 글 같음 {ent.get('1.0','end-1c')==orig} · 커서 {ent.index('insert')} · 그림 {len(SHOTS)}장 · 파일 {len(FILES)}개 · 주제 {TOPICS.sel if TOPICS else '-'} · 우편함 {len(got)}건 · 보관본 지워짐 {not os.path.exists(PEND_F)} · 단추 「{btn_text()}」 {'✅' if ok2 else '❌'}", flush=True)
        snap("2_취소뒤_글그림_되살아남.png")

        _cmdkey(_Ev()); root.update()
        ok2b = ent.get("1.0", "end-1c") == orig
        bad += 0 if ok2b else 1
        print(f"②-b 취소 뒤 ⌘Z 한 번 더 → 글 그대로 {ok2b} {'✅' if ok2b else '❌'}", flush=True)

        send(); pump(lambda: PEND["on"], 1.0)
        send_btn.event_generate("<Button-1>", x=6, y=6); root.update()
        ok3 = not PEND["on"] and ent.get("1.0", "end-1c") == orig and SHOTS == fixture_shots and not got
        bad += 0 if ok3 else 1
        print(f"③ 「보내기 취소」 단추 → 취소 {not PEND['on']} · 글 같음 {ent.get('1.0','end-1c')==orig} · 그림 {len(SHOTS)}장 · 우편함 {len(got)}건 {'✅' if ok3 else '❌'}", flush=True)

        time.sleep(0.6)
        send(); pump(lambda: PEND["on"], 1.0)
        time.sleep(0.6); send(); root.update(); send(_ready=True); root.update()
        ok4 = PEND["on"] and not got
        bad += 0 if ok4 else 1
        print(f"④ 기다리는 중 ⌘Enter 두 번 더 → 여전히 한 번 기다림 {PEND['on']} · 우편함 {len(got)}건 {'✅' if ok4 else '❌'}", flush=True)
        _pend_cancel(); root.update()

        os.environ["QB_SEND_DELAY"] = os.environ.get("QB_US_DELAY5", "1.5")
        time.sleep(0.6); fill(); t_send = time.time()
        send(); pump(lambda: PEND["on"], 1.0)
        snap("3_보내기취소_대기중_1.5초.png")
        pump(lambda: bool(got) and not ent.get("1.0", "end-1c"), 6.0); t_got = got[0][0] if got else 0
        waited = t_got - t_send
        m = got[0][1] if got else ""
        _d5 = float(os.environ["QB_SEND_DELAY"]); ok5 = bool(got) and _d5 - 0.1 <= waited <= _d5 + 1.1 and "보내기 취소 시험 글" in m and "![](" in m and "📎" in m and "#시험주제" in m and ent.get("1.0", "end-1c") == "" and not os.path.exists(PEND_F) and not PEND["on"]
        bad += 0 if ok5 else 1
        print(f"⑤ 취소 안 함 → {waited:.1f}초 뒤 전송 {bool(got)} · 글 {'보내기 취소 시험 글' in m} · 그림링크 {'![](' in m} · 파일 {'📎' in m} · 주제 {'#시험주제' in m} · 입력칸 비움 {ent.get('1.0','end-1c')==''} · 보관본 지워짐 {not os.path.exists(PEND_F)} {'✅' if ok5 else '❌'}", flush=True)
        print("   보낸 글:", m.replace("\n", " ⏎ ")[:110], flush=True)

        root.deiconify(); root.attributes("-alpha", 0.0); root.update()
        n0 = len(got); time.sleep(0.6); fill("꺼짐 복구 시험 글")
        send(); pump(lambda: PEND["on"], 1.0)
        saved = entry_keys.load_quickbar_draft(DRAFT_KEY)["composition"]
        _pend_stop()
        _pend_put(saved)
        ok6 = (ent.get("1.0", "end-1c") == "꺼짐 복구 시험 글" and
               SHOTS == fixture_shots and FILES == fixture_files and len(got) == n0)
        bad += 0 if ok6 else 1
        print(f"⑥ 저장된 초안 복원 → 글·첨부 그대로, 전송 없음 {'✅' if ok6 else '❌'}", flush=True)

        os.environ["QB_SEND_DELAY"] = "0"
        ent.delete("1.0", "end"); del SHOTS[:]; del FILES[:]; time.sleep(0.6)
        ent.insert("1.0", "바로 보내기 시험"); n0 = len(got)
        send(); pump(lambda: len(got) > n0, 2.0)
        ok7 = len(got) == n0 + 1 and not PEND["on"]
        bad += 0 if ok7 else 1
        print(f"⑦ 대기 0초 → 바로 전송 {len(got) == n0 + 1} · 기다림 없음 {not PEND['on']} {'✅' if ok7 else '❌'}", flush=True)

        os.environ["QB_SEND_DELAY"] = "1.0"
        ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", "먼저 보낼 글"); n0 = len(got); time.sleep(0.6)
        send(); pump(lambda: PEND["on"], 1.0)
        ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", "새로 쓰던 글")
        pump(lambda: len(got) > n0, 4.0); pump(lambda: ent.get("1.0", "end-1c") == "새로 쓰던 글", 1.5)
        ok8 = len(got) == n0 + 1 and "먼저 보낼 글" in got[-1][1] and ent.get("1.0", "end-1c") == "새로 쓰던 글"
        bad += 0 if ok8 else 1
        print(f"⑧ 보내기 대기 중 새 글 → 보낸 뒤 입력칸 「{ent.get('1.0','end-1c')}」 {'✅' if ok8 else '❌'}", flush=True)
        ent.delete("1.0", "end"); ent.insert("1.0", "취소할 글"); time.sleep(0.6)
        send(); pump(lambda: PEND["on"], 1.0)
        ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", "덧붙인 글")
        _pend_cancel(); root.update()
        ok9 = ent.get("1.0", "end-1c") == "취소할 글\n덧붙인 글"
        bad += 0 if ok9 else 1
        print(f"⑨ 대기 중 새 글 + 취소 → {ent.get('1.0','end-1c')!r} {'✅' if ok9 else '❌'}", flush=True)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(700, _us)

if os.environ.get("QB_MENT_TEST"):

    def _mt():
        import mention_tags as _m
        got = []
        sc.outbox_add = lambda sid, message, **_k: (got.append(message), (sid, time.time()))[1]
        sc.qb_target_sid = lambda _t: "test-quickbar"
        import card_producer as _cp
        _cp.emit_quick = lambda *a, **k: (True, 0.0)
        sc.room_status = lambda sid: "busy"
        import delivery_log as _dl
        _dl.records = lambda **_k: []
        root.attributes("-alpha", 0.0); root.geometry("820x230+-6000+-6000"); root.deiconify(); root.update(); SHOWN["focused"] = True
        TOPICS.alpha_max = MENT.alpha_max = 0.0
        R, bad = {}, 0
        def chk(name, ok, extra=""):
            nonlocal bad
            bad += 0 if ok else 1
            R[name] = ("✅ " if ok else "❌ ") + str(extra)
        MENT.set([], save=False); TOPICS.set([], save=False)
        ent.delete("1.0", "end"); ent.insert("1.0", "회의 @"); ent.mark_set("insert", "end-1c"); MENT.refresh(); root.update()
        chk("1 @ 치면 목록", MENT.is_open() and not TOPICS.is_open() and len(MENT.items) == len(_m.names()), len(MENT.items))
        MENT.take(2); root.update()
        chk("2 고르면 배지·글에서 @ 빠짐", MENT.sel == [_m.names()[2]] and ent.get("1.0", "end-1c") == "회의 ", MENT.sel)
        TOPICS.set(["시험주제"], save=False)
        ent.delete("1.0", "end"); ent.insert("1.0", f"내일 회의 합시다 {time.time():.0f} @동료A 도")
        sn = _pend_snap()
        chk("3 초안에 mentions", sn["mentions"] == MENT.sel, sn["mentions"])
        MENT.set(["동료B"], save=False)
        os.environ["QB_SEND_DELAY"] = "0"; time.sleep(0.6)
        set_provider("claude"); root.update()
        send(); t0 = time.time()
        while not got and time.time() - t0 < 4: root.update(); time.sleep(0.01)
        m = got[0] if got else ""
        chk("4 보낸 글 끝에 @배지", "@동료B" in m and "#시험주제" in m, m.replace("\n", " ⏎ ")[-60:])
        chk("4b 글 속 @동료A 은 그대로 한 번만", m.count("@동료A") == 1, m.count("@동료A"))
        chk("5 보낸 뒤 배지 비움", not MENT.sel and not TOPICS.sel, (MENT.sel, TOPICS.sel))

        ESCB.update(n=0, t=0.0, z=0); PEEL["undo"].clear(); SHOTS[:] = []
        ent.delete("1.0", "end"); ent.insert("1.0", "글"); TOPICS.set(["시험주제"], save=False); MENT.set(["동료A", "동료B"], save=False)
        st = []
        for k in range(7):
            r = _esc_stage(1000.0 + k * 0.2); st.append((r, len(TOPICS.sel), len(MENT.sel)))
        R["6 Esc 연타 (결과,남은주제,남은@)"] = st
        chk("6 @ 도 하나씩 떼어짐", st[-1][2] == 0 and any(x[0] == "@태그" for x in st) and ent.get("1.0", "end-1c") == "글")
        chk("6b ⌘Z 로 @ 되붙임", peel_undo() and len(MENT.sel) == 1, MENT.sel)
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(1 if bad else 0)
    root.withdraw()
    root.after(700, _mt)

if os.environ.get("QB_STAY_TEST"):

    def _st2():
        d = os.environ["QB_STAY_TEST"]; os.makedirs(d, exist_ok=True)
        for nm in ("발표.pptx", "보고서.pdf", "한글문서.hwp"):
            open(os.path.join(d, nm), "w").write("x")
        bad = 0
        root.attributes("-alpha", 0.0)
        root.geometry("760x160+-6000+-6000"); root.deiconify()
        root.update(); SHOWN["at"] = 0.0; SHOWN["focused"] = True
        root.focus_displayof = lambda *_a: None

        sc._set("quickbar_fold_on_blur", False)
        sc._set("quickbar_hide_on_blur", False)
        on_focus_out(); root.update(); time.sleep(0.3); root.update()
        st1 = root.state()
        ok1 = st1 == "normal"; bad += 0 if ok1 else 1
        print(f"① 기본(떠 있기) · 딴 곳 누름 → state={st1} "
              f"{'✅ 안 사라짐' if ok1 else '❌ 사라짐'}", flush=True)

        sc._set("quickbar_hide_on_blur", True)
        root.deiconify(); root.update(); SHOWN["at"] = 0.0
        on_focus_out(); root.update(); time.sleep(0.3); root.update()
        st2 = root.state()
        ok2 = st2 == "withdrawn"; bad += 0 if ok2 else 1
        print(f"② 「눌리면 숨기기」 켬 → state={st2} "
              f"{'✅ 숨음' if ok2 else '❌ 안 숨음'}", flush=True)
        sc._set("quickbar_hide_on_blur", False)

        root.deiconify(); root.update()
        drop_files([os.path.join(d, x) for x in
                    ("발표.pptx", "보고서.pdf", "한글문서.hwp")])
        root.update()
        ok3 = len(FILES) == 3; bad += 0 if ok3 else 1
        print(f"③ pptx·pdf·hwp 끌어놓기 → 칩 {len(FILES)}개 "
              f"{'✅' if ok3 else '❌'} · {[os.path.basename(x) for x in FILES]}",
              flush=True)

        drop_file(FILES[1])
        root.update()
        ok4 = len(FILES) == 2; bad += 0 if ok4 else 1
        print(f"④ 칩 ✕ 로 하나 빼기 → {len(FILES)}개 {'✅' if ok4 else '❌'}", flush=True)

        import AppKit as _AK
        _pb = _AK.NSPasteboard.generalPasteboard()
        before = (_pb.changeCount(), list(_pb.types() or []))
        _real = sc.outbox_add
        sc.outbox_add = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("일부러 낸 오류"))
        ent.delete("1.0", "end"); del FILES[:]
        ent.insert("1.0", "못 보낸 글 시험")
        try:
            send()
            _t0 = time.time()
            while "못 보냈습니다" not in _lbl_text() and time.time() - _t0 < 2:
                root.update(); time.sleep(0.01)
        finally:
            sc.outbox_add = _real
        root.update()
        after = (_pb.changeCount(), list(_pb.types() or []))
        kept = "못 보낸 글 시험" in ent.get("1.0", "end")
        said = "못 보냈습니다" in _lbl_text()
        same = before == after
        ok5 = kept and said and same
        bad += 0 if ok5 else 1
        print(f"⑤ 보내기 실패 → 글 남음 {kept} · 안내 {said} · 클립보드 그대로 {same} "
              f"{'✅' if ok5 else '❌'}", flush=True)
        ent.delete("1.0", "end")

        _real_commit = entry_keys.commit_ime
        entry_keys.commit_ime = lambda w: (w.insert("end-1c", "값"), True)[1]
        got = {}
        _real_out = sc.outbox_add
        sc.outbox_add = lambda sid, m, **k: got.setdefault("msg", m)
        time.sleep(0.6)
        ent.delete("1.0", "end"); del FILES[:]; del SHOTS[:]
        ent.insert("1.0", "마지막 글자 시험 ")
        send()
        t0 = time.time()
        while "msg" not in got and time.time() - t0 < 2:
            root.update(); time.sleep(0.01)
        entry_keys.commit_ime = _real_commit
        sc.outbox_add = _real_out
        ok6 = got.get("msg", "").rstrip().endswith("값")
        bad += 0 if ok6 else 1
        print(f"⑥ ⌘Enter → 보낸 글 {got.get('msg','(못 보냄)')[:28]!r} "
              f"{'✅ 마지막 글자 들어감' if ok6 else '❌ 잘림'}", flush=True)
        ent.delete("1.0", "end")

        import entry_keys as _ek2
        print(f"⑦ 조합 확정 수단: unmarkText 쓸 수 있나 = {_ek2._unmark_now()} "
              f"(키 창이 없으면 False — 사장님 창에서는 True 가 됩니다)", flush=True)

        out = os.environ.get("QB_STAY_SHOT")
        if out:
            thumbs.update_idletasks(); card.update_idletasks()
            rep = None
            try:
                import AppKit as AK
                os.makedirs(os.path.dirname(out), exist_ok=True)
                wins = [w for w in AK.NSApp.windows() if w.isVisible()]
                for w in wins:
                    v = w.contentView()
                    rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    if rp.size().width > 300:
                        rep = rp
                        break
                if rep is not None:
                    rep.representationUsingType_properties_(
                        AK.NSBitmapImageFileTypePNG, None
                    ).writeToFile_atomically_(out, True)
                    print("그림:", out, flush=True)
                else:
                    print("그림 못 만듦 — 창을 못 찾음", flush=True)
            except Exception as ex:
                print("그림 못 만듦 —", ex, flush=True)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(700, _st2)

if os.environ.get("QB_PASTE_TEST"):

    def _pt():
        import AppKit as AK
        from PIL import Image as _Im
        d = os.environ["QB_PASTE_TEST"]
        os.makedirs(d, exist_ok=True)
        png = os.path.join(d, "사진.png"); _Im.new("RGB", (80, 60), (217, 119, 87)).save(png)
        heic = os.path.join(d, "사진.heic")
        subprocess.run(["/usr/bin/sips", "-s", "format", "heic", png, "--out", heic],
                       capture_output=True)
        txt = os.path.join(d, "문서.txt"); open(txt, "w").write("hi")

        TPB = AK.NSPasteboard.pasteboardWithUniqueName()
        os.environ["QB_TEST_PB"] = str(TPB.name())

        def put_files(ps):
            TPB.declareTypes_owner_(["NSFilenamesPboardType"], None)
            TPB.setPropertyList_forType_(ps, "NSFilenamesPboardType")

        def put_image(x):
            TPB.clearContents()
            TPB.writeObjects_([AK.NSImage.alloc().initWithContentsOfFile_(x)])

        bad = 0
        n0 = len(SHOTS); put_image(png); paste_image(); root.update()
        ok1 = len(SHOTS) == n0 + 1
        bad += 0 if ok1 else 1
        print(f"① 그림 데이터 ⌘V → 붙은 그림 {len(SHOTS) - n0}장 {'✅' if ok1 else '❌'}", flush=True)

        n0 = len(SHOTS); put_files([heic]); paste_image(); root.update()
        ok2 = len(SHOTS) == n0 + 1
        bad += 0 if ok2 else 1
        print(f"② 사진 파일(heic) ⌘C→⌘V → 붙은 그림 {len(SHOTS) - n0}장 "
              f"{'✅' if ok2 else '❌'}", flush=True)

        ent.delete("1.0", "end"); del FILES[:]
        put_files([txt]); paste_image(); root.update()
        import unicodedata as _u
        _n = lambda x: _u.normalize("NFC", x)
        ok3 = any(_n(Path(txt).name) == _n(Path(x).name) and Path(x).read_text() == "hi" and ATTACHMENTS.owns(x) for x in FILES)
        bad += 0 if ok3 else 1
        print(f"③ 그림 아닌 파일 → 파일 칩 {len(FILES)}개 {'✅' if ok3 else '❌'} "
              f"· 안내 「{_lbl_text()}」", flush=True)

        TPB.clearContents()
        paste_image(); root.update()
        msg = _lbl_text()
        ok4 = "못 받았습니다" in msg
        bad += 0 if ok4 else 1
        print(f"④ 빈 붙임판 → 창에 「{msg[:34]}」 {'✅' if ok4 else '❌'}", flush=True)

        n0 = len(SHOTS); ent.delete("1.0", "end"); del FILES[:]
        drop_files([png, txt]); root.update()
        ok5 = len(SHOTS) == n0 + 1 and any(_n(Path(txt).name) == _n(Path(x).name) and Path(x).read_text() == "hi" and ATTACHMENTS.owns(x) for x in FILES)
        bad += 0 if ok5 else 1
        print(f"⑤ 끌어놓기(사진+문서) → 그림 {len(SHOTS) - n0}장 · 파일 칩 "
              f"{len(FILES)}개 {'✅' if ok5 else '❌'} · 받을 준비 {DROP_OK}", flush=True)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(700, _pt)

if os.environ.get("QB_CURSOR_TEST"):

    def _ct():
        bad = 0

        root.attributes("-alpha", 0.0)
        root.geometry("720x92+300+300")
        root.deiconify(); root.update(); root.update_idletasks()
        print("자리 → 커서", flush=True)
        for z, f in _STRIPS:
            cur = str(f.cget("cursor"))
            ok = cur == _ZCUR[z]
            bad += 0 if ok else 1
            print(f"  가장자리 {z:>2} → {cur:<20}{'✅' if ok else '❌'}", flush=True)
        for w, nm in zip(_MOVERS, ("card", "topbar", "row", "thumbs", "entwrap")):
            cur = str(w.cget("cursor"))
            ok = cur == "fleur"
            bad += 0 if ok else 1
            print(f"  빈 바탕 {nm:<8} → {cur:<20}{'✅' if ok else '❌'}", flush=True)
        hands = []
        def walk(w):
            for c in w.winfo_children():
                try:
                    if str(c.cget("cursor")) == "pointinghand":
                        hands.append(c.winfo_class())
                except Exception:
                    pass
                walk(c)
        walk(root)
        print(f"  눌리는 것 손가락 커서 {len(hands)}개 "
              f"(뒤늦게 고친 것 {_HANDED}개) ✅", flush=True)

        w0, h0 = root.winfo_width(), root.winfo_height()
        px, py = root.winfo_x() + w0, root.winfo_y() + h0
        class _E:
            def __init__(self, xr, yr):
                self.x_root, self.y_root = xr, yr
        _DRAG.update(zone="se", px=px, py=py, gx=root.winfo_x(),
                     gy=root.winfo_y(), gw=w0, gh=h0)
        _MOVE_FN['se'](_E(px + 40, py + 30))
        root.update_idletasks()
        w1, h1 = root.winfo_width(), root.winfo_height()
        ok4 = (w1, h1) == (w0 + 40, h0 + 30)
        bad += 0 if ok4 else 1
        _DRAG.pop("zone", None); remember_size()
        print(f"  크기 끌기 {w0}x{h0} →(+40,+30)→ {w1}x{h1} "
              f"{'✅' if ok4 else '❌'}", flush=True)
        print(f"  기억된 크기 {sc.load_cfg().get('quickbar_size')}", flush=True)

        x0, y0 = root.winfo_x(), root.winfo_y()
        _DRAG.update(mv=True, px=x0 + 100, py=y0 + 10, gx=x0, gy=y0)
        _MOVE_FN['mv'](_E(x0 + 125, y0 + 25))
        root.update_idletasks()
        x1, y1 = root.winfo_x(), root.winfo_y()
        ok5 = (x1, y1) == (x0 + 25, y0 + 15)
        bad += 0 if ok5 else 1
        _DRAG.pop("mv", None)
        print(f"  자리 끌기 ({x0},{y0}) →(+25,+15)→ ({x1},{y1}) "
              f"{'✅' if ok5 else '❌'}", flush=True)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(600, _ct)

if os.environ.get("QB_STT_TEST"):

    def _sttt():
        bad = 0

        def fresh(pre=""):
            ent.config(autoseparators=False)
            ent.delete("1.0", "end")
            ent.insert("1.0", pre)
            ent.mark_set("insert", "end-1c")
            ent.edit_reset()
            STT.update(proc=object(), start=None, end=None, done="", raw="")
            STT.pop("t", None)
            _stt_open()

        def feed(seq):
            for txt, gap in seq:
                _stt_put(txt, gap)

        def chk(n, name, want):
            nonlocal bad
            got = ent.get("1.0", "end-1c")
            ok = got == want
            bad += 0 if ok else 1
            print(f"{n} {name}: {got!r} {'✅' if ok else '❌ 바라던 값 ' + repr(want)}", flush=True)

        fresh()
        feed([("안녕하세요", .3), ("안녕하세요 오늘", .3), ("", 2.0), ("그리고", 2.0), ("그리고 내일", .3)])
        chk("①", "침묵 뒤 다시 시작", "안녕하세요 오늘 그리고 내일")
        ent.edit_undo()
        chk("①-b", "⌘Z 한 번 = 마지막 구간만", "안녕하세요 오늘 ")
        fresh()
        feed([("오늘", .3), ("오늘은 날씨", .3), ("오늘은 날씨가 좋다", 2.0)])
        chk("②", "같은 구간 낱말 고침", "오늘은 날씨가 좋다")
        fresh("앞글 ")
        feed([("하나 둘", .3)])
        ent.insert("insert", "!")
        feed([("하나 둘 셋", .3)])
        chk("③", "손으로 친 뒤 이어 받기", "앞글 하나 둘!셋")
        fresh("앞글 ")
        feed([("하나 둘", .3)])
        ent.mark_set("insert", "1.0")
        feed([("하나 둘 셋", .3)])
        chk("③-b", "커서 옮긴 뒤 그 자리에", "셋앞글 하나 둘")
        fresh("가나다 ")
        feed([("하나", .3)])
        ent.insert("1.0", "X")
        feed([("하나 둘", .3)])
        chk("③-c", "앞쪽을 고쳐도 자리 안 밀림", "X가나다 하나 둘")
        fresh("기존 글 #주제 끝")
        ent.mark_set("insert", "1.5")
        _stt_open()
        feed([("하나", .3), ("하나 둘", .3), ("셋", 2.0), ("셋 넷", .3)])
        chk("④", "시작 전 글 보존", "기존 글 하나 둘 셋 넷#주제 끝")
        fresh()
        feed([("하나 둘", .3)])
        _stt_commit()
        feed([("하나 둘", .3), ("하나 둘 셋", .3)])
        chk("⑤", "Space 확정 뒤 다음 마디", "하나 둘 셋")
        grey = ent.tag_ranges("stt")
        ok = len(grey) == 2 and ent.get(*grey) == "셋"
        bad += 0 if ok else 1
        print(f"⑥ 회색은 지금 구간만: {[ent.get(*grey)] if len(grey) == 2 else grey} {'✅' if ok else '❌'}", flush=True)

        tg = ent.bindtags()[0]
        bad += 0 if tg.startswith("sttkeys") else 1
        print(f"⑦-0 Enter 확정 묶음이 맨 앞(창을 다 만든 뒤): {tg} {'✅' if tg.startswith('sttkeys') else '❌'}", flush=True)
        def pump(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                root.update()
                time.sleep(0.02)

        def live(seq):
            for txt, pause in seq:
                pump(pause)
                _stt_put(txt)

        def chk2(n, name, want):
            nonlocal bad
            got = ent.get("1.0", "end-1c").strip()
            ok = got == want
            bad += 0 if ok else 1
            print(f"{n} {name}: {got!r} {'✅' if ok else '❌ 바라던 값 ' + repr(want)}", flush=True)

        class _Ev:
            state = 0

        def enter():
            r = ent._stt_enter(_Ev())
            if r is None:
                ent.insert("insert", "\n")
            root.update()

        fresh()
        live([("오늘 회의는", 0)])
        enter()
        live([("오늘 회의는 세 시에", .1)])
        nl = ent.get("1.0", "end-1c").count("\n")
        chk2("⑦", f"Enter 확정 — 줄바꿈 {nl}개·겹침 없음", "오늘 회의는 세 시에")
        grey = ent.tag_ranges("stt")
        ok = len(grey) == 2 and ent.get(*grey) == "세 시에"
        bad += 0 if ok else 1
        print(f"⑦-b Enter 뒤 회색은 새 마디만: {[ent.get(*grey)] if len(grey) == 2 else grey} {'✅' if ok else '❌'}", flush=True)
        STT.update(proc=None, start=None, end=None)
        ent.tag_remove("stt", "1.0", "end")
        before = ent.get("1.0", "end-1c").count("\n")
        enter()
        after = ent.get("1.0", "end-1c").count("\n")
        ok = after == before + 1
        bad += 0 if ok else 1
        print(f"⑦-c 받아쓰기 아닐 때 Enter = 줄바꿈 {before}→{after} {'✅' if ok else '❌'}", flush=True)

        fresh()
        live([("오늘 회의는", 0), ("오늘 회의는 세 시에", .8), ("오늘 회의는 세 시에 아니", .8)])
        pump(1.0)
        red = ent.tag_ranges("stt_ani")
        print(f"⑧-a 지우기 직전 빨강 표시: {ent.get(*red[:2]) if red else '없음'!r} {'✅' if red else '❌'}", flush=True)
        bad += 0 if red else 1
        pump(0.5)
        chk2("⑧", "쉼 덩어리 「오늘 회의는」「세 시에」「아니」", "오늘 회의는")
        ent.edit_undo()
        chk2("⑧-b", "⌘Z 로 되살림", "오늘 회의는 세 시에 아니")

        fresh()
        live([("오늘 회의는", 0)]); enter()
        live([("오늘 회의는 세 시에", .1)]); enter()
        live([("오늘 회의는 세 시에 아니", .1)]); enter()
        pump(0.6)
        chk2("⑨", "Enter 로 끊은 덩어리 「오늘 회의는」「세 시에」「아니」", "오늘 회의는")

        for k, seq, want in (("⑩", [("아니야 괜찮아", 0)], "아니야 괜찮아"),
                             ("⑪", [("그거", 0), ("그거 아니?", .8)], "그거 아니?"),
                             ("⑫", [("너비아니", 0)], "너비아니"),
                             ("⑬", [("오늘", 0), ("오늘 아니고", .8)], "오늘 아니고")):
            fresh()
            live(seq)
            pump(1.6)
            chk2(k, "그대로 남아야 함", want)
        STT.update(proc=None, start=None, end=None)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(600, _sttt)

if os.environ.get("QB_FIX_TEST"):

    def _ft():
        bad = 0

        seq = [("안녕하세요", ""), ("안녕하세요 반갑습니다", "안녕하세요")]
        got = [stt_tail(f, d) for f, d in seq]
        ok1 = got == ["안녕하세요", "반갑습니다"]
        bad += 0 if ok1 else 1
        print(f"① 받아쓰기 마디: {got} → {'겹침 없음 ✅' if ok1 else '겹침 ❌'}", flush=True)

        ent.delete("1.0", "end")
        ent.insert("1.0", "안녕하세요")
        old = ent.get("1.0", "end-1c")
        ent.delete("end-2c", "end-1c")
        mid = ent.get("1.0", "end-1c")
        got2 = _restore_lost(ent, old)
        now = ent.get("1.0", "end-1c")
        ok2 = (mid == "안녕하세" and got2 == "요" and now == "안녕하세요")
        bad += 0 if ok2 else 1
        print(f"② 방향키 글자: {old!r} → 사라짐 {mid!r} → 되살림 {now!r} "
              f"{'✅' if ok2 else '❌'}", flush=True)

        SHOWN["at"] = 0.0
        root.deiconify(); root.update_idletasks()
        root.focus_displayof = lambda *_a: None
        sc._set("quickbar_hide_on_blur", True)
        root.unbind("<FocusIn>")
        root.update(); SHOWN["at"] = 0.0
        SHOWN["focused"] = False
        on_focus_out(); root.update(); time.sleep(0.3); root.update()
        st_no = root.state()
        root.deiconify(); root.update_idletasks(); SHOWN["at"] = 0.0
        SHOWN["focused"] = True
        on_focus_out(); root.update(); time.sleep(0.3); root.update()
        st_yes = root.state()
        ok3 = (st_no == "normal" and st_yes == "withdrawn")
        bad += 0 if ok3 else 1
        print(f"③ 포커스 못 받음 → state={st_no} (안 숨어야 함) · "
              f"받은 뒤 → state={st_yes} (숨어야 함) {'✅' if ok3 else '❌'}", flush=True)
        sc._set("quickbar_hide_on_blur", False)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(600, _ft)

if os.environ.get("QUICKBAR_HIDE_TEST"):

    def _cur():
        return ent.get("1.0", "end").strip()

    def _ht():
        import time as _t
        mypid = os.getpid()
        show(); root.update()
        ent.insert("1.0", "쓰다 만 글")
        ways = [("Esc", lambda: root.event_generate("<Escape>")),
                ("⌘W", lambda: root.event_generate("<Command-w>")),
                ("⌘Q", lambda: root.event_generate("<Command-q>")),
                ("빨간 ● (창 닫기)", lambda: hide()),
                ("딴 곳 누름(FocusOut)", lambda: on_focus_out())]
        for name, act in ways:
            act()
            root.update()
            _t.sleep(0.25)
            root.update()
            hidden = root.state() == "withdrawn"
            t0 = _t.time(); show(); root.update()
            ms = (_t.time() - t0) * 1000
            print(f"{name:18s} 숨음={'✅' if hidden else '❌'} "
                  f"pid={os.getpid()}({'그대로 ✅' if os.getpid()==mypid else '❌'}) "
                  f"다시 뜨기 {ms:.0f} ms  쓰던 글={_cur()!r}", flush=True)
        hide(); root.update()
        os._exit(0)
    root.after(1200, _ht)

if os.environ.get("QUICKBAR_TEST"):

    def _probe():
        import subprocess as sp
        show()
        for i in range(14):
            root.update_idletasks(); root.update()
            f = root.focus_get()
            front = sp.run(["osascript", "-e",
                            'tell application "System Events" to name of '
                            'first process whose frontmost is true'],
                           capture_output=True, text=True).stdout.strip()
            print(f"{i*0.1:.1f}초  포커스={f}  맨앞앱={front}", flush=True)
            if f is ent:
                print("→ 입력칸이 키보드를 받는다 ✅", flush=True)
                break
            time.sleep(0.1)
        else:
            print("→ 입력칸이 끝내 포커스를 못 받음 ❌", flush=True)
        hide()
        root.update()
        os._exit(0)
    root.after(300, _probe)

root.update_idletasks()
root.update()
root.withdraw()

def _tick():
    root.after(25, _tick)

_tick()

def _cpu_guard():
    pass
    import faulthandler
    pct = float(os.environ.get("QB_HOT_PCT", "50"))
    need = float(os.environ.get("QB_HOT_SECS", "300"))
    step = min(30.0, need / 3)
    logd = "/tmp/qb-test-hot" if _TESTING else "/tmp/claude-quickbar-hot"
    hot_since, last = None, (time.monotonic(), time.process_time())
    while True:
        time.sleep(step)
        now = (time.monotonic(), time.process_time())
        use = 100.0 * (now[1] - last[1]) / max(0.001, now[0] - last[0])
        last = now

        typing = time.time() - SHOWN.get("key", 0) < 600
        if use < pct or (SHOWN.get("vis") and typing):
            hot_since = None
            continue
        hot_since = hot_since or now[0] - step
        if now[0] - hot_since < need * (3 if SHOWN.get("vis") else 1):
            continue
        try:
            os.makedirs(logd, exist_ok=True)
            base = os.path.join(logd, time.strftime("%Y%m%d_%H%M%S") + f"_{os.getpid()}")
            with open(base + "_py.txt", "w") as f:
                f.write(f"CPU {use:.0f}% · {now[0] - hot_since:.0f}초째 · 스레드 {threading.active_count()}개\n")
                faulthandler.dump_traceback(f, all_threads=True)
            subprocess.run(["/usr/bin/sample", str(os.getpid()), "3", "-file", base + "_native.txt"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            _qlog(f"CPU 지킴이: {use:.0f}% {now[0] - hot_since:.0f}초 — 새로 띄움 ({base})")
        except Exception as ex:
            _qlog(f"CPU 지킴이 기록 실패: {ex}")
        if os.environ.get("QB_HOT_NOEXEC"):
            os._exit(3)
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "warm"])

root.bind_all("<KeyPress>", lambda _e: SHOWN.update(key=time.time()), add="+")
if SLOT == 1:
    threading.Thread(target=_cpu_guard, daemon=True, name="cpu-guard").start()

if os.environ.get("QB_TOAST_TEST"):

    def _tt():
        import shot
        out = os.environ["QB_TOAST_TEST"]
        show()
        root.update(); root.update_idletasks()
        for i, (txt, ok) in enumerate((
                ("✓ 비서방에 전송되었습니다 · " + time.strftime("%H:%M")
                 + "\n오늘 0173 소싱 이어서 해줘", True),
                ("⚠️ 전송 실패 — 클립보드에 담았습니다", False)), 1):
            t = toast(txt, ok=ok)
            root.update(); root.update_idletasks()
            import Quartz, subprocess as _sp
            ws = [w for w in Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly, 0)
                if w.get("kCGWindowOwnerPID") == os.getpid()]
            if ws:
                xs = [w["kCGWindowBounds"] for w in ws]
                x0 = int(min(b["X"] for b in xs)) - 10
                y0 = int(min(b["Y"] for b in xs)) - 10
                x1 = int(max(b["X"] + b["Width"] for b in xs)) + 10
                y1 = int(max(b["Y"] + b["Height"] for b in xs)) + 10
                _sp.run(["screencapture", "-x", "-o",
                         f"-R{x0},{y0},{x1 - x0},{y1 - y0}",
                         f"{out}/qb_toast_{i}.png"])
            t.destroy(); root.update()
        print("토스트 캡처 끝", flush=True)
        os._exit(0)
    root.after(1200, _tt)

if os.environ.get("QB_SHAPE_TEST"):

    def _st():
        import subprocess as _sp
        import Quartz
        out = os.environ["QB_SHAPE_TEST"]
        show(); root.update(); root.update_idletasks()

        def snap(name):
            ws = [w for w in Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly, 0)
                if w.get("kCGWindowOwnerPID") == os.getpid()]
            if not ws:
                return
            b = ws[0]["kCGWindowBounds"]
            _sp.run(["screencapture", "-x", "-o",
                     f"-R{int(b['X']) - 10},{int(b['Y']) - 10},"
                     f"{int(b['Width']) + 20},{int(b['Height']) + 20}",
                     f"{out}/{name}"])
            print(f"{name}: {int(b['Width'])}x{int(b['Height'])}", flush=True)
        snap("qb_shape_before.png")
        bx = _grip.winfo_rootx() + 4
        by = _grip.winfo_rooty() + 4
        _grip.event_generate("<Button-1>", x=4, y=4, rootx=bx, rooty=by)
        for d in (60, 120, 200):
            _grip.event_generate("<B1-Motion>", x=4, y=4,
                                 rootx=bx + d, rooty=by + d // 3)
            root.update()
        snap("qb_shape_after.png")
        print("기억된 크기:", sc.load_cfg().get("quickbar_size"), flush=True)
        os._exit(0)
    root.after(1300, _st)

if os.environ.get("QB_SENDTIME_TEST"):

    def _stt():
        import time as _t
        root.withdraw()
        ent.delete("1.0", "end")
        ent.insert("1.0", "전송 시간 시험")
        root.update()
        t0 = _t.time()
        send(None)
        root.update()
        dt = _t.time() - t0
        with open(os.environ["QB_SENDTIME_TEST"], "w", encoding="utf-8") as f:
            f.write(f"전송에 걸린 시간 {dt:.3f}초 · 표시: {_lbl_text()[:60]}\n")
        os._exit(0)
    root.after(1200, _stt)

if os.environ.get("QB_SCROLL_TEST"):

    def _sct():
        ok = []

        lines = []

        def mark(n, c, x=""):
            ok.append((n, bool(c)))
            lines.append(f"{'✅' if c else '❌'} {n} {x}")

        root.withdraw()
        root.update(); root.update_idletasks()

        def shown():
            return bool(ent_sb.winfo_manager())
        mark("짧은 글이면 스크롤바 숨김", not shown(), f"붙음={shown()}")
        ent.delete("1.0", "end")
        ent.insert("1.0", "\n".join(f"{i+1}번째 줄입니다" for i in range(40)))
        root.update(); root.update_idletasks()
        mark("긴 글이면 스크롤바 보임", shown(),
             f"붙음={shown()} · 범위 {tuple(round(v,3) for v in ent.yview())}")
        top0 = ent.yview()[0]
        ent.event_generate("<MouseWheel>", delta=-30, when="now")
        root.update(); root.update_idletasks()
        top1 = ent.yview()[0]
        mark("휠로 내려감", top1 > top0, f"{top0:.3f} → {top1:.3f}")
        ent.yview_moveto(1.0); root.update()
        top2 = ent.yview()[0]
        mark("스크롤바 끌어 맨 아래", top2 > top1, f"{top1:.3f} → {top2:.3f}")
        ent.yview_moveto(0.0); root.update()
        mark("맨 위로 복귀", ent.yview()[0] == 0.0, f"{ent.yview()[0]:.3f}")
        ent.delete("1.0", "end"); root.update(); root.update_idletasks()
        mark("글 지우면 스크롤바 다시 숨김", not shown(), f"붙음={shown()}")
        bad = [n for n, v in ok if not v]
        lines.append(f"== {len(ok)-len(bad)}/{len(ok)} 통과"
                     + (f" · 어긋남 {bad}" if bad else "") + " ==")
        with open(os.environ["QB_SCROLL_TEST"], "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os._exit(1 if bad else 0)
    root.after(1200, _sct)

if os.environ.get("QB_LAYOUT_TEST"):

    def _lt():
        import subprocess as _sp
        import Quartz
        out = os.environ["QB_LAYOUT_TEST"]
        show(); root.update(); root.update_idletasks()

        def snap(name):
            ws = [w for w in Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly, 0)
                if w.get("kCGWindowOwnerPID") == os.getpid()]
            if not ws:
                return
            b = ws[0]["kCGWindowBounds"]
            _sp.run(["screencapture", "-x", "-o",
                     f"-R{int(b['X']) - 10},{int(b['Y']) - 10},"
                     f"{int(b['Width']) + 20},{int(b['Height']) + 20}",
                     f"{out}/{name}"])
        ent.insert("1.0", "오늘 0173 소싱 이어서 해줘")
        root.update(); snap("qb_layout.png")
        for p2 in (os.environ.get("QB_TEST_IMG1"), os.environ.get("QB_TEST_IMG2")):
            if p2 and os.path.exists(p2):
                SHOTS.append(p2)
                UNDO_SHOTS.append(("붙이기", p2))
        paint_thumbs(); root.update(); root.update_idletasks()
        snap("qb_thumbs.png")
        print(f"붙은 그림 {len(SHOTS)}장", flush=True)
        drop_shot(SHOTS[0]) if SHOTS else None
        root.update()
        print(f"✕ 뒤 {len(SHOTS)}장", flush=True)
        undo_all(); root.update()
        print(f"⌘Z 뒤 {len(SHOTS)}장", flush=True)
        undo_all(); root.update()
        print(f"⌘Z 한 번 더 {len(SHOTS)}장", flush=True)
        ent.delete("1.0", "end"); del SHOTS[:]; paint_thumbs(); root.update()
        os._exit(0)
    root.after(1200, _lt)

if os.environ.get("QB_BIG_TEST"):

    def _bg():
        out = os.environ["QB_BIG_TEST"]
        os.makedirs(out, exist_ok=True)
        from PIL import Image as _I
        bad = 0
        paths = []
        for i, (c, sz) in enumerate(((("#D97757"), (900, 600)),
                                     (("#3A6EA5"), (400, 1200)))):
            fp = os.path.join(out, f"시험그림{i + 1}.png")
            _I.new("RGB", sz, c).save(fp)
            paths.append(fp)
        SHOTS.extend(paths)
        paint_thumbs()
        root.update()

        cells = thumbs.winfo_children()
        pics = [k for c in cells for k in c.winfo_children()
                if isinstance(k, tk.Label) and getattr(k, "image", None)]
        ok1 = len(pics) == 2 and all(k.cget("cursor") == "pointinghand"
                                     for k in pics)
        bad += 0 if ok1 else 1
        print(f"① 썸네일 {len(pics)}개 · 손가락 커서 "
              f"{'✅' if ok1 else '❌'}", flush=True)

        pics[0].event_generate("<Button-1>")
        root.update(); root.update_idletasks()
        w = BIG["win"]
        cap = ""
        for k in (w.winfo_children()[0].winfo_children()[0].winfo_children()
                  if w else []):
            try:
                cap = k.cget("text")
                break
            except Exception:
                pass
        ok2 = w is not None and w.winfo_exists() and cap.startswith("1/2")
        bad += 0 if ok2 else 1
        print(f"② 눌러서 열림 · 머리글 {cap!r} {'✅' if ok2 else '❌'}", flush=True)

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        iw = w.winfo_reqwidth() if w else 0
        ih = w.winfo_reqheight() if w else 0
        ok3 = 0 < iw <= sw and 0 < ih <= sh
        bad += 0 if ok3 else 1
        print(f"③ 화면 안에 들어옴 {iw}x{ih} ≤ {sw}x{sh} "
              f"{'✅' if ok3 else '❌'}", flush=True)

        binds = {k: bool(w.bind(k)) for k in
                 ("<Escape>", "<Left>", "<Right>", "<Button-1>")}
        okb = all(binds.values())
        bad += 0 if okb else 1
        print(f"④ 단축키 걸림 {binds} {'✅' if okb else '❌'}", flush=True)
        show_big(BIG["i"] + 1)
        root.update(); root.update_idletasks()
        w2 = BIG["win"]
        cap2 = ""
        for k in (w2.winfo_children()[0].winfo_children()[0].winfo_children()
                  if w2 else []):
            try:
                cap2 = k.cget("text")
                break
            except Exception:
                pass
        ok4 = cap2.startswith("2/2")
        bad += 0 if ok4 else 1
        print(f"⑤ 다음 장 {cap2!r} {'✅' if ok4 else '❌'}", flush=True)

        shot = os.path.join(out, "크게보기.png")
        try:
            import AppKit as AK
            rep = None
            want = (w2.winfo_width(), w2.winfo_height())
            for nw in AK.NSApp.windows():
                fr = nw.frame()
                if abs(fr.size.width - want[0]) > 4 or \
                        abs(fr.size.height - want[1]) > 4:
                    continue
                v = nw.contentView()
                rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                rep = rp
                break
            if rep is not None:
                rep.representationUsingType_properties_(
                    AK.NSBitmapImageFileTypePNG, None
                ).writeToFile_atomically_(shot, True)
                print("그림:", shot, flush=True)
            else:
                print("그림 못 만듦 — 창을 못 찾음", flush=True)
        except Exception as ex:
            print("그림 못 만듦 —", ex, flush=True)

        close_big()
        root.update(); root.update_idletasks()
        ok5 = BIG["win"] is None and not w2.winfo_exists()
        bad += 0 if ok5 else 1
        print(f"⑥ 닫으면 창이 사라짐 {'✅' if ok5 else '❌'}", flush=True)

        del SHOTS[:]
        paint_thumbs()
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(700, _bg)

if os.environ.get("QB_ARROW_TEST"):

    def _ar():
        import entry_keys as _ek3
        bad = 0
        real_mark, real_commit = _ek3._marked_state, _ek3.commit_ime
        cnt = {"n": 0}
        _ek3.commit_ime = lambda w: cnt.update(n=cnt["n"] + 1)
        ent.delete("1.0", "end")
        ent.insert("1.0", "안녕하세요")
        ent.mark_set("insert", "end-1c")
        root.update()

        _ek3._marked_state = lambda: (False, "시험")
        cnt["n"] = 0
        for k in ("<Left>", "<Right>", "<Up>", "<Down>", "<Home>", "<End>"):
            ent.event_generate(k)
        root.update()
        ok1 = cnt["n"] == 0 and ent.get("1.0", "end").strip() == "안녕하세요"
        bad += 0 if ok1 else 1
        print(f"① 조합 중 아님 · 방향키 6번에 끼어든 횟수 {cnt['n']} (0 이어야 함) "
              f"{'✅ 그냥 통과' if ok1 else '❌'}", flush=True)

        _ek3.commit_ime = real_commit
        _ek3._marked_state = lambda: (True, "시험")
        real_unmark = _ek3._unmark_now
        _ek3._unmark_now = lambda: (
            ent.after(0, lambda: ent.delete("end-2c", "end-1c")), True)[1]
        ent.delete("1.0", "end")
        ent.insert("1.0", "안녕하세요")
        ent.mark_set("insert", "end-1c")
        root.update()
        c0 = len(ent.get("1.0", "insert"))
        ent.event_generate("<Left>")
        root.update(); root.update_idletasks()
        c1 = len(ent.get("1.0", "insert"))
        txt = ent.get("1.0", "end").strip()
        ok2 = txt == "안녕하세요" and c0 - c1 == 1
        bad += 0 if ok2 else 1
        print(f"② 조합 중 ← · 글 {txt!r} · 커서 {c0}→{c1} "
              f"{'✅ 끝 글자 남고 한 칸 왼쪽' if ok2 else '❌'}", flush=True)

        ent.mark_set("insert", "1.0")
        root.update()
        ent.event_generate("<Right>")
        root.update(); root.update_idletasks()
        c2 = len(ent.get("1.0", "insert"))
        ok2b = c2 == 1 and ent.get("1.0", "end").strip() == "안녕하세요"
        bad += 0 if ok2b else 1
        print(f"②-2 조합 중 → · 커서 0→{c2} "
              f"{'✅ 한 칸 오른쪽' if ok2b else '❌'}", flush=True)
        _ek3._unmark_now = real_unmark
        _ek3.commit_ime = lambda w: cnt.update(n=cnt["n"] + 1)

        _ek3._marked_state, _ek3.commit_ime = real_mark, real_commit
        binds = str(root.bind_class("Text", "<Left>"))
        ok3 = "_ime_arrow" in binds and "_ime_before_move" not in binds
        bad += 0 if ok3 else 1
        print(f"③ 방향키에 걸린 것 = 조합 중 전용 _ime_arrow "
              f"{'✅' if ok3 else '❌ ' + binds[:60]} "
              f"(입력기 판정값 참고: {real_mark()})", flush=True)

        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(700, _ar)

if os.environ.get("QB_DELIVER_TEST"):

    def _dv():
        import glob as _g
        bad = 0
        reg = "/tmp/qb-test-sessions"
        os.makedirs(reg, exist_ok=True)
        for f in _g.glob(reg + "/*.json"):
            os.remove(f)
        real_reg = sc.SESSION_REG
        sc.SESSION_REG = reg
        NAME = "((시험)) 가짜 비서방"

        def put(sid, status, age):
            fp = os.path.join(reg, sid + ".json")
            with open(fp, "w", encoding="utf-8") as fh:
                json.dump({"kind": "interactive", "sessionId": sid,
                           "hostSessionId": "local_" + sid, "name": NAME,
                           "status": status, "pid": 1}, fh)
            os.utime(fp, (time.time() - age, time.time() - age))

        put("busy-new", "busy", 1)
        put("idle-old", "idle", 60)
        got = sc.qb_target_sid(NAME)
        ok1 = got == "idle-old"
        bad += 0 if ok1 else 1
        print(f"① 일하는 새 방 vs 쉬는 옛 방 → {got!r} "
              f"{'✅ 쉬는 쪽' if ok1 else '❌ 갇히는 쪽을 골랐다'}", flush=True)

        put("busy-new", "idle", 1)
        got2 = sc.qb_target_sid(NAME)
        ok2 = got2 == "busy-new"
        bad += 0 if ok2 else 1
        print(f"② 둘 다 쉬면 → {got2!r} {'✅ 최근 것' if ok2 else '❌'}", flush=True)

        put("busy-new", "busy", 1)
        STUCK.clear()
        msg1 = stuck_notice("busy-new", NAME)
        ok3 = ("못 감" in msg1 and "파일로만 저장됨" in msg1
               and "일하는 중" in msg1 and "같은 이름 방이 둘" in msg1)
        bad += 0 if ok3 else 1
        print(f"③ 갇힘 안내 {msg1!r} {'✅' if ok3 else '❌'}", flush=True)
        ok4 = STUCK.get("busy-new") is True
        before = dict(STUCK)
        stuck_notice("busy-new", NAME)
        ok4 = ok4 and STUCK == before
        bad += 0 if ok4 else 1
        print(f"④ 맥 알림은 한 번만 {'✅' if ok4 else '❌'}", flush=True)

        TARGET["now"] = {"title": NAME, "emoji": "🧪"}
        note = twin_note(NAME)
        ok6 = ("같은 이름 2개" in note) and ("쉬는 중" in note or "일하는 중" in note)
        bad += 0 if ok6 else 1
        print(f"⑥ 머리줄 표시 {note.strip()!r} {'✅' if ok6 else '❌'}", flush=True)

        sc.qb_remember_sid(NAME, "busy-new")
        got3 = sc.qb_target_sid(NAME)
        ok7 = got3 == "busy-new"
        bad += 0 if ok7 else 1
        print(f"⑦ 적어 둔 방으로 계속 → {got3!r} "
              f"{'✅ 갈라지지 않음' if ok7 else '❌'}", flush=True)
        os.remove(os.path.join(reg, "busy-new.json"))
        got4 = sc.qb_target_sid(NAME)
        ok8 = got4 == "idle-old"
        bad += 0 if ok8 else 1
        print(f"⑧ 적어 둔 방이 닫히면 → {got4!r} "
              f"{'✅ 남은 방으로' if ok8 else '❌'}", flush=True)

        sc.outbox_add("stuck-sid", "갇힘 시험 글", title=NAME)
        stuck = sc.outbox_stuck(min_age=0)
        STUCK.clear()
        last_lbl.config(text=stuck_notice("stuck-sid", NAME))
        root.update(); root.update_idletasks()
        shown = _lbl_text()
        ok9 = bool(stuck) and "비서방에 못 감" in shown and "파일로만 저장됨" in shown
        bad += 0 if ok9 else 1
        print(f"⑨ outbox_stuck {len(stuck)}건 · 머리줄 {shown[:46]!r} "
              f"{'✅ 떴다' if ok9 else '❌ 안 뜬다'}", flush=True)
        out = os.environ.get("QB_DELIVER_SHOT")
        if out:
            try:
                import AppKit as AK
                os.makedirs(os.path.dirname(out), exist_ok=True)
                root.attributes("-alpha", 0.0); root.deiconify()
                root.update(); root.update_idletasks()
                for nw in AK.NSApp.windows():
                    v = nw.contentView()
                    rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    if rp.size().width > 300:
                        rp.representationUsingType_properties_(
                            AK.NSBitmapImageFileTypePNG, None
                        ).writeToFile_atomically_(out, True)
                        print("그림:", out, flush=True)
                        break
            except Exception as ex:
                print("그림 못 만듦 —", ex, flush=True)

        sc.SESSION_REG = real_reg
        ob = os.environ.get("CLAUDE_HOOKS_OUTBOX", "")
        cfgp = os.environ.get("CLAUDE_HOOKS_CFG", "")
        ok5 = (ob.startswith("/tmp") and sc.OUTBOX == ob
               and cfgp.startswith("/tmp") and sc.CFG_PATH == cfgp)
        bad += 0 if ok5 else 1
        print(f"⑤ 시험 우편함·설정이 사본인가 {ob!r} {cfgp!r} "
              f"{'✅' if ok5 else '❌'}", flush=True)

        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    root.withdraw()
    root.after(700, _dv)

if os.environ.get("QB_MARKED_TEST"):

    def _mk():
        import entry_keys as _ek4
        bad = 0
        real = _ek4._unmark_now

        def fake_unmark():
            pass
            try:
                ent.after(0, lambda: ent.delete("end-2c", "end-1c"))
            except Exception:
                pass
            return True
        _ek4._unmark_now = fake_unmark

        def one(name, run):
            nonlocal bad
            ent.delete("1.0", "end")
            ent.insert("1.0", "안녕하세요")
            ent.mark_set("insert", "end-1c")
            root.update()
            run()
            root.update(); root.update_idletasks()
            got = ent.get("1.0", "end").strip()
            ok = got == "안녕하세요"
            bad += 0 if ok else 1
            print(f"{name} → {got!r} {'✅ 끝 글자 남음' if ok else '❌ 잘렸다'}",
                  flush=True)

        one("① 확정(commit_ime)", lambda: _ek4.commit_ime(ent))
        one("② 클릭(click_commits_ime)",
            lambda: ent.event_generate("<ButtonPress-1>", x=5, y=5))
        one("③ ⌘Enter 2단계(send 첫 단계)",
            lambda: send())

        _ek4._unmark_now = real
        txt = pathlib.Path("/opt/miniconda3/lib/tk8.6/text.tcl").read_text(
            encoding="utf-8") if pathlib.Path(
                "/opt/miniconda3/lib/tk8.6/text.tcl").exists() else ""
        ok4 = "delete IMEmarkedtext.first IMEmarkedtext.last" in txt
        bad += 0 if ok4 else 1
        print(f"④ tk 가 정말 지우나(text.tcl) {'✅ delete 로 지운다' if ok4 else '❓'}",
              flush=True)
        print(f"== 실패 {bad}건", flush=True)
        os._exit(0 if bad == 0 else 1)
    import pathlib
    root.withdraw()
    root.after(700, _mk)

if os.environ.get("QB_NEWVER_TEST"):

    def _nv():
        out = os.environ["QB_NEWVER_TEST"]
        sc.code_changed = lambda *_a, **_k: True
        _watch_code()
        root.attributes("-alpha", 0.0); root.deiconify()
        root.update(); root.update_idletasks()
        kids = topbar.winfo_children()
        texts = []
        for k in kids:
            t = ""
            try:
                t = k.cget("text")
            except Exception:
                pass
            if not t and k.winfo_class() == "Canvas":
                for it in k.find_all():
                    if k.type(it) == "text":
                        t = k.itemcget(it, "text")
                        if t:
                            break
            texts.append((t or k.winfo_class(), k.winfo_width(),
                          k.winfo_x(), bool(k.winfo_ismapped())))
        bar = topbar.winfo_width()
        print(f"창 너비 {W} · 맨 윗줄 폭 {bar}", flush=True)
        for t, w, x, mapped in texts:
            print(f"   {t!r} x={x} 폭={w} {'보임' if mapped else '안 보임'}",
                  flush=True)
        chip = [(w, x, m) for t, w, x, m in texts if "새 버전" in str(t)]
        lbl_shown = last_lbl.cget("text")
        cut = "…" in lbl_shown
        tip_txt = _LBL["full"] if cut else ""
        ok = bool(chip) and chip[0][2] and chip[0][1] + chip[0][0] <= bar
        print(f"칩 보이나 {bool(chip) and chip[0][2]} · 오른쪽 끝 "
              f"{chip[0][1] + chip[0][0] if chip else 0}/{bar} "
              f"{'✅ 들어감' if ok else '❌ 넘침'}", flush=True)
        print(f"안내 글 줄었나 {cut} · 보이는 글 {lbl_shown!r}", flush=True)
        print(f"마우스 올림 말풍선 {tip_txt!r}", flush=True)
        ok = ok and cut and tip_txt == _LBL["full"]
        try:
            import AppKit as AK
            os.makedirs(os.path.dirname(out), exist_ok=True)
            rep = None
            for w in AK.NSApp.windows():
                v = w.contentView()
                rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                if rp.size().width > 300:
                    rep = rp; break
            if rep is not None:
                rep.representationUsingType_properties_(
                    AK.NSBitmapImageFileTypePNG, None
                ).writeToFile_atomically_(out, True)
                print("그림:", out, flush=True)
            else:
                print("그림 못 만듦 — 창을 못 찾음", flush=True)
        except Exception as ex:
            print("그림 못 만듦 —", ex, flush=True)
        os._exit(0 if ok else 1)
    root.withdraw()
    root.after(700, _nv)

if os.environ.get("QB_HANGUL_PASTE_TEST"):

    def _hp():
        img = os.environ.get("QB_TEST_IMG1") or ""
        show(); root.update(); root.update_idletasks()
        n0 = len(SHOTS)

        subprocess.run(["osascript", "-e",
                        f'set the clipboard to (read (POSIX file "{img}") '
                        'as «class PNGf»)'], capture_output=True)
        ent.focus_force(); root.update()
        ent.event_generate("<Command-KeyPress>", keycode=0x09000076)
        t0 = time.time()
        while time.time() - t0 < 2.0:
            root.update()
        print(f"한글 ⌘V(키 자리) → 그림 {n0} → {len(SHOTS)}장 · "
              f"입력칸 글자 {len(ent.get('1.0', 'end').strip())}자", flush=True)
        del SHOTS[:]
        paint_thumbs(); root.update()
        os._exit(0)
    root.after(1200, _hp)

if os.environ.get("QB_TARGET_TEST"):

    def _tt():
        import time as _t
        ok = []

        def mark(n, c, x=""):
            ok.append((n, bool(c)))
            print(f"{'✅' if c else '❌'} {n} {x}", flush=True)

        def wait(sec):
            t0 = _t.time()
            while _t.time() - t0 < sec:
                root.update()

        root.withdraw()
        extra = os.environ.get("QB_TARGET_TEST_ROOM") or ""
        if extra:
            sc.set_qb_fav(extra, True, "🛜")
        favs = sc.get_qb_favs()
        mark("즐겨찾기 등록", len(favs) >= 2, f"{[f['emoji'] + f['title'][:10] for f in favs]}")
        set_target(favs[0]["title"]); wait(0.2)
        first_emo = target_btn.cget("text")
        cycle_target(1); wait(0.2)
        mark("⌥↓ 로 대상 바뀜", TARGET["now"]["title"] == favs[1]["title"],
             f"{favs[0]['title'][:12]} → {TARGET['now']['title'][:12]}")
        mark("단추 이모지도 바뀜", target_btn.cget("text") != first_emo,
             f"{first_emo} → {target_btn.cget('text')}")
        mark("머리줄에 보낼 곳 표시", "보낼 곳:" in _lbl_text(),
             _lbl_text()[-40:])
        mark("대상이 설정에 저장됨(다음에 켜도 유지)",
             sc.get_qb_target()["title"] == TARGET["now"]["title"],
             sc.load_cfg().get("quickbar_target", "")[:24])
        sid = sc.qb_target_sid(TARGET["now"]["title"])
        mark("보낼 곳이 대화록 id 로 풀림", bool(sid) and "-" in sid, sid[:20])
        cycle_target(-1); wait(0.2)
        mark("⌥↑ 로 되돌아옴", TARGET["now"]["title"] == favs[0]["title"])
        bad = [n for n, v in ok if not v]
        print(f"\n== {len(ok)-len(bad)}/{len(ok)} 통과"
              + (f" · 어긋남 {bad}" if bad else "") + " ==", flush=True)
        os._exit(1 if bad else 0)
    root.after(1200, _tt)

if os.environ.get("QB_GROW_TEST"):

    def _gt():
        import subprocess as _sp, time as _t
        import Quartz

        def wait(sec):
            t0 = _t.time()
            while _t.time() - t0 < sec:
                root.update()
        out = os.environ["QB_GROW_TEST"]
        root.attributes("-alpha", 0.0)
        show(); wait(0.5)
        res = []
        for n in (1, 5, 15, 40, 1):
            ent.delete("1.0", "end")
            ent.insert("1.0", "\n".join(f"{i + 1}줄 — 빠른 비서창 자동 높이 시험" for i in range(n)))
            ent.mark_set("insert", "end-1c")
            auto_grow(); wait(0.4)
            res.append((n, root.winfo_height(), ent.bbox("insert") is not None,
                        bool(ent_sb.winfo_manager())))
        t0 = _t.time(); auto_grow(); dt = 0
        long = "아주 긴 한 줄이 자동 줄바꿈되면 그만큼도 늘어나야 합니다 " * 6
        ent.delete("1.0", "end"); ent.insert("1.0", long); auto_grow(); wait(0.4)
        res.append(("긴 1줄(줄바꿈)", root.winfo_height(), ent.bbox("insert") is not None,
                    bool(ent_sb.winfo_manager())))
        for r in res:
            print(f"  {r[0]}줄 → 창 높이 {r[1]}px · 커서 보임 {r[2]} · 스크롤바 {r[3]}", flush=True)
        print(f"  화면 높이 {root.winfo_screenheight()} · 60% = {int(root.winfo_screenheight() * 0.6)}"
              f" · 기본 H={H}", flush=True)

        ent.delete("1.0", "end")
        ent.insert("1.0", "\n".join(f"{i + 1}줄 — 글이 늘면 창도 같이 늘어납니다" for i in range(10)))
        auto_grow(); wait(0.4)
        try:
            import test_mark
            test_mark.mark_tk(root, "빠른비서창 자동높이")
        except Exception:
            pass
        root.attributes("-alpha", 1.0); wait(0.6)
        ws = [w for w in Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly, 0) if w.get("kCGWindowOwnerPID") == os.getpid()]
        if ws:
            b = max(ws, key=lambda w: w["kCGWindowBounds"]["Height"])["kCGWindowBounds"]
            _sp.run(["screencapture", "-x", "-o", f"-R{int(b['X']) - 10},{int(b['Y']) - 10},"
                     f"{int(b['Width']) + 20},{int(b['Height']) + 20}", out])
        root.attributes("-alpha", 0.0); root.update()
        ent.delete("1.0", "end")
        os._exit(0)
    root.after(1200, _gt)

if os.environ.get("QB_MONITOR_TEST"):
    def _mon_test():
        import json as _j, time as _t
        out = os.environ["QB_MONITOR_TEST"]

        def wait(sec):
            t0 = _t.time()
            while _t.time() - t0 < sec:
                root.update()
        res = {}
        try:
            import test_mark
            test_mark.mark_tk(root, "위젯모니터 시험 중")
        except Exception:
            pass
        show(); wait(1.0)
        ms = screens.cached()
        res["monitors"] = ms
        ext = [m for m in ms if m[1] < 0 or m[0] < 0 or m[0] >= ms[0][0] + ms[0][2]]
        if not ext:
            res["err"] = "외부 모니터 없음"
        else:
            m = ext[0]
            w, h = root.winfo_width(), root.winfo_height()
            tx, ty = m[0] + (m[2] - w) // 2, m[1] + (m[3] - h) // 2
            root.geometry(f"+{tx}+{ty}"); wait(2.0)
            res["set_ext"] = [tx, ty]; res["after_2s"] = [root.winfo_x(), root.winfo_y()]
            _clamp_window(full=True); wait(0.5)
            res["after_show_clamp"] = [root.winfo_x(), root.winfo_y()]
            sx, sy = ms[0][0] + 300, ms[0][1] + 300
            root.geometry(f"+{sx}+{sy}"); wait(0.5)
            for i in range(1, 31):
                root.geometry(f"+{sx}+{sy + (ty - sy) * i // 30}"); wait(0.05)
            wait(2.0)
            res["drag_target"] = [sx, ty]; res["drag_after_2s"] = [root.winfo_x(), root.winfo_y()]
            wait(1.5)
        try:
            open(out, "w").write(_j.dumps(res, ensure_ascii=False))
        except Exception:
            pass
        os._exit(0)
    root.after(800, _mon_test)

if os.environ.get("QB_TABCYCLE_TEST"):
    def _tc_mark():
        try:
            import test_mark
            test_mark.mark_tk(root, f"⌥Tab 시험 {SLOT}번")
        except Exception:
            pass
        ent.insert("end", f"{SLOT}번 창 (시험)")
    root.after(400, _tc_mark)

if os.environ.get("QB_MULTI_TEST") and SLOT > 1:

    def _mt_child():
        try:
            import test_mark
            test_mark.mark_tk(root, f"빠른비서창 여러창 {SLOT}번")
        except Exception:
            pass
        ent.insert("end", f"{SLOT}번 창에 쓰는 글")
        _ek.save_draft(DRAFT_KEY, ent.get("1.0", "end-1c"))
        try:
            open(os.path.join(os.environ.get("CLAUDE_DRAFT_DIR", "/tmp"), f"slot{SLOT}.txt"), "w").write(
                f"{root.title()}|{slot_lbl.cget('text')}|{bool(slot_lbl.winfo_manager())}")
        except Exception:
            pass
    root.after(500, _mt_child)

if os.environ.get("QB_MULTI_TEST") and SLOT == 1:

    def _mt():
        import subprocess as _sp, time as _t, json as _j
        import Quartz
        out = os.environ["QB_MULTI_TEST"]

        def wait(sec):
            t0 = _t.time()
            while _t.time() - t0 < sec:
                root.update()

        def kids():
            r = _sp.run(["ps", "-Axo", "pid=,args="], capture_output=True, text=True).stdout
            return sorted(int(l.split()[0]) for l in r.splitlines() if "quickbar.py --slot" in l)

        def bounds(pid):
            for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0):
                if w.get("kCGWindowOwnerPID") == pid and w["kCGWindowBounds"]["Height"] > 60:
                    b = w["kCGWindowBounds"]
                    return int(b["X"]), int(b["Y"]), int(b["Width"]), int(b["Height"])
            return None
        res = []
        try:
            import test_mark
            test_mark.mark_tk(root, "빠른비서창 여러창 1번")
        except Exception:
            pass
        show(); wait(0.6)
        ent.insert("end", "1번 창에 쓰는 글"); _ek.save_draft(DRAFT_KEY, ent.get("1.0", "end-1c"))
        sc._set("quickbar_multi", False)
        t0 = _t.time(); os.kill(os.getpid(), signal.SIGUSR1); wait(1.5)
        res.append(("끔: 단축키 → 새 창 수", len(kids()), 0))
        sc._set("quickbar_multi", True)
        t0 = _t.time(); os.kill(os.getpid(), signal.SIGUSR1)
        k2 = []
        while _t.time() - t0 < 6 and not (k2 and bounds(k2[0])):
            wait(0.05); k2 = kids()
        ms = int((_t.time() - t0) * 1000)
        res.append((f"켬: 단축키 → 새 창 수 (뜨기까지 {ms}ms)", len(k2), 1))
        wait(1.0)
        b1, b2 = bounds(os.getpid()), bounds(k2[0]) if k2 else None
        res.append(("2번 창 비킴 (dx,dy)", (b2[0] - b1[0], b2[1] - b1[1]) if b1 and b2 else None, (24, 24)))
        res.append(("2번 표식 파일", os.path.exists(slot_pidfile(2)), True))

        if b1 and b2:
            from PIL import Image

            def wid(pid):
                for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0):
                    if w.get("kCGWindowOwnerPID") == pid and w["kCGWindowBounds"]["Height"] > 60:
                        return w["kCGWindowNumber"]
            ims = []
            for pid, b in ((os.getpid(), b1), (k2[0], b2)):
                f = out + f".{pid}.png"
                _sp.run(["screencapture", "-x", "-o", f"-l{wid(pid)}", f])
                ims.append((Image.open(f).convert("RGBA"), b, f))
            k = ims[0][0].width / ims[0][1][2]
            x0, y0 = min(b1[0], b2[0]), min(b1[1], b2[1])
            W2 = int((max(b1[0] + b1[2], b2[0] + b2[2]) - x0 + 40) * k)
            H2 = int((max(b1[1] + b1[3], b2[1] + b2[3]) - y0 + 40) * k)
            can = Image.new("RGBA", (W2, H2), (236, 236, 236, 255))
            for im, b, f in ims:
                can.alpha_composite(im, (int((b[0] - x0 + 20) * k), int((b[1] - y0 + 20) * k)))
                os.remove(f)
            can.convert("RGB").save(out)

        sc._set("quickbar_multi", False)
        os.kill(os.getpid(), signal.SIGUSR1); wait(1.5)
        res.append(("끔으로 바꾼 뒤 남은 창(2번 유지)", len(kids()), 1))
        sc._set("quickbar_multi", True)
        root.deiconify(); wait(0.2)
        os.kill(os.getpid(), signal.SIGUSR1); wait(2.5)
        k3 = kids()
        b3 = bounds(k3[-1]) if len(k3) > 1 else None
        res.append(("다시 켬: 3번 창, 1번에서 비킴", (b3[0] - b1[0], b3[1] - b1[1]) if b1 and b3 else None, (48, 48)))
        dd = os.environ.get("CLAUDE_DRAFT_DIR", "")
        dr = {}
        for k in ("quickbar-main", "quickbar-2", "quickbar-3"):
            try:
                dr[k] = _j.load(open(os.path.join(dd, k + ".json")))["text"]
            except Exception:
                dr[k] = None
        res.append(("초안 키 따로", dr, None))
        res.append(("창 제목·번호표", [open(os.path.join(dd, f"slot{n}.txt")).read() if os.path.exists(os.path.join(dd, f"slot{n}.txt")) else None for n in (2, 3)]
                    + [f"{root.title()}|{slot_lbl.cget('text')}|{bool(slot_lbl.winfo_manager())}"], None))
        for k in kids():
            try:
                os.kill(k, signal.SIGTERM)
            except OSError:
                pass
        for name, got, want in res:
            mark = "" if want is None else ("✅" if got == want else "❌")
            print(f"  {mark} {name}: {got}", flush=True)
        os._exit(0)
    root.after(1200, _mt)

if os.environ.get("QB_SHOT"):

    def _qs():
        import shot, time as _t

        def wait(sec):
            t0 = _t.time()
            while _t.time() - t0 < sec:
                root.update()
        out = os.environ["QB_SHOT"]
        os.makedirs(out, exist_ok=True)
        root.deiconify(); root.lift(); wait(0.8)
        favs = sc.get_qb_favs()
        set_target(favs[0]["title"]); wait(0.4)
        print("1:", shot.shot(f"{out}/qb_1_대상A.png", "비서방 빠른 입력"), flush=True)
        if len(favs) > 1:
            cycle_target(1); wait(0.5)
            print("2:", shot.shot(f"{out}/qb_2_대상B.png", "비서방 빠른 입력"), flush=True)
        import qb_targets
        w = qb_targets.pick(root, P, on_pick=set_target, on_manage=lambda: None)
        wait(0.8)
        print("3:", shot.shot(f"{out}/qb_3_스크롤박스.png", "보낼 세션 고르기"),
              flush=True)
        w.destroy(); wait(0.3)
        m = qb_targets.manage(root, P)
        wait(1.2)
        print("4:", shot.shot(f"{out}/qb_4_추가삭제.png", "세션 대상 추가/삭제"),
              flush=True)
        m.destroy()
        os._exit(0)
    root.after(1200, _qs)

if os.environ.get("QB_DIAG_TEST"):

    def _diag():
        import resource
        out = os.environ["QB_DIAG_TEST"]
        root.title("🔴 시험 " + root.title())
        root.attributes("-alpha", 0.0)
        n = int(os.environ.get("QB_DIAG_CYCLES", "0"))
        st = {"i": 0, "t0": time.time(), "c0": resource.getrusage(resource.RUSAGE_SELF).ru_utime}

        def snap(tag):
            ru = resource.getrusage(resource.RUSAGE_SELF)
            try:
                import AppKit
                nsw = len(AppKit.NSApp.windows())
            except Exception:
                nsw = -1
            row = {"tag": tag, "t": round(time.time() - st["t0"], 1),
                   "cpu": round(ru.ru_utime + ru.ru_stime, 2),
                   "after": len(root.tk.splitlist(root.tk.call("after", "info"))),
                   "threads": threading.active_count(), "nswin": nsw,
                   "tkwin": len(root.winfo_children())}
            with open(out, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

        def cyc():
            if st["i"] < n:
                st["i"] += 1
                show(); root.attributes("-alpha", 0.0); hide()
                if st["i"] % 50 == 0:
                    snap(f"cycle{st['i']}")
                root.after(20, cyc)
        snap("start")
        cyc()

        def tick():
            snap("idle")
            root.after(10000, tick)
        root.after(10000, tick)
    root.after(1500, _diag)

if sc.load_cfg().get("quickbar_mini"):
    try:
        MINI.update(on=True, back=[W, H])
        W, H = _mini_size()
        _mini_paint()
    except Exception as _ex:
        MINI["on"] = False
        _qlog(f"미니 모드 되살리기 실패 — {_ex}")

if os.environ.get("QB_REFLOW_TEST"):

    def _lay():
        import AppKit as AK
        d = os.environ["QB_REFLOW_TEST"]; os.makedirs(d, exist_ok=True)
        tag = os.environ.get("QB_REFLOW_TAG", "후")
        phase = os.environ.get("QB_REFLOW_PHASE", "shots")
        G = globals()
        R = {}
        root.title("🔴 [일꾼] 빠른비서 시험 중")
        root.attributes("-alpha", 0.0)
        if "_AMAX" in G:
            _AMAX["v"] = 0.0
        if TOPICS:
            TOPICS.alpha_max = 0.0

        def quiet():
            for w in AK.NSApp.windows():
                w.setIgnoresMouseEvents_(True)

        def pump(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                root.update(); time.sleep(0.02)

        def png(tkw, name):
            root.update()
            for w in AK.NSApp.windows():
                fr = w.frame()
                if w.isVisible() and abs(fr.size.width - tkw.winfo_width()) < 3 and abs(fr.origin.x - tkw.winfo_rootx()) < 3 and abs(fr.size.height - tkw.winfo_height()) < 40:
                    v = w.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    p = os.path.join(d, f"{tag}_{name}.png")
                    rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(p, True)
                    return p
            print("그림 못 찾음", name, (tkw.winfo_rootx(), tkw.winfo_width(), tkw.winfo_height()), [(w.frame().origin.x, w.frame().size.width, w.frame().size.height, w.isVisible()) for w in AK.NSApp.windows()], flush=True)
            return None

        def inside(w):
            return bool(w.winfo_ismapped() and w.winfo_width() >= w.winfo_reqwidth() - 2
                        and w.winfo_rootx() >= root.winfo_rootx() and w.winfo_rootx() + w.winfo_width() <= root.winfo_rootx() + root.winfo_width())

        def fill(text):
            ent.config(state="normal"); ent.delete("1.0", "end"); ent.insert("1.0", text); ent.mark_set("insert", "1.3")

        def geo(g):
            G["W"], G["H"] = (int(v) for v in g.split("+")[0].split("x"))
            root.geometry(g); root.deiconify(); SHOWN["vis"] = True; quiet(); pump(0.5)

        tnames = [n for n in qb_topics.names()][:3]
        if phase == "save":
            geo("768x300+200+200"); fill("되살리기 시험 글 가나다\n둘째 줄")
            ent.mark_set("insert", "2.2")
            from PIL import Image as _Im
            sp = os.path.join(d, "첨부.png"); _Im.new("RGB", (120, 80), (217, 119, 87)).save(sp)
            SHOTS.append(ATTACHMENTS.keep(sp)); paint_thumbs()
            TOPICS.set(tnames[:2]); pump(0.3)
            _save_now()
            print(json.dumps({"저장": True, "글": ent.get("1.0", "end-1c"), "주제": TOPICS.sel, "그림": len(SHOTS)}, ensure_ascii=False), flush=True)
            os._exit(0)
        if phase == "check":
            pump(1.0)
            ok = ent.get("1.0", "end-1c") == "되살리기 시험 글 가나다\n둘째 줄" and ent.index("insert") == "2.2" and len(SHOTS) == 1 and TOPICS.sel == tnames[:2]
            geo("768x300+200+200")
            print(json.dumps({"되살림": ok, "글": ent.get("1.0", "end-1c"), "커서": ent.index("insert"), "주제": TOPICS.sel, "그림": len(SHOTS), "그림파일": png(root, "7_되살림")}, ensure_ascii=False), flush=True)
            ent.delete("1.0", "end"); del SHOTS[:]; paint_thumbs(); TOPICS.set([]); _save_now()
            os._exit(0 if ok else 1)

        sc._set("quickbar_fold_on_blur", False)
        TOPICS.set([], save=False)
        fill("빠른비서창 배치 시험 글입니다.\n둘째 줄 — 보통 크기")
        geo("768x300+200+200")
        R["1_보통"] = {"그림": png(root, "1_보통"), "전송 보임": inside(EDIT_SEND_BUTTON), "첨부 보임": inside(attach_btn)}
        geo("362x300+200+200")
        R["2_가로좁힘"] = {"그림": png(root, "2_가로좁힘"), "창 너비": root.winfo_width(), "전송 보임": inside(EDIT_SEND_BUTTON), "첨부 보임": inside(attach_btn),
                        "전송 x": (EDIT_SEND_BUTTON.winfo_rootx() - root.winfo_rootx(), EDIT_SEND_BUTTON.winfo_width())}
        geo("768x300+200+200")
        TOPICS.set(tnames, save=False); pump(0.3)
        cols = []
        for b in TOPICS.chips.winfo_children():
            try:
                kids = b.winfo_children()
                if kids:
                    cols.append((kids[0].cget("text"), b.cget("bg"), kids[0].cget("font")))
            except Exception:
                pass
        R["3_태그고름"] = {"그림": png(root, "3_태그고름"), "배지": cols, "배지 줄 y": TOPICS.bar.winfo_rooty() - root.winfo_rooty(), "입력칸 y": ent.winfo_rooty() - root.winfo_rooty(),
                        "노란 이모지 있음": any(str(c.cget("text")) == "🏷️" for c in TOPICS.chips.winfo_children() if c.winfo_class() == "Label")}
        if "mini_toggle" in G:
            import tkinter.font as _tf
            mini_toggle(); pump(0.6)
            ls = _tf.Font(font=ent.cget("font")).metrics("linespace")
            kids = [c for c in topbar.winfo_children() if c.winfo_manager()]
            R["4_미니"] = {"그림": png(root, "4_미니"), "창": root.geometry(), "입력칸 줄 수": round((ent.winfo_height() - 2 * int(ent.cget("pady"))) / ls, 1),
                         "제목줄 단추 전부 보임": all(inside(c) for c in kids if c is not last_lbl), "안 보이는 것": [(str(c), c.winfo_width(), c.winfo_reqwidth()) for c in kids if c is not last_lbl and not inside(c)], "제목줄 단추 수": len(kids), "…메뉴 숨김": not G["more_btn"].winfo_manager()}
            mini_toggle(); pump(0.6)
            R["4_미니"]["되돌린 창"] = root.geometry()

            SHOTS_before = list(SHOTS)
            fill("접어도 남아야 하는 글\n둘째 줄"); ent.mark_set("insert", "2.1"); g0 = root.geometry()
            fold(); pump(0.7)
            t = FOLD["tab"]
            R["5_접힌탭"] = {"그림": png(t, "5_접힌탭"), "창 상태": root.state(), "탭": t.geometry(), "탭 보임": bool(t.winfo_viewable()),
                          "탭이 화면 오른쪽 끝": t.winfo_rootx() + t.winfo_width() >= screens.area(root, (t.winfo_rootx(), t.winfo_rooty()))[0] + screens.area(root, (t.winfo_rootx(), t.winfo_rooty()))[2] - 2,
                          "다른 탭과 겹침": any(a < t.winfo_rooty() + t.winfo_height() and b > t.winfo_rooty() for a, b in _tab_busy()), "다른 탭 범위": _tab_busy()}
            unfold(); quiet(); pump(0.7)
            R["5_접힌탭"].update({"펼친 뒤 자리 같음": root.geometry() == g0, "글 그대로": ent.get("1.0", "end-1c") == "접어도 남아야 하는 글\n둘째 줄",
                               "커서": ent.index("insert"), "글": ent.get("1.0", "end-1c"), "자리": (g0, root.geometry()), "주제 그대로": TOPICS.sel == tnames, "탭 사라짐": not t.winfo_viewable(), "펼친 그림": png(root, "5b_펼친뒤")})

            SHOWN["focused"] = True; SHOWN["at"] = 0.0
            sc._set("quickbar_hide_on_blur", False); sc._set("quickbar_fold_on_blur", True)
            on_focus_out(); pump(0.9)
            R["6_다른창눌러접힘"] = {"접힘": FOLD["on"] and root.state() == "withdrawn", "탭 그림": png(FOLD["tab"], "6_다른창눌러_접힌탭"), "글 보존": ent.get("1.0", "end-1c").startswith("접어도")}
            unfold(); quiet(); pump(0.6)
            R["6_다른창눌러접힘"]["펼친 그림"] = png(root, "6b_탭눌러_되살아남")
            res = {}
            SHOWN["focused"] = True; SHOWN["at"] = 0.0
            sc._set("quickbar_fold_on_blur", False); on_focus_out(); pump(0.5); res["설정 끔 → 안 접힘"] = not FOLD["on"]
            sc._set("quickbar_fold_on_blur", True)
            STT["proc"] = object(); on_focus_out(); pump(0.5); res["받아쓰기 중 → 안 접힘"] = not FOLD["on"]; STT["proc"] = None
            FILE_PICKER["open"] = True; on_focus_out(); pump(0.5); res["파일 고르기 중 → 안 접힘"] = not FOLD["on"]; FILE_PICKER["open"] = False
            _DND["over"] = True; on_focus_out(); pump(0.5); res["끌어 놓기 중 → 안 접힘"] = not FOLD["on"]; _DND["over"] = False
            _DRAG["mv"] = True; on_focus_out(); pump(0.5); res["창 끄는 중 → 안 접힘"] = not FOLD["on"]; _DRAG.pop("mv", None)
            R["6_다른창눌러접힘"].update(res)

            ys = [_tab_y(n) for n in (1, 2, 3, 4)]
            R["탭 쌓임"] = {"1~4번 y": ys, "서로 안 겹침": all(ys[i + 1] - ys[i] >= TAB_H for i in range(3))}
            R["단축키·묶음"] = {"⌘Enter 전송": bool(ent.bind("<Command-KeyRelease-Return>")), "전송 단추": bool(EDIT_SEND_BUTTON.bind("<Button-1>")), "첨부 단추": bool(attach_btn.bind("<Button-1>")),
                           "끌어놓기 준비": DROP_OK, "⌘키 처리기": bool(root.bind("<Command-KeyPress>")), "Esc": bool(root.bind("<Escape>")), "받아쓰기 단추": bool(mic_btn.bind("<Button-1>")),
                           "붙여넣기 묶음": bool(ent.bind("<<Paste>>")), "수신확인 글 없음": "수신 확인" not in _accepted_status({"state": "received", "received": 0, "at": time.time(), "composition": {"files": [], "shots": [], "provider": "claude"}})}

            os.makedirs(BOX, exist_ok=True)
            for k, body in enumerate(("가장 옛 글", "가운데 글\n둘째 줄", "가장 최근 글")):
                open(os.path.join(BOX, f"2026121{k}_100000_사장님_빠른입력.md"), "w", encoding="utf-8").write(f"# 사장님 빠른 입력 (시험)\n\n{body}\n")
            TOPICS.set(tnames[:1], save=False); fill("쓰던 글 — 사라지면 안 됨"); ent.mark_set("insert", "1.2"); pump(0.2)
            its = _hist_items(); texts = [c["text"] for _t, c, *_k in its]
            h = {"기록 수": len(its), "최근 순": texts[:3] == ["가장 최근 글", "가운데 글\n둘째 줄", "가장 옛 글"] or texts[:3]}
            _restore_draft(); pump(0.2); h["1번 누름"] = ent.get("1.0", "end-1c"); h["단추 글"] = _chip_text(undo_btn)
            _restore_draft(); pump(0.2); h["2번 누름"] = ent.get("1.0", "end-1c"); h["불러온 글의 주제(글만 있는 기록)"] = list(TOPICS.sel)
            R["8_지난글"] = {"그림1": png(root, "8_지난글_2번째")}
            ent.insert("end", " +고침"); pump(0.1)
            for _ in range(len(its) + 2):
                _restore_draft()
            pump(0.2); h["끝까지"] = (HIST["i"], len(its), ent.get("1.0", "end-1c") == texts[-1], _hist_tip(True))
            while HIST["i"] > 2:
                _newer_draft()
            pump(0.2); h["2번 칸으로 돌아오니 고친 글 그대로"] = ent.get("1.0", "end-1c") == "가운데 글\n둘째 줄 +고침"
            _newer_draft(); _newer_draft(); pump(0.3)
            h["맨 앞 = 쓰던 글·커서·주제 그대로"] = (ent.get("1.0", "end-1c") == "쓰던 글 — 사라지면 안 됨", ent.index("insert"), TOPICS.sel == tnames[:1])
            _newer_draft(); pump(0.1); h["더 앞선 글 없음(그대로)"] = ent.get("1.0", "end-1c") == "쓰던 글 — 사라지면 안 됨" and HIST["i"] == 0
            R["8_지난글"]["그림2"] = png(root, "8_지난글_쓰던글로_돌아옴")
            _restore_draft(); pump(0.1); _hist_sent(); pump(0.2); h["불러온 글 보낸 뒤 쓰던 글 되살림"] = ent.get("1.0", "end-1c") == "쓰던 글 — 사라지면 안 됨"
            h["⌘⇧Z 묶음"] = bool(root.bind("<Command-Shift-z>"))
            R["8_지난글"].update(h)
        print(json.dumps(R, ensure_ascii=False, indent=1, default=str), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(900, _lay)

if os.environ.get("QB_JUMP_TEST"):

    def _jt():
        import AppKit as AK
        d = os.environ["QB_JUMP_TEST"]; os.makedirs(d, exist_ok=True)
        stay = float(os.environ.get("QB_JUMP_STAY", "0"))
        log_f = os.path.join(d, "생존기록.jsonl")
        R = {}
        root.title("🔴 비서방 시험 중")
        root.attributes("-alpha", 0.0)
        _AMAX["v"] = 0.0
        if TOPICS:
            TOPICS.alpha_max = 0.0
        AK.NSApplication.sharedApplication().setActivationPolicy_(2)
        root.configure(highlightthickness=5, highlightbackground="#D7263D")

        def quiet():
            for w in AK.NSApp.windows():
                w.setIgnoresMouseEvents_(True)

        def pump(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                root.update(); time.sleep(0.02)

        def png(tkw, name):
            root.update()
            for w in AK.NSApp.windows():
                fr = w.frame()
                if abs(fr.size.width - tkw.winfo_width()) < 3 and abs(fr.size.height - tkw.winfo_height()) < 40 and (w.isVisible() or tkw is not root):
                    v = w.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    pth = os.path.join(d, name + ".png")
                    rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(pth, True)
                    return pth
            return None

        root.geometry("760x300+200+200"); root.deiconify(); SHOWN["vis"] = True; quiet(); pump(0.6)
        lines = "\n".join(f"{i:02d}번째 줄 — 길게 쓴 글이 칸을 넘는지 보는 시험 글입니다" for i in range(1, 41))
        ent.delete("1.0", "end"); ent.insert("1.0", lines); ent.mark_set("insert", "end-1c"); ent.see("end"); pump(0.6)
        st = lambda: {"↑위로": _JUMP["top"]["on"], "↓아래로": _JUMP["end"]["on"], "보기": [round(x, 3) for x in ent.yview()], "커서": ent.index("insert")}
        R["1_맨아래"] = dict(st(), 그림=png(root, "1_맨아래_위로만"))
        ent.yview_moveto(0.4); pump(0.4)
        R["2_중간"] = dict(st(), 그림=png(root, "2_중간_둘다"))
        import tkinter.font as _tkf
        _lh = _tkf.Font(font=(F, 12, "bold")).metrics("linespace")
        _ms = {}
        for _k in ("top", "end"):
            _w = _JUMP[_k]["w"]; _w.update_idletasks()
            _ms[_k] = {"칩높이": _w.winfo_height(), "글자높이": _lh, "여유px(칩-글자)": _w.winfo_height() - _lh,
                       "창위끝": _w.winfo_rooty() - root.winfo_rooty(), "창아래끝여백": root.winfo_rooty() + root.winfo_height() - (_w.winfo_rooty() + _w.winfo_height()),
                       "입력칸과 겹침px": (max(0, _w.winfo_rooty() + _w.winfo_height() - entwrap.winfo_rooty()) if _k == "top" else max(0, entwrap.winfo_rooty() + entwrap.winfo_height() - _w.winfo_rooty()))}
        R["2b_잘림측정"] = _ms
        pump(0.8); R["2d_중간_재촬영"] = png(root, "2d_중간_재촬영")
        for _sz in (700, 480):
            root.geometry(f"{_sz}x300+200+200"); pump(0.4)
            R[f"2c_창폭{_sz}"] = {kk: (_JUMP[kk]["w"].winfo_height(), root.winfo_rooty() + root.winfo_height() - (_JUMP[kk]["w"].winfo_rooty() + _JUMP[kk]["w"].winfo_height())) for kk in ("top", "end")}
        root.geometry("760x300+200+200"); pump(0.4)
        ent.yview_moveto(0.0); pump(0.4)
        R["3_맨위"] = dict(st(), 그림=png(root, "3_맨위_아래로만"))
        _JUMP["end"]["w"].event_generate("<Button-1>"); pump(0.5)
        R["4_↓단추누름"] = dict(st(), 맨끝=ent.compare("insert", "==", "end-1c"))
        ent.mark_set("insert", "20.5"); ent.yview_moveto(0.4); pump(0.3)
        _JUMP["top"]["w"].event_generate("<Button-1>"); pump(0.5)
        R["4b_↑단추누름(중간에서)"] = dict(st(), 맨위=ent.index("insert") == "1.0")
        R["5_⌘↑⌘↓ 묶음"] = {"⌘↑": ent.bind("<Command-Up>") != "", "⌘↓": ent.bind("<Command-Down>") != "", "키 이름": [b for b in ent.bind() if "Up" in b or "Down" in b]}
        ent.mark_set("insert", "20.5"); ent.yview_moveto(0.4); pump(0.3); _jump_go("top"); pump(0.5)
        R["5_⌘↑ 처리기(중간에서)"] = dict(st(), 맨위=ent.index("insert") == "1.0")
        ent.mark_set("insert", "20.5"); ent.yview_moveto(0.4); pump(0.3); _jump_go("end"); pump(0.5)
        R["6_⌘↓ 처리기(중간에서)"] = dict(st(), 맨끝=ent.compare("insert", "==", "end-1c"))
        ent.delete("1.0", "end"); ent.insert("1.0", "짧은 글"); pump(0.5)
        R["7_짧은글"] = dict(st(), 그림=png(root, "7_짧은글_단추없음"))

        sc._set("quickbar_hide_on_blur", False); sc._set("quickbar_fold_on_blur", True)
        ent.delete("1.0", "end"); ent.insert("1.0", "접어도 글이 남는지"); pump(0.2)
        R["8_접기전"] = {"그림": png(root, "8_접기전")}
        SHOWN["focused"] = True; SHOWN["at"] = 0.0
        t0 = time.time(); on_focus_out(); pump(0.12 + 0.05)
        while not FOLD["on"] and time.time() - t0 < 6:
            pump(0.02)
        R["8_다른창눌러접힘"] = {"접힘": FOLD["on"], "걸린 초": round(time.time() - t0, 2), "창 숨김": root.state() == "withdrawn",
                              "탭 그림": png(FOLD["tab"], "8b_접힌탭"), "글 그대로": ent.get("1.0", "end-1c") == "접어도 글이 남는지"}
        unfold(); quiet(); pump(0.6)
        R["8_탭눌러펼침"] = {"펼침": not FOLD["on"] and root.state() == "normal", "그림": png(root, "8c_펼친뒤")}

        SHOWN["focused"] = True; SHOWN["at"] = 0.0
        fold(); pump(0.08); show(); quiet(); pump(0.8)
        R["9_접는중다시띄움"] = {"떠 있음": root.state() == "normal" and not FOLD["on"] and not FOLD["busy"],
                              "탭 숨음": FOLD["tab"] is None or not FOLD["tab"].winfo_viewable(), "투명도 되돌림": float(root.attributes("-alpha")) == _AMAX["v"]}

        import importlib.util, scroll_topics as _st
        import importlib.machinery
        _op = os.path.expanduser("~/Documents/클로드_작업보관.nosync/백업_기록/scroll_topics.py_20261211_1150")
        sp = importlib.util.spec_from_loader("st_old", importlib.machinery.SourceFileLoader("st_old", _op))
        old = importlib.util.module_from_spec(sp); sp.loader.exec_module(old)
        new_names = _st.names
        for tag, fn in (("전", old.names), ("후", new_names)):
            _st.names = fn
            root.geometry("760x520+200+200"); pump(0.3)
            ent.delete("1.0", "end"); ent.insert("1.0", "주제 고르기 #"); ent.mark_set("insert", "end-1c"); pump(0.2)
            TOPICS.refresh(); pump(0.4)
            lst = list(TOPICS.lst.get(0, "end"))
            R[f"10_주제목록_{tag}"] = {"개수": len(qb_topics.names()), "목록 앞 12": lst[:12], "그림": png(TOPICS.pop, f"10_주제목록_{tag}")}
            TOPICS.close(); pump(0.3)
        _st.names = new_names
        print(json.dumps(R, ensure_ascii=False, indent=1, default=str), flush=True)

        t0, n = time.time(), 0
        ent.delete("1.0", "end"); ent.insert("1.0", lines)
        while time.time() - t0 < stay:
            n += 1
            try:
                ent.event_generate("<Button-1>", x=40, y=20); ent.event_generate("<ButtonRelease-1>", x=40, y=20)
                ent.insert("insert", "가"); ent.event_generate("<KeyRelease>", keysym="a")
                ent.event_generate("<Command-Up>" if n % 2 else "<Command-Down>")
                for k in ("top", "end"):
                    if _JUMP[k]["on"]:
                        _JUMP[k]["w"].event_generate("<Button-1>")
                ent.yview_moveto((n % 5) / 5)
                if n % 10 == 0:
                    SHOWN["focused"] = True; SHOWN["at"] = 0.0; on_focus_out(); pump(0.5); unfold(); quiet()
                err = None
            except Exception as ex:
                err = repr(ex)
            pump(0.5)
            if n % 20 == 0 or err:
                with open(log_f, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"초": round(time.time() - t0), "회": n, "오류": err, "떠있음": root.state()}, ensure_ascii=False) + "\n")
        with open(log_f, "a", encoding="utf-8") as f:
            f.write(json.dumps({"끝": True, "초": round(time.time() - t0), "회": n}, ensure_ascii=False) + "\n")
        os._exit(0)
    root.withdraw()
    root.after(900, _jt)

if os.environ.get("QB_DIVIDER_TEST"):

    def _dv():
        import AppKit as AK
        from PIL import Image
        d = os.environ["QB_DIVIDER_TEST"]; os.makedirs(d, exist_ok=True)
        root.title("🔴 구분선 시험 중"); root.attributes("-alpha", 0.0); _AMAX["v"] = 0.0
        if TOPICS:
            TOPICS.alpha_max = 0.0
        AK.NSApplication.sharedApplication().setActivationPolicy_(2)
        root.configure(highlightthickness=5, highlightbackground="#D7263D")
        def pump(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                root.update(); time.sleep(0.02)
        def png(name):
            root.update()
            for w in AK.NSApp.windows():
                fr = w.frame()
                if abs(fr.size.width - root.winfo_width()) < 3 and abs(fr.size.height - root.winfo_height()) < 40:
                    v = w.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
                    v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    pth = os.path.join(d, name + ".png")
                    rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(pth, True)
                    return pth
        def meas():
            cw = card.winfo_width(); x0 = _div_line.winfo_rootx() - root.winfo_rootx()
            return {"창폭": root.winfo_width(), "카드폭": cw, "보임": bool(divider.winfo_ismapped()),
                    "선 x시작": x0, "선 x끝": x0 + _div_line.winfo_width(), "시작%": round(100 * x0 / root.winfo_width(), 1),
                    "끝%": round(100 * (x0 + _div_line.winfo_width()) / root.winfo_width(), 1), "선높이": _div_line.winfo_height()}
        R = {}
        root.geometry("760x300+200+200"); root.deiconify(); SHOWN["vis"] = True; pump(0.6)
        ent.delete("1.0", "end"); ent.insert("1.0", "\n".join(f"{i}번째 줄 시험 글" for i in range(1, 30))); ent.mark_set("insert", "end-1c"); ent.see("end"); pump(0.4)
        R["그림없음"] = meas(); R["그림없음_그림"] = png("0_그림없음")
        im = os.path.join(d, "_t.png"); Image.new("RGB", (300, 160), "#cfe3ff").save(im)
        SHOTS.append(im); paint_thumbs(); pump(0.8)
        R["그림있음"] = meas(); R["그림있음_그림"] = png("1_그림있음_760")
        for w in (520, 1000):
            root.geometry(f"{w}x340+200+200"); pump(0.6)
            R[f"폭{w}"] = meas()
        png("2_그림있음_1000")
        del SHOTS[:]; paint_thumbs(); pump(0.5)
        R["그림빼고"] = meas()
        print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
        os._exit(0)
    root.withdraw()
    root.after(900, _dv)

if os.environ.get("QB_TOPICMENU_TEST"):

    def _tm():
        import AppKit as AK, threading, http.server, shutil, scroll_topics as STP
        d = os.environ["QB_TOPICMENU_TEST"]; os.makedirs(d, exist_ok=True)
        stay = float(os.environ.get("QB_TOPICMENU_STAY", "0"))
        AK.NSApplication.sharedApplication().setActivationPolicy_(2)
        root.title("🔴 비서방 시험 중"); root.attributes("-alpha", 0.0); _AMAX["v"] = 0.0; TOPICS.alpha_max = 0.0
        root.configure(highlightthickness=5, highlightbackground="#D7263D")
        mk = "/tmp/qb-tm-marks.json"; shutil.copyfile(os.path.expanduser("~/.claude/bookmark_marks.json"), mk)

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                b = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                m = json.load(open(mk, encoding="utf-8")); cur = m.setdefault(b["id"], {})
                for k, v in (b.get("patch") or {}).items():
                    if v is None:
                        cur.pop(k, None)
                    else:
                        cur[k] = v
                json.dump(m, open(mk, "w", encoding="utf-8"), ensure_ascii=False)
                self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        STP.MARKS, STP.API = mk, f"http://127.0.0.1:{srv.server_port}"; STP._C["mt"] = None
        M = TOPICS.menu; M.no_widget = True; M.ask = lambda title, prompt, init="": {"주제 이름 바꾸기": "시험바꾼이름", "새 주제 만들기": "시험새주제"}.get(title, "")
        R = {}

        class E:
            def __init__(self, keysym="", vk=0, y=5, state=0):
                self.keysym, self.keycode, self.y, self.x, self.state, self.x_root, self.y_root = keysym, vk << 24, y, 10, state, 300, 300

        def pump(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                root.update(); time.sleep(0.02)

        def png(w, name):
            root.update()
            for nw in AK.NSApp.windows():
                fr = nw.frame()
                if abs(fr.size.width - w.winfo_width()) < 3 and abs(fr.size.height - w.winfo_height()) < 3 and nw.isVisible():
                    v = nw.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds()); v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    pth = os.path.join(d, name + ".png"); rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(pth, True); return pth
            return None
        S = lambda: STP.fresh()
        root.geometry("760x520+200+200"); root.deiconify(); SHOWN["vis"] = True
        for w in AK.NSApp.windows():
            w.setIgnoresMouseEvents_(True)
        pump(0.5)

        def openlist(q=""):
            ent.delete("1.0", "end"); ent.insert("1.0", "주제 #" + q); ent.mark_set("insert", "end-1c"); TOPICS.refresh(); pump(0.3)

        def rmenu(name):
            openlist()
            i = next(k for k, (_, n) in enumerate(TOPICS.items) if n == name)
            bb = TOPICS.lst.bbox(i) or (0, 0, 0, 18)
            TOPICS._rclick(E(y=bb[1] + 2)); pump(0.3)
            return i
        t0name = TOPICS.items[0][1] if (openlist() or TOPICS.items) else None
        tgt = "마이너"
        rmenu(tgt)
        R["1_메뉴열림"] = {"열림": M.is_open(), "목록 그대로 열림": TOPICS.is_open(), "줄": [r["text"] + " [" + r["key"] + "]" for r in M.rows], "그림": png(M.w, "1_오른쪽마우스_메뉴")}
        M.key(E("Down")); M.key(E("Down")); R["2_↓↓"] = M.rows[M.cur]["text"]
        before = ent.get("1.0", "end-1c"); TOPICS.menu.key(E("ㅂ", 11)); pump(0.1)
        R["3_한글키(ㅂ=B 맨아래로)"] = {"입력칸 그대로": ent.get("1.0", "end-1c") == before, "맨 끝으로": STP.names()[-1] == tgt}
        rmenu(tgt); M.key(E("c")); pump(0.2); R["4_색메뉴"] = {"그림": png(M.w, "4_색_바꾸기")}
        M.key(E("3")); pump(0.3); R["4_색"] = (S().get("topicColors") or {}).get(tgt)
        rmenu(tgt); M.key(E("e")); pump(0.2); png(M.w, "5_이모지_바꾸기"); M.key(E("2")); pump(0.3)
        tgt = "💼마이너"; R["5_이모지"] = {"새 이름 목록에": tgt in STP.names(), "옛 이름 rename": (S().get("topicRename") or {}).get("마이너"), "색 따라감": (S().get("topicColors") or {}).get(tgt)}
        rmenu(tgt); M.key(E("u")); pump(0.3); ns = STP.names(); R["6_위로"] = ns.index(tgt) == len(ns) - 2
        rmenu(tgt); M.key(E("t")); pump(0.3); R["6_맨앞으로(폴더 밖 첫 자리)"] = STP.names().index(tgt)
        rmenu(tgt); M.key(E("h")); pump(0.3); R["7_숨김"] = {"chipHide": tgt in (S().get("chipHide") or []), "# 목록에서 빠짐": tgt not in qb_topics.names(), "토스트 그림": png(root, "7_숨김_토스트")}
        rmenu("급함"); M.key(E("v")); pump(0.2); png(M.w, "7b_숨긴주제_보이기"); M.key(E("1")); pump(0.3); R["7_다시보임"] = tgt in qb_topics.names()
        rmenu(tgt); M.key(E("p")); pump(0.3); R["8_복제"] = tgt + " 사본" in STP.names()
        rmenu(tgt); M.key(E("n")); pump(0.3); R["9_새주제"] = "시험새주제" in STP.names()
        rmenu(tgt); M.key(E("r")); pump(0.3); R["10_이름바꾸기"] = "시험바꾼이름" in STP.names() and tgt not in STP.names()
        tgt = "시험바꾼이름"
        rmenu("시험새주제"); M.key(E("BackSpace", 51)); pump(0.3)
        R["11_지우기"] = {"휴지통": "시험새주제" in (S().get("topicTrash") or []), "목록에서 빠짐": "시험새주제" not in STP.names()}
        u = [w for w in M.toast_w.winfo_children() if "되돌리기" in str(w.cget("text"))]
        R["11_되돌리기 단추"] = u[0].cget("text") if u else None
        png(root, "11_지우기_되돌리기토스트")
        u[0].event_generate("<Button-1>"); pump(0.4); R["11_되돌림"] = "시험새주제" in STP.names()
        rmenu(tgt); M.key(E("s")); pump(0.3); R["12_두루마리에서보기"] = {"filt": S().get("filt"), "filtSet": S().get("filtSet")}
        rmenu(tgt); M.key(E("Escape")); pump(0.2); R["13_Esc"] = {"메뉴 닫힘": not M.is_open(), "목록은 그대로": TOPICS.is_open()}
        rmenu(tgt); M.key(E("Return")); pump(0.3); R["14_Enter=넣기"] = tgt in TOPICS.sel
        TOPICS.set([], save=False); openlist(); i = 1; TOPICS._click(E(y=(TOPICS.lst.bbox(1) or (0, 20))[1] + 2)); pump(0.3)
        R["15_왼쪽클릭 그대로"] = len(TOPICS.sel) == 1
        openlist(); R["16_목록 그림"] = png(TOPICS.pop, "16_목록_후")
        print(json.dumps(R, ensure_ascii=False, indent=1, default=str), flush=True)
        lf = os.path.join(d, "생존기록_메뉴.jsonl"); t0, n = time.time(), 0
        while time.time() - t0 < stay:
            n += 1; err = None
            try:
                openlist(); TOPICS._rclick(E(y=5)); M.key(E("Down")); M.key(E("Up")); M.key(E("c")); M.key(E("Escape")); M.key(E("Escape"))
                ent.event_generate("<Button-1>", x=40, y=20); TOPICS.close(); ent.insert("insert", "가")
                if n % 15 == 0:
                    rmenu(tgt); M.key(E("d"))
            except Exception as ex:
                err = repr(ex)
            pump(0.5)
            if n % 20 == 0 or err:
                with open(lf, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"초": round(time.time() - t0), "회": n, "오류": err}, ensure_ascii=False) + "\n")
        with open(lf, "a", encoding="utf-8") as f:
            f.write(json.dumps({"끝": True, "초": round(time.time() - t0), "회": n}, ensure_ascii=False) + "\n")
        os._exit(0)
    root.withdraw()
    root.after(900, _tm)

if os.environ.get("QB_ROLL_TEST"):

    def _rt():
        import AppKit as AK
        d = os.environ["QB_ROLL_TEST"]; os.makedirs(d, exist_ok=True)
        stay = float(os.environ.get("QB_ROLL_STAY", "0"))
        AK.NSApplication.sharedApplication().setActivationPolicy_(2)
        root.title("🔴 비서방 시험 중"); root.attributes("-alpha", 0.0); _AMAX["v"] = 0.0
        if TOPICS:
            TOPICS.alpha_max = 0.0
        R = {}

        def pump(sec):
            t0 = time.time()
            while time.time() - t0 < sec:
                root.update(); time.sleep(0.01)

        def grab(w, name):
            for nw in AK.NSApp.windows():
                fr = nw.frame()
                if nw.isVisible() and abs(fr.size.width - w.winfo_width()) < 2 and abs(fr.size.height - w.winfo_height()) < 2 and abs(fr.origin.x - w.winfo_rootx()) < 2:
                    v = nw.contentView(); rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds()); v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
                    p = os.path.join(d, name + ".png"); rp.representationUsingType_properties_(AK.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(p, True); return p
            return None
        shots, sizes = {}, []

        def cb(tag):
            def f(i, ov):
                ov.update_idletasks(); sizes.append((tag, i, ov.winfo_width(), ov.winfo_height(), ov.winfo_rootx(), ov.winfo_rooty()))
                if i in (0, 6, 11, 16, 22):
                    shots[f"{tag}_{i:02d}"] = grab(ov, f"{tag}_{i:02d}프레임")
            return f
        root.geometry("760x300+200+200"); root.deiconify(); SHOWN["vis"] = True
        for w in AK.NSApp.windows():
            w.setIgnoresMouseEvents_(True)
        pump(0.5)
        ent.delete("1.0", "end"); ent.insert("1.0", "도르르 시험 글 — 접히면 책갈피, 누르면 다시 펼쳐짐"); pump(0.3)
        R["0_접기전"] = grab(root, "0_접기전")
        ROLL["frame_cb"] = cb("접기"); t0 = time.time(); fold()
        while not FOLD["on"] and time.time() - t0 < 6:
            pump(0.01)
        R["1_접기"] = {"걸린 초": round(time.time() - t0, 2), "접힘": FOLD["on"], "창 숨김": root.state() == "withdrawn"}
        pump(0.4); R["1_접기"]["그림창 치움"] = not ROLL["ov"].winfo_viewable(); R["1_접기"]["책갈피 그림"] = grab(FOLD["tab"], "1_책갈피")
        ROLL["frame_cb"] = cb("펼치기"); t0 = time.time(); unfold()
        while FOLD.get("unrolling") and time.time() - t0 < 6:
            pump(0.01)
        pump(0.2)
        R["2_펼치기"] = {"걸린 초": round(time.time() - t0, 2), "떠 있음": root.state() == "normal", "투명도 되돌림": float(root.attributes("-alpha")) == _AMAX["v"],
                       "그림창 치움": not ROLL["ov"].winfo_viewable(), "자리 그대로": root.winfo_rootx() == 200 and root.winfo_width() == 760, "글 그대로": ent.get("1.0", "end-1c").startswith("도르르")}
        R["프레임 그림"] = shots
        R["프레임 크기(접기 처음·중간·끝)"] = [x for x in sizes if x[1] in (0, 11, 22)]
        ROLL["frame_cb"] = None

        SHOWN["focused"] = True
        fold(); pump(0.12); show(); pump(0.7)
        R["3_접는중_다시띄움"] = {"떠 있음": root.state() == "normal" and not FOLD["on"], "그림창 치움": not ROLL["ov"].winfo_viewable(), "투명도": float(root.attributes("-alpha")) == _AMAX["v"]}
        fold(); pump(0.7); unfold(); pump(0.12); hide(); pump(0.7)
        R["4_펴는중_닫기"] = {"숨음": root.state() == "withdrawn", "그림창 치움": not ROLL["ov"].winfo_viewable(), "책갈피 없음": not FOLD["tab"].winfo_viewable()}
        show(); pump(0.7); fold(); pump(0.7); unfold(); pump(0.12); SHOWN["at"] = 0; fold(); pump(0.8)
        R["5_펴는중_다시접기"] = {"접힘": FOLD["on"], "그림창 치움": not ROLL["ov"].winfo_viewable(), "창 숨김": root.state() == "withdrawn"}
        pump(0.5); R["5_펴는중_다시접기"]["1.3초 뒤 그림창 치움"] = not ROLL["ov"].winfo_viewable()
        unfold(); pump(0.7)
        tm = []
        for _k in range(3):
            t0 = time.time(); fold()
            while not FOLD["on"] and time.time() - t0 < 3:
                pump(0.005)
            tf = time.time() - t0; pump(0.3); t0 = time.time(); unfold()
            while FOLD.get("unrolling") and time.time() - t0 < 3:
                pump(0.005)
            tm.append((round(tf, 2), round(time.time() - t0, 2))); pump(0.3)
        R["6_실제 시간(접기, 펴기) 초"] = tm
        print(json.dumps(R, ensure_ascii=False, indent=1, default=str), flush=True)
        lf = os.path.join(d, "생존기록_도르르.jsonl"); t0, n = time.time(), 0
        import random
        while time.time() - t0 < stay:
            n += 1; err = None
            try:
                fold(); pump(random.choice((0.05, 0.2, 0.5)))
                (unfold if random.random() < .7 else show)(); pump(random.choice((0.05, 0.2, 0.5)))
                if n % 7 == 0:
                    hide(); pump(0.2); show(); pump(0.3)
                ent.insert("insert", "가")
            except Exception as ex:
                err = repr(ex)
            if n % 20 == 0 or err:
                with open(lf, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"초": round(time.time() - t0), "회": n, "오류": err, "상태": root.state(), "접힘": FOLD["on"]}, ensure_ascii=False) + "\n")
        pump(1.0)
        with open(lf, "a", encoding="utf-8") as f:
            f.write(json.dumps({"끝": True, "초": round(time.time() - t0), "회": n, "마지막 그림창 치움": not ROLL["ov"].winfo_viewable()}, ensure_ascii=False) + "\n")
        os._exit(0)
    root.withdraw()
    root.after(900, _rt)

if os.environ.get("QB_HIST_TEST"):

    def _ht():
        out = os.environ["QB_HIST_TEST"]
        root.title("🔴 [일꾼] 빠른비서 지난글 시험 중")
        root.attributes("-alpha", 0.0)
        root.withdraw()

        def log(**kw):
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps(kw, ensure_ascii=False) + "\n")
        os.makedirs(BOX, exist_ok=True)
        for hm, body in (("100000", "가장 옛 글"), ("100500", "가운데 글\n둘째 줄"), ("101000", "가장 최근 글")):
            open(os.path.join(BOX, f"20261211_{hm}_사장님_빠른입력.md"), "w", encoding="utf-8").write(f"# 사장님 빠른 입력 (시험)\n\n{body}\n")
        hd = os.path.join(os.environ["CLAUDE_DRAFT_DIR"], "history")
        os.makedirs(hd, exist_ok=True)
        base = time.mktime(time.strptime("20261211_090000", "%Y%m%d_%H%M%S"))
        fake = [(0, "사라진"), (1, "사라진 초안 하"), (2, "사라진 초안 하나"),
                (4205, "가장 최"), (4206, "가장 최근"),
                (7200, "지"), (7201, "지금"), (7202, "지금 치"), (7203, "지금 치는 글"), (7204, "지금 치는 글 앙")]
        for dt, txt in fake:
            fn = time.strftime("%Y%m%d_%H%M%S", time.localtime(base + dt))
            with open(os.path.join(hd, f"{DRAFT_KEY}__{fn}.json"), "w", encoding="utf-8") as f:
                json.dump({"t": base + dt, "text": txt}, f, ensure_ascii=False)
        cur = "지금 치는 글 아직 쓰는 중"
        ent.delete("1.0", "end"); ent.insert("1.0", cur); root.update()
        items = _hist_items(cur=cur)
        got = []
        for _ in range(4):
            _restore_draft(); root.update()
            got.append([ent.get("1.0", "end-1c"), str(last_lbl.cget("text"))])
        while HIST["i"] > 0:
            _newer_draft()
        root.update()
        log(tag="순서", 목록=[[k, c.get("text")] for _t, c, k in items], 누른결과=got,
            보낸글3개순서맞음=[g[0] for g in got[:3]] == ["가장 최근 글", "가운데 글\n둘째 줄", "가장 옛 글"],
            넷째는사라진초안=got[3][0] == "사라진 초안 하나" and "사라진 초안" in got[3][1],
            쓰던글되돌아옴=ent.get("1.0", "end-1c") == cur, pid=os.getpid())
        t0, stay = time.time(), float(os.environ.get("QB_HIST_STAY", "180"))

        def beat():
            try:
                _restore_draft(); _newer_draft(); root.update()
                log(tag="살아있음", 초=round(time.time() - t0), 글그대로=ent.get("1.0", "end-1c") == cur)
            except Exception as ex:
                log(tag="오류", 내용=repr(ex))
            if time.time() - t0 >= stay:
                log(tag="끝", 초=round(time.time() - t0))
                os._exit(0)
            root.after(10000, beat)
        root.after(10000, beat)
    root.withdraw()
    root.after(900, _ht)

if "warm" in sys.argv[1:]:
    root.withdraw()
elif not any(os.environ.get(k) for k in
             ("QUICKBAR_IMG_TEST", "QUICKBAR_HIDE_TEST", "QB_SHOT",
              "QB_TARGET_TEST", "QB_SCROLL_TEST", "QB_SENDTIME_TEST",
              "QB_FIX_TEST", "QB_CURSOR_TEST", "QB_PASTE_TEST",
              "QB_STAY_TEST", "QB_STT_TEST", "QB_REFLOW_TEST", "QB_HIST_TEST", "QB_JUMP_TEST", "QB_TOPICMENU_TEST", "QB_ROLL_TEST")):
    root.after(60, show)

try:
    try:
        import widget_btn_custom; widget_btn_custom.install(root, "quickbar")
    except Exception as _bc_ex:
        print("[widget_btn_custom] 못 붙임:", repr(_bc_ex), file=sys.stderr, flush=True)
    root.mainloop()
finally:
    try:
        if _TESTING:
            raise OSError("시험판")
        with open(PIDFILE) as _f:
            _mine = _f.read().strip() == str(os.getpid())
        if _mine:
            os.remove(PIDFILE)
    except OSError:
        pass
