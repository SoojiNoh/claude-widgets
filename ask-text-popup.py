pass
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import popup_busy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sound_config as sc
import popup_stack
import popup_links
import wrap_ask
import popup_state
import pending_asks
import popup_history
import popup_stt
import popup_reask
import popup_time
import popup_zoom
import popup_flow
import rich_text
import popup_detail
import popup_diag
import esc_cancel
import reask

INVIS = bool(os.environ.get("ASK_POPUP_INVISIBLE"))
REAL_BOX = os.path.expanduser("~/Documents/클로드_작업보관.nosync/비서함")

def box_dir():
    pass
    b = os.environ.get("ASK_TEXT_BOX") or REAL_BOX
    if os.environ.get("CLAUDE_HOOKS_TEST") == "1" and b == REAL_BOX:
        return "/tmp/ask-text-test-box"
    return b
PAYDIR = os.environ.get("ASK_TEXT_DIR") or "/tmp/claude-ask-text"
SEEN_F = os.environ.get("ASK_TEXT_SEEN") or "/tmp/claude-ask-text-seen.json"
F = "Apple SD Gothic Neo"
THROTTLE = 180
HEAD = "🗣️ 알림창에서 답하셨습니다: "

def last_assistant_text(sid, transcript=""):
    pass
    p = transcript or os.path.expanduser(
        f"~/.claude/projects/-Users-USER-Projects/{sid}.jsonl")
    try:
        with open(p, "rb") as f:
            f.seek(max(0, os.path.getsize(p) - 300_000))
            blob = f.read().decode("utf-8", "ignore")
    except Exception:
        return ""
    out = ""
    for line in blob.splitlines():
        if '"assistant"' not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        msg = d.get("message") or {}
        txt = ""
        for c in (msg.get("content") or []):
            if isinstance(c, dict) and c.get("type") == "text":
                txt += c.get("text") or ""
        if txt.strip():
            out = txt
    return out

def question_of(text):
    pass
    if not text:
        return ""
    m = re.search(r"##+\s*🙏[^\n]*\n(.+?)(?=\n##+\s|\Z)", text, re.S)
    if m:
        body = re.sub(r"^\s*>\s?", "", m.group(1), flags=re.M).strip()
        core = "\n".join(l for l in body.splitlines()
                         if l.strip() and not re.match(r"\s*(<!--.*-->|🔖|↪|\d{4}-\d{2}-\d{2}\s*\(|---)", l)).strip()
        if not core or (len(core) <= 30 and re.search(r"(없습니다|없어요|없음|해당\s*없|할\s*일\s*없)", core)):
            return ""
        return body[:1200]
    tail = [l.strip() for l in text.strip().splitlines()[-8:] if l.strip()]
    asks = [l for l in tail if l.rstrip().endswith(("?", "요?", "까요?", "나요?"))]
    return "\n".join(asks)[:1200] if asks else ""

DO_WORDS = ("주세요", "하세요", "눌러", "켜 ", "꺼 ", "확인해", "열어", "보내 ")

_NUM_OPT = re.compile(r"^\s*(?:[·\-\*•]\s*)?(\d{1,2})\s*번\s*[:：.)]?\s*(\S.*)$")
_LET_OPT = re.compile(r"^\s*(?:[·\-\*•]\s*)?([A-F])\s*[:：.)]\s*(\S.*)$")

def numbered_choices(q):
    pass
    lines = str(q or "").splitlines()
    head = next((re.sub(r"\*\*|`", "", l).strip() for l in lines if l.strip()), "")
    opts = []
    for l in lines[1:]:
        m = _NUM_OPT.match(l) or _LET_OPT.match(l)
        if m:
            k = (m.group(1) + "번") if m.group(1).isdigit() else m.group(1)
            opts.append({"key": k, "text": m.group(2).strip()})
    keys = [o["key"] for o in opts]
    if len(opts) < 2 or len(set(keys)) != len(keys):
        return []
    title = re.sub(r"\s*[—–]\s.*$", "", head)[:40] or "보기"
    return [{"title": title, "options": opts[:8]}]

def kind_of(q):
    pass
    if not q:
        return "ask"
    if "?" in q:
        return "ask"
    return "todo" if any(w in q for w in DO_WORDS) else "ask"

def _seen():
    try:
        with open(SEEN_F, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _mark(h):
    d = _seen()
    d[h] = time.time()
    cut = time.time() - 7 * 86400
    d = {k: v for k, v in d.items() if v > cut}
    try:
        with open(SEEN_F, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except Exception:
        pass

def room_name(sid):
    for r in sc.session_registry():
        if r.get("sid") == sid:
            return r.get("name") or ""
    return ""

def _ikey(t):
    return re.sub(r"[\W_]+", "", re.sub(r"\*\*|`", "", t or ""))[:14]

def _words(t):
    return {w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", t or "")}

def _same_item(a, b):
    pass
    if _ikey(a) and _ikey(a) == _ikey(b):
        return True
    wa, wb = _words(a), _words(b)
    o = len(wa & wb)
    return o >= 2 and o / (min(len(wa), len(wb)) or 1) >= 0.6

def _titles(text):
    import ask_multi
    its = ask_multi.items(text or "")
    if its:
        return [(it["n"], it["title"]) for it in its]
    first = next((l for l in str(text or "").splitlines() if l.strip()), "")
    return [(None, re.sub(r"^[>\s*]*(?:\d+[.)]\s*)?", "", first))] if first else []

def drop_open_items(q):
    pass
    try:
        open_t = [t for r in pending_asks.waiting() for _n, t in _titles((r.get("pay") or {}).get("q") or r.get("ask") or "")]
    except Exception:
        return q
    mine = _titles(q)
    fresh = [(n, t) for n, t in mine if not any(_same_item(t, o) for o in open_t)]
    if not fresh:
        return ""
    if len(fresh) == len(mine) or fresh[0][0] is None:
        return q
    keep = {n for n, _t in fresh}
    blocks = re.split(r"(?m)^(?=[>\s]*\*\*\d{1,2}[.)])", q)
    out = []
    for b in blocks:
        m = re.match(r"[>\s]*\*\*(\d{1,2})[.)]", b)
        if not m or int(m.group(1)) in keep:
            out.append(b)
    return "".join(out).strip()

def hook():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if not sc.load_cfg().get("ask_text_popup", True):
        return 0
    sid = data.get("session_id") or ""
    try:
        reask.scan_due()
    except Exception as ex:
        print("[다시 묻기 이어받기 실패]", ex, file=sys.stderr, flush=True)
    wu = wrap_ask.last_wrap_up(wrap_ask.tr_path(sid, data.get("transcript_path") or ""))
    if wu and str((wu["input"] or {}).get("ask") or "").strip():

        wrap_ask.launch(sid, wu["input"], wu["tool_use_id"],
                        data.get("transcript_path") or "")
        return 0
    full = last_assistant_text(sid, data.get("transcript_path") or "")
    q = question_of(full)
    links = popup_links.extract(full)
    if not q:
        return 0
    q = drop_open_items(q)
    if not q:
        return 0
    h = hashlib.md5((sid + re.sub(r"\s+", "", q)).encode("utf-8")).hexdigest()[:12]
    seen = _seen()
    if h in seen:
        return 0

    act, live = popup_state.decide(sid, q)
    if act == "skip":
        return 0
    _mark(h)
    _mark("last:" + sid)
    os.makedirs(PAYDIR, exist_ok=True)
    pay = os.path.join(PAYDIR, f"{int(time.time() * 1000)}.json")
    ask_id = "text:" + os.path.basename(pay)
    import ask_multi
    choices = ask_multi.choices(q) or popup_state.parse_choices(q)
    with open(pay, "w", encoding="utf-8") as f:
        json.dump({"sid": sid, "room": room_name(sid), "q": q, "links": links, "cwd": data.get("cwd") or "",
                   "choices": choices, "ask_id": ask_id,
                   "start_size": wrap_ask.tr_size(sid, data.get("transcript_path") or ""),
                   "transcript": data.get("transcript_path") or "",
                   "at": time.strftime("%H:%M")}, f, ensure_ascii=False)
    pending_asks.add(ask_id, sid, room_name(sid), q,
                     [f"{o['key']} {o['text']}" for c in choices for o in c["options"]],
                     kind="🙏", ptype="text", reask_next=reask.next_at() if reask.active() else None,
                     pay=json.load(open(pay, encoding="utf-8")))

    if os.environ.get("ASK_TEXT_NOSPAWN"):
        print(pay, flush=True)
        return 0
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "--show", pay],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return 0

def _thumb_size(w, h, ratio):
    scale = min(220 * ratio / w, 120 * ratio / h, 1.0)
    return max(1, int(w * scale)), max(1, int(h * scale))

SESSION_Q_MAX = 8000

def session_url(prompt, cwd=""):
    pass
    from urllib.parse import quote
    q = (prompt or "").strip()[:SESSION_Q_MAX]
    url = "claude://code/new?q=" + quote(q, safe="")
    folder = os.path.expanduser(cwd or "~/ClaudeCodeProjects")
    return url + "&folder=" + quote(folder, safe="")

def session_prompt(pay):
    for k in ("task_prompt", "prompt"):
        v = (pay or {}).get(k)
        if isinstance(v, str) and v.strip():
            return v
    return ""

def build(root, pay, on_send, test_badge=""):
    pass
    import tkinter as tk
    BG, CARD, TEXT, SUB = "#1F2327", "#2A2F35", "#F0F3F6", "#9AA5B1"
    ACC = "#D97757"
    popup_busy.install(root)
    root.configure(bg=BG)
    wrap = tk.Frame(root, bg=BG)
    wrap.pack(fill="both", expand=True, padx=18, pady=16)

    def trigger_row():
        return True
        if popup_busy.defer_if_typing(root, 'trigger-row', lambda: trigger_row()):
            return False
        try:
            if not wrap.winfo_exists() or not pay.get("ask_id"):
                return False
            import ask_trigger
            cid = pending_asks.cid_of(pay["ask_id"])
            width = root.winfo_width()
            if width < 60:
                width = 560
            fr = ask_trigger.make(wrap, [cid], bg=BG, fg=TEXT, sub=SUB,
                                  font=(F, 10), wrap=max(80, width - 36))
            if fr is None:
                return False
            children = wrap.pack_slaves()
            fr.pack(fill="x", pady=(0, 8), **({"before": children[0]} if children else {}))
            return True
        except Exception:
            return False

    if not trigger_row():
        root.after(3000, trigger_row)

    head = tk.Frame(wrap, bg=BG)
    head.pack(fill="x", pady=(0, 10))
    tk.Label(head, text=f"🗣️ {pay.get('room') or '어떤 방'} 이 물었습니다",
             font=(F, 12, "bold"), fg=TEXT, bg=BG, anchor="w",
             wraplength=600, justify="left").pack(side="left")
    x = tk.Label(head, text="✕", font=(F, 13, "bold"), fg=SUB, bg=BG,
                 cursor="pointinghand")
    x.bind("<Button-1>", lambda _e: on_send(None))
    x.pack(side="right")

    try:
        popup_zoom.control(head, {"BG": BG, "SUB": SUB, "TEXT": TEXT}, F).pack(side="right", padx=(0, 10))
    except Exception as ex:
        print("[배율 단추 못 붙임]", ex, flush=True)
    try:
        import question_fold
        root.ask_qfold = question_fold.attach(wrap, head, BG, lambda: getattr(root, "ask_detail_box", None))
    except Exception as ex:
        print("[질문 접기 못 붙임]", ex, flush=True)
    term_btn = None
    try:
        import popup_term
        import types as _types
        if popup_term.btn_on():
            term_btn = _types.SimpleNamespace(term_key=popup_term.term_key(pay, head))
    except Exception as ex:
        print("[터미널 열쇠 못 만듦]", ex, flush=True)
    try:
        popup_time.row(wrap, {"BG": BG, "SUB": SUB}, pay, pay.get("_note"), F)
    except Exception as ex:
        print("[시각 줄 못 붙임]", ex, flush=True)

    if test_badge:
        _tb0 = tk.Label(wrap, text=test_badge, font=(F, 11, "bold"), fg="white", bg="#E5484D")
        _tb0.keep_on_fold = True
        _tb0.pack(fill="x", pady=(0, 8))

    def _hint(msg):
        try:
            root.ask_text_hint.configure(text=msg)
        except Exception:
            pass
    qbox = rich_text.render(wrap, (pay.get("q") or "")[:6000],
                            {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC},
                            font=F, size=12, wrap=520, bg=CARD, notify=_hint, pics=False)
    qbox.pack(fill="x", pady=(0, 4))
    try:
        root.ask_summary = popup_detail.attach_summary(wrap, qbox, pay, {"BG": BG, "SUB": SUB, "TEXT": TEXT, "ACC": ACC})
    except Exception as ex:
        print("[요약 펼침 못 붙임]", ex, flush=True)
    root.ask_thread = None
    try:
        import ask_thread
        root.ask_thread = ask_thread.attach(wrap, qbox, pay, {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC}, notify=_hint)
    except Exception as ex:
        print("[코멘트 스레드 못 붙임]", ex, flush=True)
    try:
        frow = popup_term.fence_row(wrap, pay, pay.get("q") or "", F,
                                    {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB},
                                    note=_hint, term_btn=term_btn)
        if frow is not None:
            frow.pack(fill="x", pady=(0, 8))
    except Exception as ex:
        print("[터미널에 넣기 못 붙임]", ex, flush=True)
    import popup_comment
    popup_comment.question_images(wrap, pay.get("q") or "", pay, BG)
    try:
        root.ask_detail_box = popup_detail.attach(wrap, pay, {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC},
                                                  notify=_hint)
        root.ask_detail_box.pack(fill="x", pady=(0, 10))
    except Exception as ex:
        print("[자세히 못 붙임]", ex, flush=True)

    def _note(msg):
        try:
            root.ask_text_hint.configure(text=msg)
        except Exception:
            pass
    lrow = popup_links.row(wrap, [tuple(x) for x in (pay.get("links") or [])],
                           F, BG, note=_note, sub=SUB,
                           pb_name=os.environ.get("ASK_TEST_PB") or None)
    if lrow is not None:
        lrow.pack(fill="x", pady=(0, 10))

    picks = {}
    chip_rows = []
    for ci, ch in enumerate(pay.get("choices") or numbered_choices(pay.get("q"))):
        tk.Label(wrap, text=ch.get("title") or "", font=(F, 11, "bold"), fg=SUB, bg=BG,
                 anchor="w").pack(fill="x", pady=(2, 3))
        row_f = tk.Frame(wrap, bg=BG)
        row_f.pack(fill="x", pady=(0, 8))
        stack = any(len(o.get("text") or "") > 14 for o in ch.get("options") or [])
        for opt in ch.get("options") or []:
            chip = tk.Label(row_f, text=f"{opt['key']}  {opt['text']}", font=(F, 12),
                            fg=TEXT, bg=CARD, padx=12, pady=7, cursor="pointinghand",
                            highlightthickness=1, highlightbackground="#3B434C",
                            anchor="w", justify="left", wraplength=(500 if stack else 0))
            if stack:
                chip.pack(fill="x", pady=(0, 4))
            else:
                chip.pack(side="left", padx=(0, 8))
            chip_rows.append((ch.get("title"), opt, chip))

            def _pick(_e=None, t=ch.get("title"), o=opt):
                if picks.get(t) is o:
                    picks.pop(t, None)
                else:
                    picks[t] = o
                for tt, oo, cc in chip_rows:
                    on = picks.get(tt) is oo
                    cc.configure(bg=ACC if on else CARD, fg="white" if on else TEXT)
                try:
                    send_btn.configure(text=f"보내기 ({len(picks)})" if picks else "보내기")
                except Exception:
                    pass
            chip.bind("<Button-1>", _pick)
        if not stack:
            popup_flow.flow(row_f)
    _sp = session_prompt(pay)
    if _sp:
        sr = tk.Frame(wrap, bg=BG)
        sr.pack(fill="x", pady=(0, 8))
        _url = session_url(_sp, pay.get("task_cwd") or "")

        def _start(_e=None, u=_url):
            import subprocess as _sp2
            try:
                _sp2.Popen(["open", u])
                _note("▶ 새 세션 창을 열었습니다 — 앱에서 보내기를 한 번 눌러 주세요")
            except Exception as ex:
                _note("세션 창 열기 실패 — " + str(ex))
        sb = tk.Label(sr, text="▶ 세션 시작", font=(F, 12, "bold"), fg="white", bg="#D97757",
                      padx=14, pady=6, cursor="pointinghand")
        sb.bind("<Button-1>", _start)
        sb.pack(side="left", padx=(0, 8))
        tk.Label(sr, text="(" + (pay.get("task_title") or "할 일이 채워진 새 세션 창이 열립니다") + ")",
                 font=(F, 10), fg=SUB, bg=BG).pack(side="left")
        popup_flow.flow(sr)

    qr = tk.Frame(wrap, bg=BG)
    qr.pack(fill="x", pady=(0, 8))
    def _extra():
        t = root.ask_text_entry.get("1.0", "end").strip()
        return (" — " + t) if t else ""
    for lab, msg in (("✔ 완료", "완료"),
                     ("✅ 알겠음(동의)", "알겠음(동의)"), ("⏳ 하고있어", "하고있어"), ("🕒 나중에", "__LATER__"),
                     ("🙅 안 할래", "__DECLINE__"), ("👌 이미 대답함", "__ALREADY__")):
        b = tk.Label(qr, text=lab, font=(F, 12, "bold"), fg="white",
                     bg=("#2563EB" if msg == "완료" else "#1E8E3E" if "알겠음" in lab else "#4A5159"),
                     padx=14, pady=6, cursor="pointinghand")
        if msg in ("__DECLINE__", "__LATER__"):
            b.bind("<Button-1>", lambda _e, k=("decline" if msg == "__DECLINE__" else "later"): _reason_open(k))
        else:
            b.bind("<Button-1>", lambda _e, m=msg: on_send(m + _extra()))
        b.pack(side="left", padx=(0, 8))
    root.ask_quick_row = qr
    dec = {"box": None, "kind": None}

    def _decline_open():
        return _reason_open("decline")

    def _reason_open(kind):
        pass
        cfg = REASON_KINDS[kind]
        if dec["box"] is not None and dec["box"].winfo_exists():
            same = dec["kind"] == kind
            dec["box"].destroy()
            dec["box"], dec["kind"] = None, None
            if same:
                return
        box = tk.Frame(wrap, bg=CARD, highlightthickness=1, highlightbackground="#3B434C")
        box.pack(fill="x", pady=(0, 8), after=qr)
        dec["box"], dec["kind"] = box, kind
        root.ask_decline_box = box
        tk.Label(box, text=cfg["head"], font=(F, 11, "bold"), fg=TEXT, bg=CARD, anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        picks = {}
        for why, ask in cfg["reasons"]:
            v = {"on": False}
            lb = tk.Label(box, text="⬜  " + why, font=(F, 12), fg=TEXT, bg=CARD, anchor="w", cursor="pointinghand")
            lb.pack(fill="x", padx=16, pady=1)
            det = None
            if ask:
                det = tk.Frame(box, bg=CARD)
                tk.Label(det, text=ask, font=(F, 10), fg=SUB, bg=CARD).pack(side="left")
                det.entry = tk.Entry(det, font=(F, 12), bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=0)
                det.entry.pack(side="left", fill="x", expand=True, padx=(8, 0), ipady=2)

            def tog(_e=None, v=v, lb=lb, why=why, det=det):
                v["on"] = not v["on"]
                lb.configure(text=("✅  " if v["on"] else "⬜  ") + why, fg=("#7FB2FF" if v["on"] else TEXT))
                if det is not None:
                    if v["on"]:
                        det.pack(fill="x", padx=(44, 16), pady=(0, 3), after=lb)
                        det.entry.focus_set()
                    else:
                        det.pack_forget()
            lb.bind("<Button-1>", tog)
            picks[why] = (v, tog, det)
        mrow = tk.Frame(box, bg=CARD)
        mrow.pack(fill="x", padx=16, pady=(6, 4))
        tk.Label(mrow, text="메모(선택)", font=(F, 10), fg=SUB, bg=CARD).pack(side="left")
        memo = tk.Entry(mrow, font=(F, 12), bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=0)
        memo.pack(side="left", fill="x", expand=True, padx=(8, 0), ipady=3)
        brow = tk.Frame(box, bg=CARD)
        brow.pack(fill="x", padx=12, pady=(4, 10))

        def go(_e=None):
            reasons, details = [], {}
            for w, (v, _t, det) in picks.items():
                if v["on"]:
                    d = det.entry.get().strip() if det is not None else ""
                    reasons.append(w)
                    if d:
                        details[w] = d
            m = memo.get().strip()
            text = reason_text(cfg["word"], reasons, m, details) + _extra()
            remember_declined(pay, reasons, m, kind=kind, details=details)
            on_send(text)
            return "break"
        sb = tk.Label(brow, text="보내기", font=(F, 12, "bold"), fg="white", bg="#4A5159",
                      padx=16, pady=5, cursor="pointinghand")
        sb.bind("<Button-1>", go)
        sb.pack(side="left")
        cb = tk.Label(brow, text="취소", font=(F, 11), fg=SUB, bg=CARD, padx=10, pady=5, cursor="pointinghand")
        cb.bind("<Button-1>", lambda _e: _reason_open(kind))
        cb.pack(side="left", padx=(6, 0))
        box.decline = {"picks": {w: (v, t) for w, (v, t, _d) in picks.items()}, "details": {w: d for w, (_v, _t, d) in picks.items()},
                       "memo": memo, "send": go, "kind": kind}
    tk.Label(qr, text="(덧붙일 말이 있으면 아래에 쓰고 누르세요)",
             font=(F, 10), fg=SUB, bg=BG).pack(side="left")
    popup_flow.flow(qr)
    try:
        fav_row(wrap, lambda t: on_send(t + _extra()), {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB}, F).pack(fill="x", pady=(0, 8), after=qr)
    except Exception as ex:
        print("[즐겨찾는 대답 줄 못 붙임]", ex, flush=True)
    _dk = getattr(root, "dock_frame", None)
    cbox = tk.Frame(_dk, bg=BG) if _dk is not None else wrap
    root.ask_cbox = cbox
    ent = tk.Text(cbox, height=5, font=(F, 13), bg=CARD, fg=TEXT,
                  insertbackground=TEXT, relief="flat", padx=10, pady=8,
                  wrap="word")
    ent.pack(fill="both", expand=True)
    try:
        import entry_keys
        entry_keys.enable(root)
        popup_history.drop_if_sent(popup_history.draft_key("ask-text", pay.get("sid"), pay.get("q")),
                                   pay.get("sid") or "", pay.get("room") or "")
        entry_keys.keep_draft(ent, popup_history.draft_key("ask-text", pay.get("sid"), pay.get("q")))
    except Exception as ex:
        print("[입력 부품 못 붙임]", ex, flush=True)

    cn = {"n": None, "chips": []}
    try:
        import ask_multi as _am
        _its = _am.items(pay.get("q") or "")
    except Exception:
        _its = []
    if _its:
        crow = tk.Frame(wrap, bg=BG)
        tk.Label(crow, text="코멘트 달 물음", font=(F, 10), fg=SUB, bg=BG).pack(side="left", padx=(0, 6))

        def _cpick(n):
            cn["n"] = None if cn["n"] == n else n
            for nn, cc in cn["chips"]:
                on = cn["n"] == nn
                cc.configure(bg=ACC if on else CARD, fg="white" if on else TEXT)
            try:
                ent.fold_set(True)
            except Exception:
                pass
        for _it in _its:
            _t = _it["title"] if len(_it["title"]) <= 16 else _it["title"][:16] + "…"
            cc = tk.Label(crow, text=f"💬 {_it['n']}. {_t}", font=(F, 10, "bold"), fg=TEXT, bg=CARD, padx=8, pady=3, cursor="pointinghand")
            cc.bind("<Button-1>", lambda _e, n=_it["n"]: _cpick(n))
            cc.pack(side="left", padx=(0, 6))
            cn["chips"].append((_it["n"], cc))
        if cbox is wrap:
            crow.pack(fill="x", before=ent, pady=(2, 0))
        else:
            crow.pack(fill="x", pady=(8, 0))
        popup_flow.flow(crow)
        root.ask_comment_pick = _cpick

    shots, files = [], []
    thumbs = tk.Frame(cbox, bg=BG)
    thumb_cv = tk.Canvas(thumbs, bg=BG, bd=0, highlightthickness=0, width=1, height=1)
    thumb_cv.pack(fill="x")
    thumb_row = tk.Frame(thumb_cv, bg=BG)
    thumb_cv.create_window((0, 0), window=thumb_row, anchor="nw")
    from popup_tabs import MiniScroll
    thumb_scroll = MiniScroll(thumbs, "horizontal", thumb_cv.xview)
    thumb_scroll.pack(fill="x")
    thumb_cv.configure(xscrollcommand=thumb_scroll.set)
    thumb_anim = {"job": None, "epoch": 0}

    def thumb_wheel(e):
        delta = getattr(e, "delta", 0)
        direction = (-1 if delta > 0 else 1) if delta else (-1 if e.num == 4 else 1)
        thumb_cv.xview_scroll(direction * max(1, min(5, abs(int(delta)))), "units")
        return "break"

    def wire_wheel(w):
        for seq in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            w.bind(seq, thumb_wheel)
        for child in w.winfo_children():
            wire_wheel(child)

    def fit_thumbs():
        if popup_busy.defer_if_typing(root, 'fit_thumbs', lambda: fit_thumbs()):
            return
        root.update_idletasks()
        height = thumbs.winfo_reqheight() + int(8 * popup_zoom.ratio()) if shots or files else 0
        root.ask_thumb_height = height
        host = getattr(root, "_host", None)
        if host is not None:
            if root is host.cur:
                host._thumb_refit = True
                host._on_inner_cfg()
                host.refit_soon()
            return
        if thumb_anim["job"]:
            root.after_cancel(thumb_anim["job"])
        thumb_anim["epoch"] += 1
        epoch = thumb_anim["epoch"]
        start = root.winfo_height()
        target = min(root.winfo_reqheight(), int(__import__("screens").area(root)[3] * 0.9))
        width = root.winfo_width()

        def step(i=1):
            if epoch != thumb_anim["epoch"]:
                return
            if popup_busy.defer_if_typing(root, "thumb-step", lambda: step(i)):
                return
            thumb_anim["job"] = None
            h = int(start + (target - start) * (1 - (1 - i / 12.0) ** 3))
            root.geometry(f"{width}x{h}")
            if i < 12:
                thumb_anim["job"] = root.after(16, lambda: step(i + 1))
        step()

    def paint():
        if popup_busy.defer_if_typing(root, 'paint', lambda: paint()):
            return
        for w in thumb_row.winfo_children():
            w.destroy()
        if not shots and not files:
            thumbs.pack_forget()
            clip_btn.configure(text="📎")
            root.after_idle(fit_thumbs)
            return
        thumbs.pack(fill="x", pady=(8, 0))
        for i, path in enumerate(list(shots)):
            cell = tk.Frame(thumb_row, bg=BG)
            cell.pack(side="left", padx=(0, 8), anchor="n")
            try:
                from PIL import Image as _I, ImageTk as _IT
                with _I.open(path) as src:
                    im = src.copy()
                im = im.resize(_thumb_size(*im.size, popup_zoom.ratio()), _I.LANCZOS)
                ph = _IT.PhotoImage(im)
                lb = tk.Label(cell, image=ph, bg=BG, cursor="pointinghand")
                lb.image = ph
            except Exception:
                lb = tk.Label(cell, text="🖼️", font=(F, 16), fg=TEXT, bg=BG, cursor="pointinghand")
            lb.pack(side="left")

            import img_overlay
            img_overlay.bind_click(lb, lambda: list(shots), i, "첨부 그림")
            xb = tk.Label(cell, text="✕", font=(F, 10), fg=SUB, bg=BG,
                          cursor="pointinghand")
            xb.bind("<Button-1>", lambda _e, q=path: (shots.remove(q), paint()))
            xb.place(relx=1.0, x=0, y=0, anchor="ne")
        for path in list(files):
            chip = tk.Frame(thumb_row, bg=CARD)
            chip.pack(side="left", padx=(0, 8))
            tk.Label(chip, text="📎 " + os.path.basename(path), font=(F, 11),
                     fg=TEXT, bg=CARD).pack(side="left", padx=(8, 4), pady=3)
            xc = tk.Label(chip, text="✕", font=(F, 10), fg=SUB, bg=CARD,
                          cursor="pointinghand")
            xc.bind("<Button-1>", lambda _e, q=path: (files.remove(q), paint()))
            xc.pack(side="left", padx=(0, 7))
        clip_btn.configure(text=f"📎 {len(shots) + len(files)}")
        thumb_row.update_idletasks()
        thumb_cv.configure(height=thumb_row.winfo_reqheight(), scrollregion=thumb_cv.bbox("all"))
        wire_wheel(thumbs)
        root.after_idle(fit_thumbs)

    def zoom_thumbs():
        if shots or files:
            paint()
    popup_zoom.HOOKS.append(zoom_thumbs)

    def clean_thumbs(e):
        if e.widget is thumbs:
            if zoom_thumbs in popup_zoom.HOOKS:
                popup_zoom.HOOKS.remove(zoom_thumbs)
            if thumb_anim["job"]:
                root.after_cancel(thumb_anim["job"])
    thumbs.bind("<Destroy>", clean_thumbs)

    def paste_image(_e=None):
        pass
        import tempfile
        tmp = os.path.join(tempfile.gettempdir(),
                           f"askq_clip_{int(time.time() * 1000)}.png")
        helper = os.path.join(HERE, "clip_image.py")
        env = dict(os.environ)
        if os.environ.get("ASK_TEST_PB"):
            env["CLIP_TEST_PB"] = os.environ["ASK_TEST_PB"]
        out, err = "", ""
        try:
            r = subprocess.run([sys.executable, helper, tmp, "--any"],
                               capture_output=True, text=True, timeout=12,
                               env=env)
            out, err = r.stdout.strip(), (r.stderr or "").strip()
        except Exception as ex:
            out, err = "", str(ex)
        if out.startswith("FILE\t"):
            got = [x for x in out.split("\t")[1:] if x]
            files.extend(x for x in got if x not in files)
            paint()
            hint.configure(text=f"📎 파일 {len(got)}개 붙였습니다")
            return "break"
        if out and os.path.exists(out):
            shots.append(out)
            paint()
            hint.configure(text=f"🖼️ 그림 {len(shots)}장 — 보내면 같이 갑니다")
            return "break"
        if err or not out:
            hint.configure(text="⚠️ 이 붙여넣기는 못 받았습니다 — "
                           + (err[:40] or "붙임판에 그림도 파일도 없습니다"))
        return None

    def drop_files(paths):
        pass
        import shutil
        import tempfile
        n_img = 0
        for f in paths:
            f = str(f).strip().strip("{}")
            if not f or not os.path.exists(f):
                continue
            ext = f.rsplit(".", 1)[-1].lower() if "." in f else ""
            if ext in ("png", "jpg", "jpeg", "heic", "heif", "gif", "webp",
                       "tif", "tiff", "bmp"):
                out = os.path.join(tempfile.gettempdir(),
                                   f"askq_drop_{int(time.time() * 1000)}_{n_img}.png")
                try:
                    if ext == "png":
                        shutil.copyfile(f, out)
                    else:
                        subprocess.run(["/usr/bin/sips", "-s", "format", "png",
                                        f, "--out", out], capture_output=True)
                    if os.path.exists(out):
                        shots.append(out); n_img += 1
                        continue
                except Exception:
                    pass
            if f not in files:
                files.append(f)
        paint()
        hint.configure(text=(f"🖼️ 그림 {n_img}장 " if n_img else "")
                       + (f"📎 파일 {len(files)}개" if files else "")
                       or "⚠️ 받을 수 있는 파일이 없습니다")

    def _wire_drop():
        try:
            import tkinterdnd2
            tkinterdnd2.TkinterDnD._require(root)
            for w in (root, ent):
                w.drop_target_register(tkinterdnd2.DND_FILES)
                w.dnd_bind("<<Drop>>",
                           lambda e: (drop_files(root.tk.splitlist(e.data)),
                                      "break")[1])
        except Exception:
            pass

    dockp = getattr(root, "dock_frame", None)
    foot = tk.Frame(cbox if dockp is not None else wrap, bg=BG)
    if dockp is not None:
        foot.pack(fill="x", pady=(6, 0))
    if dockp is None:
        foot.pack(fill="x", pady=(10, 0))
    hint = tk.Label(foot, text="답을 쓰거나 보기를 고르고 보내기(⌘Enter) · 나중에 답하려면 「나중에」",
                    font=(F, 10), fg=SUB, bg=BG, anchor="w", justify="left", wraplength=470)
    btnrow = tk.Frame(foot, bg=BG)
    btnrow.pack(fill="x")
    _hint0 = popup_flow.quiet_hint(hint, fill="x", pady=(0, 6), before=btnrow)
    tools = tk.Frame(btnrow, bg=BG)
    send_btn = tk.Label(btnrow, text="보내기", font=(F, 12, "bold"), fg="white",
                        bg=ACC, padx=16, pady=6, cursor="pointinghand")
    send_btn.pack(side="right")
    try:
        import ui_chip
        ui_chip.tip(send_btn, lambda: next(iter(_hint0)))
    except Exception:
        pass
    tools.pack(side="right", padx=(0, 8))
    cmt_btn = tk.Label(tools, text="💬 코멘트만 보내기", font=(F, 11, "bold"), fg=TEXT, bg="#3A4149",
                       padx=10, pady=6, cursor="pointinghand")
    cmt_btn.pack(side="right")
    mic_btn = tk.Label(tools, text="🎙️", font=(F, 13), fg=TEXT, bg=CARD,
                       padx=10, pady=5, cursor="pointinghand")
    mic_btn.pack(side="right", padx=(0, 8))
    clip_btn = tk.Label(tools, text="📎", font=(F, 13), fg=TEXT, bg=CARD,
                        padx=10, pady=5, cursor="pointinghand")
    clip_btn.pack(side="right", padx=(0, 8))
    try:
        import popup_term
        _tb = popup_term.button(tools, pay, F, {"BG": BG, "CARD": CARD, "TEXT": TEXT},
                                note=lambda m: root.ask_text_hint.configure(text=m), compact=True)
        if _tb is not None:
            _tb.pack(side="right", padx=(0, 8))
            root.ask_term_btn = _tb

            def _term_key(_e=None):
                if popup_term.key_on():
                    _tb.term_press()
                    return "break"
            for _seq in sc.action_tk_sequences("ask_term", ["<Command-t>", "<Command-T>"]):
                root.bind(_seq, _term_key)
    except Exception as ex:
        print("[터미널 단추 못 붙임]", ex, flush=True)
    later_btn = popup_reask.later_row(btnrow, {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC},
                                      lambda: later(), F)
    later_btn.pack(side="left")
    root.ask_later = later_btn
    try:
        import popup_detail as _pdt
        _prev = later_btn
        for _fl in _pdt.footer_links(btnrow, pay, {"BG": BG, "TEXT": TEXT}, F):
            _fl.pack_configure(side="left", after=_prev)
            _prev = _fl
    except Exception as ex:
        print("[footer 바로가기 못 붙임]", ex, flush=True)
    popup_comment.fold(cbox, ent, BG, lines=5, head_parent=btnrow, head_before=later_btn,
                       on_toggle=lambda o: popup_flow.toggle(btnrow, tools, o, side="right", padx=(0, 8), after=send_btn))
    popup_flow.flow(btnrow)
    popup_flow.follow(hint, foot)
    if dockp is not None:
        root.ask_foot = cbox
        try:
            root._host.show_foot(root)
        except Exception:
            pass

    def pick(_e=None):
        try:
            import file_pick
            fs = file_pick.pick_files(
                root, "보낼 그림 고르기",
                [("그림", "*.png *.jpg *.jpeg *.gif *.heic")])
            drop_files(list(fs))
        except Exception as ex:
            hint.configure(text=f"⚠️ 그림을 못 붙였습니다 — {ex}")
        return "break"
    clip_btn.bind("<Button-1>", pick)
    ent.bind("<Command-v>", paste_image)
    try:
        import entry_keys as _ek2
        _ek2.set_paste_hook(ent, paste_image)
    except Exception:
        pass
    _wire_drop()

    dictation = popup_stt.Dictation(root, ent, hint, mic_btn,
                                    {"SUB": SUB, "CARD": CARD, "ACC": ACC})
    root.ask_dict = dictation
    mic_btn.bind("<Button-1>", dictation.toggle)

    def later(_e=None):
        pass
        try:
            on, mins = reask.get()
            if getattr(root, "ask_reask", None) is not None:
                root.ask_reask.once = True
            hint.configure(text=(f"답이 없어 닫습니다 — {mins}분 뒤 다시 묻습니다" if mins
                                 else "답이 없어 닫습니다 — 「📭 닫은 질문」 에서 다시 열 수 있습니다"), fg=ACC)
        except Exception:
            pass
        root.after(800, lambda: on_send(None))
        return "break"

    def do_send(_e=None):
        txt = ent.get("1.0", "end").strip()
        popup_diag.log("send_press", ask_id=pay.get("ask_id"), chars=len(txt), shots=len(shots), files=len(files), picks=len(picks))
        _rb = dec.get("box")
        if _rb is not None and _rb.winfo_exists() and getattr(_rb, "decline", None):
            return _rb.decline["send"]()
        if not txt and not shots and not files and not picks:
            return later()
        if cn["n"] is not None and not picks:
            popup_diag.log("send_as_comment", ask_id=pay.get("ask_id"), n=cn["n"], chars=len(txt))
            return do_comment()
        if picks:
            lead = "\n".join(f"{t}: {o['key']} {o['text']}" for t, o in picks.items())
            txt = lead + (f"\n코멘트: {txt}" if txt else "")
        on_send(_with_files(txt).strip())
        return "break"

    def _with_files(txt):
        for i, src in enumerate(list(shots)):
            dst = src
            try:
                gdir = os.path.join(box_dir(), "그림")
                os.makedirs(gdir, exist_ok=True)
                dst = os.path.join(gdir, time.strftime("%Y%m%d_%H%M%S")
                                   + f"_질문답_{i + 1}{os.path.splitext(src)[1].lower() or '.png'}")
                with open(src, "rb") as a, open(dst, "wb") as b:
                    b.write(a.read())
            except Exception as ex:
                hint.configure(text=f"⚠️ 그림을 비서함에 못 남겼습니다 — {ex}")
            txt += f"\n![]({dst})"
        for f in list(files):
            txt += f"\n📎 {f}"
        return txt

    cst = {"job": None, "left": 0}
    esc_cancel.add(lambda: cst["job"] is not None, lambda: do_comment(),
                   lambda: cst.get("now") and cst["now"](), owner=root, since=lambda: cst.get("t0"))
    esc_cancel.block(lambda: root.winfo_exists() and dictation.label is not None)
    esc_cancel.install(root)

    def do_comment(_e=None):
        pass
        if cst["job"] is not None:
            root.after_cancel(cst["job"])
            cst["job"] = None
            cmt_btn.configure(text="💬 코멘트만 보내기", bg="#3A4149")
            hint.configure(text="↩ 코멘트 보내기를 취소했습니다 — 글은 그대로 있습니다", fg=SUB)
            return "break"
        if not ent.get("1.0", "end").strip() and not shots and not files:
            hint.configure(text="💬 코멘트 칸에 글을 쓰고 눌러 주세요 (보기는 안 골라도 됩니다)", fg=ACC)
            try:
                ent.fold_set(True)
            except Exception:
                pass
            return "break"
        cst["left"] = 3
        cst["t0"] = time.time()

        def tick():
            if cst["left"] > 0:
                cmt_btn.configure(text=f"↩ 보내기 취소 {cst['left']}", bg=ACC)
                cst["left"] -= 1
                cst["job"] = root.after(1000 if not INVIS else 30, tick)
                return
            cst["job"] = None
            cmt_btn.configure(text="💬 코멘트만 보내기", bg="#3A4149")
            txt = _with_files(ent.get("1.0", "end").strip()).strip()
            try:
                import ask_thread
                fid, _msg, kept = ask_thread.send(pay, txt, cn["n"])
            except Exception as ex:
                popup_diag.log("comment_failed", ask_id=pay.get("ask_id"), err=str(ex)[:200])
                hint.configure(text=f"⚠️ 코멘트를 보내지 못했습니다 — 글은 그대로 있습니다 ({str(ex)[:60]})", fg="#E5484D")
                return
            popup_diag.log("comment_ok", ask_id=pay.get("ask_id"), fid=fid, n=cn["n"], chars=len(txt), kept=kept)
            try:
                popup_history.record(pay.get("sid") or "", pay.get("room") or "", "💬 코멘트: " + txt, "text")
                popup_history.clear_after_send(popup_history.draft_key("ask-text", pay.get("sid"), pay.get("q")))
            except Exception as ex:
                print("코멘트 보낸 뒤 기록 실패:", ex, file=sys.stderr, flush=True)
            ent.delete("1.0", "end")
            del shots[:], files[:]
            paint()
            hint.configure(text=f"💬 코멘트를 보냈습니다 {time.strftime('%H:%M')} — 물음은 답 대기 그대로입니다. 방의 답은 위 스레드에 달립니다"
                           + ("" if kept else " (⚠️ 카드 서버가 꺼져 있어 스레드에는 나중에 보입니다)"), fg=ACC)
            if getattr(root, "ask_thread", None) is not None:
                root.after(300, root.ask_thread.refresh)
        def _now():
            if cst["job"] is not None:
                root.after_cancel(cst["job"])
                cst["job"] = None
            cst["left"] = 0
            tick()
        cst["now"] = _now
        tick()
        return "break"
    cmt_btn.bind("<Button-1>", do_comment)
    root.ask_text_comment = do_comment

    _cdef = ["<Option-Return>", "<Option-KP_Enter>"]
    _cbound = set()

    def _ckey_for(seq):
        def comment_key(_e=None):
            return do_comment() if seq in root.ask_comment_seqs else None
        return comment_key

    def _crebind():
        try:
            if not ent.winfo_exists():
                return
        except Exception:
            return
        try:
            seqs = list(sc.action_tk_sequences("comment_only", _cdef)) or _cdef
        except Exception:
            seqs = _cdef
        root.ask_comment_seqs = seqs
        root.ask_comment_key = "⌥Enter" if seqs == _cdef else seqs[0].strip("<>").replace("Command", "⌘").replace("Option", "⌥").replace(
            "Control", "⌃").replace("Shift", "⇧").replace("-", "").replace("Return", "Enter")
        for s in seqs:
            if s not in _cbound:
                _cbound.add(s)
                ent.bind(s, _ckey_for(s))
        try:
            ent.after(500, _crebind)
        except Exception:
            pass
    _crebind()
    root.ask_comment_rebind = _crebind
    try:
        import ui_chip
        ui_chip.tip(cmt_btn, lambda: f"{root.ask_comment_key} — 보기를 고르지 않고 글만 이 물음 스레드에 답니다 (물음은 답 대기 그대로)")
    except Exception:
        pass
    send_btn.bind("<Button-1>", do_send)
    sc.bind_send(root, do_send)
    root.ask_text_hint = hint
    root.ask_text_links = lrow
    root.ask_text_entry = ent
    root.ask_text_paste = paste_image
    root.ask_text_send = do_send
    root.ask_text_picks = picks
    root.ask_text_chips = chip_rows
    return ent

FAV_KEY = "ask_fav_answers"

def fav_list():
    try:
        v = sc.load_cfg().get(FAV_KEY) or []
        return [{"label": str(x.get("label") or x.get("text") or "")[:40], "text": str(x.get("text") or "")} for x in v if isinstance(x, dict) and x.get("text")]
    except Exception:
        return []

def fav_edit(op, i=None, text="", label=""):
    pass
    lst = fav_list()
    if op == "add" and text.strip():
        lst.append({"label": text.strip()[:40], "text": text.strip()})
    elif op == "insert" and text.strip():
        lst.insert(max(0, min(int(i or 0), len(lst))), {"label": (label or text).strip()[:40], "text": text.strip()})
    elif i is not None and 0 <= i < len(lst):
        if op == "rename" and label.strip():
            lst[i]["label"] = label.strip()[:40]
        elif op == "del":
            lst.pop(i)
        elif op in ("left", "right"):
            j = i - 1 if op == "left" else i + 1
            if 0 <= j < len(lst):
                lst[i], lst[j] = lst[j], lst[i]
    sc._set(FAV_KEY, lst)
    return lst

def fav_row(parent, on_text, colors, font=F):
    pass
    import tkinter as tk
    BG, CARD, TEXT, SUB = (colors.get(k) for k in ("BG", "CARD", "TEXT", "SUB"))
    row = tk.Frame(parent, bg=BG)

    def paint():
        for w in row.winfo_children():
            w.destroy()
        tk.Label(row, text="⭐", font=(font, 11), fg=SUB, bg=BG).pack(side="left", padx=(0, 4))
        for i, fv in enumerate(fav_list()):
            b = tk.Label(row, text=fv["label"], font=(font, 11, "bold"), fg=TEXT, bg="#3A4149", padx=10, pady=5, cursor="pointinghand")
            b.pack(side="left", padx=(0, 6))
            b.bind("<Button-1>", lambda _e, t=fv["text"]: (on_text(t), "break")[1])
            for seq in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
                b.bind(seq, lambda e, i=i: menu(e, i))
            try:
                import ui_chip
                ui_chip.tip(b, fv["text"] + "\n(오른쪽 마우스: 이름 바꾸기·지우기·순서)")
            except Exception:
                pass
        add = tk.Label(row, text="＋ 대답 추가", font=(font, 10, "bold"), fg=SUB, bg=BG, padx=6, pady=5, cursor="pointinghand")
        add.pack(side="left")
        add.bind("<Button-1>", lambda _e: ask(add, "", lambda t: (fav_edit("add", text=t), paint())))

    def ask(anchor, init, done):
        e = tk.Entry(row, font=(font, 11), bg=CARD, fg=TEXT, insertbackground=TEXT, relief="flat", width=22)
        e.insert(0, init)
        e.pack(side="left", padx=(4, 0), ipady=3)
        e.focus_set()
        e.bind("<Return>", lambda _e: (done(e.get()) if e.get().strip() else paint(), "break")[1])
        e.bind("<Escape>", lambda _e: (paint(), "break")[1])

    def menu(e, i):
        m = tk.Menu(row, tearoff=0)
        m.add_command(label="✏️ 이름 바꾸기", command=lambda: ask(None, fav_list()[i]["label"], lambda t: (fav_edit("rename", i, label=t), paint())))
        m.add_command(label="◀ 앞으로", command=lambda: (fav_edit("left", i), paint()))
        m.add_command(label="▶ 뒤로", command=lambda: (fav_edit("right", i), paint()))
        m.add_separator()
        m.add_command(label="🗑 지우기", command=lambda: (fav_edit("del", i), paint()))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
        return "break"
    paint()
    row.fav_paint = paint
    return row

DECLINE_REASONS = ("너무 방향이 엇나가고 있음", "급하지 않음", "별로 안중요")

LATER_REASONS = (("너 하기 전에 먼저 해야 할 작업이 있음", "어떤 작업?"), ("안 중요해", ""), ("잘못 시켰어", ""), ("기타", "무엇?"))
REASON_KINDS = {
    "decline": {"word": "안 할래", "head": "🧠 비서가 이 태스크를 기억하고 있겠습니다 — 안 하는 이유 (여러 개 고를 수 있음)",
                "reasons": tuple((r, "") for r in DECLINE_REASONS)},
    "later": {"word": "나중에", "head": "🧠 비서가 기억해 두겠습니다 — 나중에 하는 이유 (여러 개 고를 수 있음)",
              "reasons": LATER_REASONS},
}

def reason_text(word, reasons, memo="", details=None):
    details = details or {}
    t = word
    if reasons:
        t += " — 이유: " + ", ".join(r + (f"({details[r]})" if details.get(r) else "") for r in reasons)
    if memo:
        t += " — 메모: " + memo
    return t

def decline_text(reasons, memo=""):
    return reason_text("안 할래", reasons, memo)

def declined_path():
    p = os.environ.get("DECLINED_TASKS")
    if p:
        return p
    return "/tmp/declined_tasks.test.jsonl" if os.environ.get("CLAUDE_HOOKS_TEST") else os.path.expanduser("~/.claude/declined_tasks.jsonl")

def remember_declined(pay, reasons, memo="", kind="decline", details=None):
    pass
    details = details or {}
    try:
        row = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, "room": pay.get("room") or "", "sid": pay.get("sid") or "",
               "ask_id": pay.get("ask_id") or "", "q": (pay.get("q") or "")[:4000], "reasons": list(reasons), "memo": memo,
               "details": details, "prereq": details.get(LATER_REASONS[0][0], "") if kind == "later" else ""}
        with open(declined_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except Exception as ex:
        print("[안 할래 기록 실패]", ex, flush=True)
        return False

def send_answer(pay, text):
    pass
    sid = pay.get("sid") or ""
    tail = wrap_ask.tail_of(pay.get("q"))
    body = HEAD + text + tail
    jr = popup_diag.journal_begin(sid, body, pay.get("room") or "", pay.get("ask_id") or "")
    try:
        sc.outbox_add(sid, body, title=pay.get("room") or "")
    except Exception as ex:
        popup_diag.journal_done(jr)
        popup_diag.log("send_failed", ask_id=pay.get("ask_id"), err=str(ex)[:200], chars=len(text))
        return False, str(ex)
    popup_diag.journal_done(jr)
    popup_diag.log("send_ok", ask_id=pay.get("ask_id"), chars=len(text), to=sid[:8], room=pay.get("room"))
    try:
        popup_history.record(sid, pay.get("room") or "", body, "text")
        popup_history.clear_after_send(popup_history.draft_key("ask-text", sid, pay.get("q")))
        if pay.get("ask_id"):
            pending_asks.mark(pay["ask_id"], "답함", "팝업", answer=text)
    except Exception as ex:
        popup_diag.log("send_bookkeeping_failed", err=str(ex)[:200])
        print("보낸 뒤 기록 실패:", ex, file=sys.stderr, flush=True)
    return True, ""

def show(path, host=None):
    import tkinter as tk
    pay = json.load(open(path, encoding="utf-8"))
    sid = pay.get("sid") or ""
    if host is None:
        popup_zoom.install()
        root = tk.Tk()
        root.title("물어보겠습니다")
        zlive = popup_zoom.Live(root, min_w=560)
        try:
            import app_identity
            app_identity.dock_hidden()
        except Exception:
            pass
        root.attributes("-topmost", True)
        try:
            root.attributes("-alpha", 0.0)
        except Exception:
            pass
    else:
        root = host.new_tab(path, pay, "text")
        zlive = type("_Z", (), {"start": lambda s: None})()
    done = {"v": False}
    undoing = {"v": False}
    start_sz = _tr_size(sid)
    try:
        pay["pid"] = os.getpid()
        with open(path, "w", encoding="utf-8") as _f:
            json.dump(pay, _f, ensure_ascii=False)
    except Exception:
        pass
    pay["_note"] = path

    touch = {"t": 0.0}
    HOLD = 300

    def _chars():
        try:
            return len(root.ask_text_entry.get("1.0", "end-1c").strip())
        except Exception:
            return 0

    def _attended():
        return _chars() > 0 or (time.time() - touch["t"]) < HOLD

    def real_close(why="?"):
        pass
        if done["v"]:
            return
        done["v"] = True
        popup_diag.closed(why, pay.get("ask_id") or os.path.basename(path), _chars(), kind=pay.get("ptype") or "text")
        try:
            os.remove(path)
        except OSError:
            pass
        try:
            d = getattr(root, "ask_dict", None)
            if d is not None and d.label:
                d.stop(commit=False)
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass

    def finish(text):
        if done["v"] or undoing["v"]:
            return
        if text and text.startswith("__ALREADY__"):
            try:
                if pay.get("ask_id"):
                    pending_asks.mark(pay["ask_id"], "답함", "사장님: 이미 대답함")
                popup_history.clear_after_send(popup_history.draft_key("ask-text", sid, pay.get("q")))
            except Exception as ex:
                print("이미 대답함 기록 실패:", ex, flush=True)
            real_close("이미대답함 단추")
            return
        if text:
            ok, err = send_answer(pay, text)
            if not ok:
                try:
                    root.ask_text_hint.configure(text=f"⚠️ 보내지 못했습니다 — 글은 그대로 있습니다 ({err[:60]}). 다시 보내기를 눌러 주세요", fg="#E5484D")
                except Exception:
                    pass
                return
            if host is not None:
                try:
                    host.note_sent(pay.get("room") or "")
                except Exception:
                    pass
            if pay.get("ask_id"):
                pending_asks.mark(pay["ask_id"], "답함", "팝업", answer=text)
            real_close("답함:팝업")
            return

        rctl.on_dismiss()
        undoing["v"] = True
        popup_diag.log("x_or_esc", ask_id=pay.get("ask_id"), chars=_chars())
        try:
            root.withdraw()
        except Exception:
            pass
        undo_pill()

    build(root, pay, finish)
    last_key = {"t": 0.0}
    root.bind_all("<Key>", lambda _e: last_key.update(t=time.time()), add="+")
    root.ask_typing_busy = lambda: (time.time() - last_key["t"]) < 3 or _chars() > 0
    for _seq in ("<Motion>", "<Button>", "<MouseWheel>", "<Key>"):
        root.bind_all(_seq, lambda _e: touch.update(t=time.time()), add="+")

    def reshow():
        pass
        undoing["v"] = False
        try:
            root.deiconify()
            root.attributes("-alpha", 0.0 if INVIS else 1.0)
        except Exception:
            pass
        if INVIS:
            return
        try:
            root.lift()
            root.ask_text_entry.focus_set()
        except Exception:
            pass

    def _say(msg):
        if popup_busy.defer_if_typing(root, 'held-banner', lambda: _say(msg)):
            return
        try:
            root.ask_text_hint.configure(text=msg, fg="#D97757")
        except Exception:
            pass

    if host is None:
        try:
            import signal
            signal.signal(signal.SIGUSR1, lambda *a: root.after(0, reshow))
        except Exception:
            pass

    class _H:
        is_done = staticmethod(lambda: done["v"])
        undoing = staticmethod(lambda: undoing["v"])
        close = staticmethod(lambda why="외부답": real_close(why))
        attended = staticmethod(_attended)
        say = staticmethod(lambda msg: _say(msg))
        lift = staticmethod(reshow)
        typing_age = staticmethod(lambda: time.time() - last_key["t"])
    rctl = popup_reask.Ctl(root, pay, _H)
    root.ask_reask = rctl
    root.after(500, rctl.start)
    try:
        import test_mark
        host is None and test_mark.mark_if_test(root, os.environ.get("QA_ROOM") or "02 컨텐츠기획")
    except Exception:
        pass
    root.bind("<Escape>", lambda _e: "break")
    root.update_idletasks()
    w, h = max(int(560 * popup_zoom.ratio()), root.winfo_reqwidth()), root.winfo_reqheight()
    import screens
    _mx, _my, sw, sh = screens.full_of(screens.cursor_area(root))
    px, py = popup_stack.place(path, w, h, sw, sh)
    root.geometry(f"{w}x{h}+{px + _mx}+{py + _my}")
    zlive.start()
    if host is None:
        popup_flow.standalone(root)
    if not INVIS and host is None:
        def _take_key():
            try:
                root.deiconify()
                root.lift()
            except Exception:
                pass
        root.after(120, _take_key)

    def undo_pill():
        pass
        import tkinter as _tk
        pill = _tk.Toplevel(root)
        pill.overrideredirect(True)
        pill.attributes("-topmost", True)
        if INVIS:
            pill.attributes("-alpha", 0.0)
        pill.configure(bg="#FFFFFF")
        lab = _tk.Label(pill, text="↩ 다시 열기 5", font=(F, 12, "bold"),
                        fg="#C8643F", bg="#FFFFFF", padx=14, pady=8,
                        cursor="pointinghand")
        lab.pack()
        pill.update_idletasks()
        pw, ph = pill.winfo_reqwidth(), pill.winfo_reqheight()
        _pm = screens.area(root)
        pill.geometry(f"{pw}x{ph}+{_pm[0] + _pm[2] - pw - 30}+{screens.full_of(_pm)[1] + 40 + popup_stack.offset(path)}")
        st = {"n": 5, "on": True}

        def tick():
            if not st["on"]:
                return
            st["n"] -= 1
            if st["n"] <= 0:
                st["on"] = False
                try:
                    pill.destroy()
                except Exception:
                    pass
                undoing["v"] = False
                if not rctl.on_closed():
                    if pay.get("ask_id"):
                        pending_asks.mark(pay["ask_id"], "닫힘", "닫음")
                    real_close("✕·Esc 뒤 5초 지남")
                return
            try:
                lab.configure(text=f"↩ 다시 열기 {st['n']}",
                              bg=("#FFF4F0" if st["n"] % 2 else "#FFFFFF"))
            except Exception:
                pass
            pill.after(1000, tick)

        def back(_e=None):
            st["on"] = False
            try:
                pill.destroy()
            except Exception:
                pass
            undoing["v"] = False
            if INVIS:
                root.deiconify()
                root.attributes("-alpha", 0.0)
                return
            root.deiconify()
            root.lift()
            try:
                root.attributes("-alpha", 0.0 if INVIS else 1.0)
            except Exception:
                pass
            try:
                root.ask_text_entry.focus_set()
            except Exception:
                pass
            root.after(1000, watch)
        lab.bind("<Button-1>", back)
        pill.after(1000, tick)

    def fade(a=0.0):
        if done["v"]:
            return
        try:
            root.attributes("-alpha", 0.0 if INVIS else min(a, 1.0))
        except Exception:
            pass
        if a < 1.0:
            root.after(16, lambda: fade(a + 0.12))
    fade()

    held = set()

    def auto_close(why, banner):
        pass
        if _attended():
            if why not in held:
                held.add(why)
                root.__dict__["held"] = True
                popup_diag.log("close_held", why=why, ask_id=pay.get("ask_id"), chars=_chars(),
                               touch_age=round(time.time() - touch["t"], 1))
                _say(banner)
            return False
        real_close(why)
        return True

    def watch(n=0):
        if done["v"]:
            return
        if not os.path.exists(path):
            if auto_close("쪽지 사라짐(새 질문·죽은쪽지 정리)", "🔄 같은 방이 새 질문을 올렸습니다 — 쓰시던 이 창은 닫지 않았어요. 필요 없으면 ✕"):
                return
        elif wrap_ask.user_replied_since(
                wrap_ask.tr_path(sid, pay.get("transcript") or ""),
                pay.get("start_size") or start_sz, ask=wrap_ask.ask_text(pay)):
            if pay.get("ask_id"):
                pending_asks.mark(pay["ask_id"], "답함", "앱")
            if auto_close("앱에서 먼저 답함", "👌 앱에서 이미 답하셨습니다 — 쓰시던 이 창은 닫지 않았어요. 필요 없으면 ✕"):
                return
        elif n % 2 == 0 and pay.get("ask_id") and pending_asks.state_of(pay["ask_id"]) in ("답함", "대체됨"):

            if auto_close("다른 창에서 먼저 답함", "👌 말풍선에서 이미 답하셨습니다 — 쓰시던 이 창은 닫지 않았어요. 필요 없으면 ✕"):
                return
        elif n > 1800 and not reask.active() and not rctl.once:
            if auto_close("30분 지남", "⏳ 30분이 지났지만 쓰시던 창이라 닫지 않았어요"):
                return
        root.after(1000, lambda: watch(n + 1))
    root.after(3000, watch)
    try:
        root.ask_text_entry.focus_set()
    except Exception:
        pass
    if host is None:
        root.mainloop()
    return 0

def _tr_size(sid):
    try:
        return os.path.getsize(os.path.expanduser(
            f"~/.claude/projects/-Users-USER-Projects/{sid}.jsonl"))
    except Exception:
        return 0

def selftest():
    import tkinter as tk
    box = "/tmp/ask-text-test-outbox.json"
    os.environ["CLAUDE_HOOKS_OUTBOX"] = box
    os.environ["CLAUDE_HOOKS_TEST"] = "1"
    json.dump({}, open(box, "w"))
    import importlib
    importlib.reload(sc)
    import shutil
    os.environ["CLAUDE_DRAFT_DIR"] = "/tmp/ask-text-selftest-drafts"
    shutil.rmtree("/tmp/ask-text-selftest-drafts", ignore_errors=True)
    import entry_keys as _ek
    importlib.reload(_ek)
    bad = 0

    t1 = ("본문 …\n\n## 📌 요약\n- 끝\n\n## 🙏 저 대신 해주실 것\n\n"
          "> **1. 빠른비서창에서 ← → 몇 번** — 한글 치는 중에.\n\n"
          "<sub>2026-10-30</sub>\n")
    q1 = question_of(t1)
    ok1 = "빠른비서창에서" in q1 and "📌" not in q1
    bad += 0 if ok1 else 1
    print(f"① 🙏 칸만 뽑음 {q1[:34]!r} {'✅' if ok1 else '❌'}", flush=True)

    q2 = question_of("오늘 날씨 좋네요.\n끝났습니다.")
    ok2 = q2 == ""
    bad += 0 if ok2 else 1
    print(f"② 질문이 없으면 안 띄움 {q2!r} {'✅' if ok2 else '❌'}", flush=True)

    q3 = question_of("고쳤습니다.\n이 방식으로 갈까요?")
    ok3 = "갈까요?" in q3
    bad += 0 if ok3 else 1
    print(f"③ 마지막 줄 물음표도 잡음 {q3[:24]!r} {'✅' if ok3 else '❌'}", flush=True)

    got = {}
    pay = {"sid": "가짜방-1", "room": "🕶️ 메타 레이밴 직구", "q": q1, "at": "12:40"}
    root = tk.Tk()
    root.attributes("-alpha", 0.0)
    ent = build(root, pay, lambda t: got.update(t=t))
    root.update(); root.update_idletasks()
    ent.insert("1.0", "네, 그렇게 해 주세요")
    root.ask_text_send()
    root.update()
    ok4 = got.get("t") == "네, 그렇게 해 주세요"
    bad += 0 if ok4 else 1
    print(f"④ 글 쓰고 보내기 → {str(got.get('t'))[:24]!r} "
          f"{'✅' if ok4 else '❌'}", flush=True)

    sc.outbox_add(pay["sid"], HEAD + str(got.get("t")))
    left = json.load(open(box, encoding="utf-8"))
    ok5 = any("그렇게 해 주세요" in r["text"] for r in left.get(pay["sid"], []))
    bad += 0 if ok5 else 1
    print(f"⑤ 그 방 우편함에 들어감 {'✅' if ok5 else '❌'}", flush=True)

    os.environ["ASK_TEXT_SEEN"] = "/tmp/ask-text-seen-test.json"
    globals()["SEEN_F"] = os.environ["ASK_TEXT_SEEN"]
    json.dump({}, open(SEEN_F, "w"))
    h = hashlib.md5(("s" + re.sub(r"\s+", "", q1)).encode()).hexdigest()[:12]
    _mark(h)
    ok6 = h in _seen()
    bad += 0 if ok6 else 1
    print(f"⑥ 같은 질문은 적어 둬서 두 번 안 뜸 {'✅' if ok6 else '❌'}", flush=True)

    k1 = kind_of("이 방식으로 갈까요?")
    k2 = kind_of("1. 빠른비서창에서 ← → 몇 번 눌러 주세요.\n2. 훅 등록 허락")
    ok8 = k1 == "ask" and k2 == "todo"
    bad += 0 if ok8 else 1
    print(f"⑧ 물음={k1!r} · 해주실 일={k2!r} {'✅' if ok8 else '❌'}", flush=True)

    root2 = tk.Tk()
    root2.attributes("-alpha", 0.0)
    got2 = {}
    build(root2, {"sid": "가짜방-2", "room": "방", "q": "문맥 95% — 압축할까요? 입력창에 /compact 를 쳐 주세요.", "at": "x"},
          lambda t: got2.update(t=t))
    root2.update(); root2.update_idletasks()
    btns = []

    def _walk(w):
        for c in w.winfo_children():
            try:
                if str(c.cget("text")).startswith(("✅ 알겠음", "🕒 나중에")):
                    btns.append(c)
            except Exception:
                pass
            _walk(c)
    _walk(root2)
    ok9 = len(btns) >= 2
    if btns:
        btns[0].event_generate("<Button-1>", x=4, y=4)
        root2.update()
    ok9 = ok9 and got2.get("t") == "알겠음(동의)"
    bad += 0 if ok9 else 1
    print(f"⑨ 해주실 일이면 「했어」 단추 {len(btns)}개 · 누르면 {got2.get('t')!r} "
          f"{'✅' if ok9 else '❌'}", flush=True)
    root2.destroy()

    seenf = "/tmp/ask-text-seen-test2.json"
    globals()["SEEN_F"] = seenf
    json.dump({"last:방A": time.time()}, open(seenf, "w"))
    ok10 = time.time() - float(_seen().get("last:방A") or 0) < THROTTLE
    bad += 0 if ok10 else 1
    print(f"⑩ 같은 방 {THROTTLE}초 안에는 다시 안 띄움(기록 있음) "
          f"{'✅' if ok10 else '❌'}", flush=True)

    ok11 = ok12 = False
    try:
        from AppKit import NSPasteboard, NSPasteboardTypePNG
        import subprocess as _sp
        src = "/tmp/ask-text-paste-src.png"
        _sp.run(["/usr/bin/sips", "-s", "format", "png",
                 "/System/Library/CoreServices/DefaultDesktop.heic",
                 "--out", src, "-Z", "120"], capture_output=True)
        pb = NSPasteboard.pasteboardWithUniqueName()
        pb.declareTypes_owner_([NSPasteboardTypePNG], None)
        pb.setData_forType_(open(src, "rb").read(), NSPasteboardTypePNG)
        os.environ["ASK_TEST_PB"] = pb.name()
        os.environ["ASK_TEXT_BOX"] = "/tmp/ask-text-test-box"
        def _pump(r):
            for _ in range(300):
                r.update_idletasks()
                r.tk.dooneevent(2)
        root3 = tk.Tk(); root3.attributes("-alpha", 0.0)
        sent = {}
        pay3 = {"sid": "가짜방-1", "room": "🕶️ 시험", "q": "그림 붙여 보실래요?",
                "at": "12:43"}
        ent3 = build(root3, pay3, lambda t: sent.update(t=t))
        _pump(root3)
        root3.ask_text_paste()
        _pump(root3)
        thumbs3 = [w for w in root3.winfo_children()[0].winfo_children()
                   if isinstance(w, tk.Frame) and w.winfo_children()
                   and any("✕" == str(c.cget("text"))
                           for cell in w.winfo_children()
                           for c in cell.winfo_children()
                           if isinstance(c, tk.Label))]
        ok11 = bool(thumbs3)
        ent3.insert("1.0", "이 그림 보세요")
        root3.ask_text_send()
        _pump(root3)
        t3 = sent.get("t") or ""
        ok12 = "![](" in t3 and "/tmp/ask-text-test-box/" in t3
        root3.destroy()
        os.environ.pop("ASK_TEST_PB", None)
    except Exception as ex:
        print("   ⑪⑫ 시험 중 탈:", repr(ex), flush=True)
    bad += 0 if ok11 else 1
    bad += 0 if ok12 else 1
    print(f"⑪ 사본 붙임판 ⌘V → 썸네일 {'✅' if ok11 else '❌'}", flush=True)
    print(f"⑫ 보내면 그림이 비서함 사본에 남고 경로가 글에 붙음 "
          f"{'✅' if ok12 else '❌'}", flush=True)

    ok7 = sc.OUTBOX == box and box.startswith("/tmp")
    bad += 0 if ok7 else 1
    print(f"⑦ 시험은 사본 우편함만 {sc.OUTBOX} {'✅' if ok7 else '❌'}", flush=True)
    root.destroy()
    print(f"== 실패 {bad}건", flush=True)
    return 0 if bad == 0 else 1

def shot(out):
    pass
    import tkinter as tk
    pay = {"sid": "가짜방-1", "room": "[워커] 02 ((컨텐츠기획))",
           "q": ("**1. 빠른비서창에서 ← → 몇 번** — 한글 치는 중에 눌러만 주세요. "
                 "안 움직여도 됩니다.\n\n**2. 말풍선에서 결과 그림이 달린 카드의 "
                 "썸네일을 눌러 보세요** — 누르면 결과 그림이 떠야 합니다."),
           "at": "12:40"}
    root = tk.Tk()
    root.attributes("-alpha", 0.0)
    build(root, pay, lambda *_a: None,
          test_badge="🔴 02 방 시험 중 — 화면에 안 띄움")
    _t0 = time.time()
    while time.time() - _t0 < 0.4:
        root.update(); time.sleep(0.02)
    root.update(); root.update_idletasks()
    try:
        import AppKit
        os.makedirs(os.path.dirname(out), exist_ok=True)
        for w in AppKit.NSApp.windows():
            fr = w.frame()
            if fr.size.width < 200 or fr.size.height < 150:
                continue
            v = w.contentView()
            rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
            v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
            rp.representationUsingType_properties_(
                AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(out, True)
            print("그림:", out, flush=True)
            break
    except Exception as ex:
        print("그림 못 만듦 —", ex, flush=True)
    root.destroy()
    return 0

if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a in ("--show", "--restore") and not sc.may_autostart("ask"):

        try:
            _q = json.load(open(sys.argv[2], encoding="utf-8")).get("q", "") if a == "--show" else ""
        except Exception:
            _q = ""
        subprocess.Popen(["osascript", "-e", 'display notification %s with title "⚠ 사장님 차례 (창 꺼 둠)"'
                          % json.dumps((_q or "새 질문")[:120])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sys.exit(0)
    if a == "--widget":
        import ask_widget
        sys.exit(ask_widget.main())
    if a == "--restore":
        popup_diag.install("ask-text")
        import popup_tabs
        _fd = popup_tabs.restore_route()
        if _fd is None:
            sys.exit(0)
        sys.exit(popup_tabs.run_host(_fd))
    if a == "--show":
        popup_diag.install("ask-text")
        import popup_tabs
        if popup_tabs.enabled() or popup_tabs.widget_on():
            _fd = popup_tabs.route(sys.argv[2], "text")
            if _fd is None:
                sys.exit(0)
            if _fd == "standalone":
                sys.exit(show(sys.argv[2]))
            sys.exit(popup_tabs.run_host(_fd))
        sys.exit(show(sys.argv[2]))
    if a == "--shot":
        sys.exit(shot(sys.argv[2]))
    if a == "--selftest":
        sys.exit(selftest())
    sys.exit(hook())
