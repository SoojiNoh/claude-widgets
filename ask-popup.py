pass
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

try:
    import ime_guard as _ime_guard
    _ime_guard.install()
except Exception:
    pass
import popup_stack
import popup_links
import wrap_ask
import popup_comment
import popup_state
import pending_asks
import popup_history
import popup_reask
import popup_time
import popup_zoom
import popup_flow
import rich_text
import popup_detail
import popup_diag
import reask

INVIS = bool(os.environ.get("ASK_POPUP_INVISIBLE"))
PAYDIR = os.environ.get("ASK_POPUP_DIR") or "/tmp/claude-ask-popup"
F = "Apple SD Gothic Neo"

def room_name(sid):
    pass
    import glob
    for p in glob.glob(os.path.expanduser(
            "~/Library/Application Support/Claude/claude-code-sessions/*/*/*.json")):
        try:
            _raw = open(p, "rb").read()
            if str(sid).encode() not in _raw:
                continue
            s = json.loads(_raw)
            if s.get("cliSessionId") == sid:
                return s.get("title") or ""
        except Exception:
            pass
    for r in sc.session_registry():
        if r["sid"] == sid:
            return r.get("name") or ""
    return ""

NOT_ANSWERED = ("did not answer", "sent a message instead", "rejected",
                "interrupted", "cancell", "no answer")

def _tail_result(sid, tool_use_id):
    pass
    p = os.path.expanduser(
        f"~/.claude/projects/-Users-USER-Projects/{sid}.jsonl")
    try:
        with open(p, "rb") as f:
            f.seek(max(0, os.path.getsize(p) - 300_000))
            blob = f.read().decode("utf-8", "ignore")
    except Exception:
        return (False, False)
    for line in blob.splitlines():
        if tool_use_id in line and '"tool_result"' in line:
            low = line.lower()
            return (True, not any(k in low for k in NOT_ANSWERED))
    return (False, False)

def hook():
    pass
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    tn = data.get("tool_name") or ""
    if not sc.notify_allowed(data.get("session_id") or "", "ask"):
        return 0
    if tn.endswith("wrap_up"):
        if not sc.load_cfg().get("ask_popup", True):
            return 0
        wrap_ask.launch(data.get("session_id") or "", data.get("tool_input") or {},
                        data.get("tool_use_id") or "", data.get("transcript_path") or "")
        return 0
    if tn != "AskUserQuestion":
        return 0
    if not sc.load_cfg().get("ask_popup", True):
        return 0
    sid = data.get("session_id") or ""
    ti = data.get("tool_input") or {}
    qs = ti.get("questions") or []
    if not qs:
        return 0
    popup_state.reap(sid)
    live_old = [(p, y) for p, y in popup_state.notes(sid) if popup_state.is_alive(p, y)]
    os.makedirs(PAYDIR, exist_ok=True)
    pay = os.path.join(PAYDIR, f"{int(time.time() * 1000)}.json")
    ask_id = "pick:" + os.path.basename(pay)
    body = {"sid": sid, "room": room_name(sid), "ask_id": ask_id, "cwd": data.get("cwd") or "",
            "tool_use_id": data.get("tool_use_id") or "",
            "links": popup_links.extract(popup_links.turn_text(sid, data.get("transcript_path") or "")
                                         + "\n" + json.dumps(qs, ensure_ascii=False)),
            "questions": qs}
    with open(pay, "w", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False)
    pending_asks.add(ask_id, sid, room_name(sid),
                     " / ".join(str((q or {}).get("question") or "") for q in qs),
                     [str((o or {}).get("label") if isinstance(o, dict) else o)
                      for q in qs for o in ((q or {}).get("options") or [])],
                     kind="AskUserQuestion", pay=body, ptype="pick",
                     reask_next=reask.next_at() if reask.active() else None)
    popup_state.supersede(live_old, keep=pay)
    if os.environ.get("ASK_POPUP_NOSPAWN"):
        print(pay, flush=True)
        return 0
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "--show", pay],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return 0

def build(root, pay, on_pick, test_badge=""):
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
    tk.Label(head, text=f"🗳️ {pay.get('room') or '어떤 방'} 이 고르기를 묻습니다",
             font=(F, 12, "bold"), fg=TEXT, bg=BG, anchor="w",
             wraplength=600, justify="left").pack(side="left")
    x = tk.Label(head, text="✕", font=(F, 13, "bold"), fg=SUB, bg=BG,
                 cursor="pointinghand")
    x.bind("<Button-1>", lambda _e: on_pick(None, None))
    x.pack(side="right")

    try:
        popup_zoom.control(head, {"BG": BG, "SUB": SUB, "TEXT": TEXT}, F).pack(side="right", padx=(0, 10))
    except Exception as ex:
        print("[배율 단추 못 붙임]", ex, flush=True)
    try:
        import popup_term
        _qtext = "\n".join(str((q or {}).get("question") or "") for q in pay.get("questions") or [])
        import types as _types
        term_btn = _types.SimpleNamespace(term_key=popup_term.term_key(pay, head)) if popup_term.btn_on() else None
        if term_btn is not None:
            frow = popup_term.fence_row(wrap, pay, _qtext, F,
                                        {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB},
                                        note=lambda m: _gnote(m), term_btn=term_btn)
            if frow is not None:
                frow.pack(fill="x", pady=(0, 8))
    except Exception as ex:
        print("[터미널 단추 못 붙임]", ex, flush=True)
    if test_badge:
        tk.Label(wrap, text=test_badge, font=(F, 11, "bold"), fg="white",
                 bg="#E5484D").pack(fill="x", pady=(0, 8))

    try:
        popup_time.row(wrap, {"BG": BG, "SUB": SUB}, pay, pay.get("_note"), F)
    except Exception as ex:
        print("[시각 줄 못 붙임]", ex, flush=True)

    head_note = tk.Label(wrap, text="", font=(F, 11, "bold"), fg="white",
                         bg="#C8643F", anchor="w", padx=10, pady=5)
    head_note._after = head

    _RC = {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC}

    def _hint(msg):
        try:
            root.ask_hint.configure(text=msg)
        except Exception:
            pass
    if pay.get("recap"):
        rich_text.render(wrap, pay["recap"][:1200], _RC, font=F, size=11, wrap=460, bg=BG, fg=SUB,
                         notify=_hint, pad=0).pack(fill="x", pady=(0, 6))
    picked, rows = {}, []
    root.ask_picked = picked
    btns = []
    question_seen = set()
    for qi, q in enumerate(pay.get("questions") or []):
        _qb = rich_text.render(wrap, (q.get("question") or "")[:6000], _RC, pics=False, font=F, size=13, wrap=460, bg=BG,
                               notify=_hint, pad=0)
        _qb.pack(fill="x", pady=(6, 2))
        if qi == 0:
            try:
                import popup_detail as _pd
                root.ask_summary = _pd.attach_summary(wrap, _qb, pay, {"BG": BG, "SUB": SUB, "TEXT": TEXT, "ACC": ACC})
            except Exception as ex:
                print("[요약 펼침 못 붙임]", ex, flush=True)
        popup_comment.question_images(wrap, q.get("question") or "", pay if qi == 0 else {}, BG, question_seen)
        if q.get("header"):
            tk.Label(wrap, text=q["header"], font=(F, 10), fg=SUB, bg=BG,
                     anchor="w").pack(fill="x", pady=(0, 6))
        if qi == 0:
            try:
                popup_detail.attach(wrap, pay, _RC, notify=_hint).pack(fill="x", pady=(0, 6))
            except Exception as ex:
                print("[자세히 못 붙임]", ex, flush=True)
        for oi, o in enumerate(q.get("options") or []):
            lab = o.get("label") if isinstance(o, dict) else str(o)
            desc = o.get("description", "") if isinstance(o, dict) else ""
            b = tk.Frame(wrap, bg=CARD, cursor="pointinghand",
                         highlightthickness=1, highlightbackground="#3B434C")
            b.pack(fill="x", pady=3)
            tk.Label(b, text=f"{oi + 1}. {lab}", font=(F, 12, "bold"), fg=TEXT,
                     bg=CARD, anchor="w", cursor="pointinghand").pack(
                         fill="x", padx=12, pady=(7, 0))
            if desc:
                tk.Label(b, text=desc[:90], font=(F, 10), fg=SUB, bg=CARD,
                         anchor="w", wraplength=440, justify="left",
                         cursor="pointinghand").pack(fill="x", padx=12,
                                                     pady=(0, 7))
            else:
                tk.Frame(b, bg=CARD, height=6).pack()
            def choose(qq, ll, box):
                picked[qq] = ll
                for other, qn in rows:
                    if qn == qq:
                        other.configure(bg=CARD)
                        for c in other.winfo_children():
                            c.configure(bg=CARD)
                box.configure(bg=ACC)
                for c in box.winfo_children():
                    c.configure(bg=ACC)
                send_btn.configure(
                    text=f"보내기 ({len(picked)}/{len(pay.get('questions') or [])})")
            for w in (b, *b.winfo_children()):
                w.bind("<Button-1>",
                       lambda _e, qq=qi, ll=lab, bb=b: choose(qq, ll, bb))
                w.bind("<Enter>", lambda _e, bb=b, qq=qi, ll=lab: None
                       if picked.get(qq) == ll else
                       (bb.configure(bg="#3A4049"),
                        [c.configure(bg="#3A4049") for c in bb.winfo_children()]))
                w.bind("<Leave>", lambda _e, bb=b, qq=qi, ll=lab: None
                       if picked.get(qq) == ll else
                       (bb.configure(bg=CARD),
                        [c.configure(bg=CARD) for c in bb.winfo_children()]))
            btns.append(b)
            rows.append((b, qi))

    qdec = {"box": None}
    qr = tk.Frame(wrap, bg=BG)
    qr.pack(fill="x", pady=(10, 2))

    def _qextra():
        try:
            return (" — " + cm.compose(hint)) if cm.has() else ""
        except Exception:
            return ""

    def _qsend(word):
        on_pick(0, "", "__Q__" + word + _qextra())

    def _decline():
        if qdec["box"] is not None and qdec["box"].winfo_exists():
            qdec["box"].destroy()
            qdec["box"] = None
            return
        try:
            import importlib.util as _iu
            _sp = _iu.spec_from_file_location("ask_text_popup_r", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ask-text-popup.py"))
            _atp = sys.modules.get("ask_text_popup_r")
            if _atp is None:
                _atp = _iu.module_from_spec(_sp); _sp.loader.exec_module(_atp); sys.modules["ask_text_popup_r"] = _atp
            reasons = list(_atp.DECLINE_REASONS)
        except Exception:
            _atp, reasons = None, ["너무 방향이 엇나가고 있음", "급하지 않음", "별로 안중요"]
        box = tk.Frame(wrap, bg=CARD, highlightthickness=1, highlightbackground="#3B434C")
        box.pack(fill="x", pady=(0, 8), after=qr)
        qdec["box"] = box
        tk.Label(box, text="🧠 비서가 이 태스크를 기억하고 있겠습니다 — 안 하는 이유 (여러 개 고를 수 있음)", font=(F, 11, "bold"),
                 fg=TEXT, bg=CARD, anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        on = {}
        for why in reasons:
            on[why] = False
            lb = tk.Label(box, text="⬜  " + why, font=(F, 12), fg=TEXT, bg=CARD, anchor="w", cursor="pointinghand")
            lb.pack(fill="x", padx=16, pady=1)

            def tog(_e=None, why=why, lb=lb):
                on[why] = not on[why]
                lb.configure(text=("✅  " if on[why] else "⬜  ") + why, fg=("#7FB2FF" if on[why] else TEXT))
            lb.bind("<Button-1>", tog)

        def go(_e=None):
            rs = [w for w in reasons if on[w]]
            if _atp is not None:
                try:
                    _atp.remember_declined(pay, rs, "", kind="decline")
                except Exception:
                    pass
            _qsend("안 할래" + (" — 이유: " + ", ".join(rs) if rs else ""))
            return "break"
        brow = tk.Frame(box, bg=CARD)
        brow.pack(fill="x", padx=12, pady=(4, 10))
        sb = tk.Label(brow, text="보내기", font=(F, 12, "bold"), fg="white", bg="#4A5159", padx=16, pady=5, cursor="pointinghand")
        sb.bind("<Button-1>", go)
        sb.pack(side="left")
        cb = tk.Label(brow, text="취소", font=(F, 11), fg=SUB, bg=CARD, padx=10, pady=5, cursor="pointinghand")
        cb.bind("<Button-1>", lambda _e: _decline())
        cb.pack(side="left", padx=(6, 0))
        box.send = go
        root.ask_decline_box = box

    for lab, act in (("✔ 완료", lambda: _qsend("완료")), ("✅ 알겠음(동의)", lambda: _qsend("알겠음(동의)")),
                     ("⏳ 하고있어", lambda: _qsend("하고있어")), ("🕒 나중에", lambda: later()),
                     ("🙅 안 할래", _decline), ("👌 이미 대답함", lambda: on_pick(0, "", "__ALREADY__"))):
        qb = tk.Label(qr, text=lab, font=(F, 12, "bold"), fg="white",
                      bg=("#2563EB" if "완료" in lab else "#1E8E3E" if "알겠음" in lab else "#4A5159"),
                      padx=14, pady=6, cursor="pointinghand")
        qb.bind("<Button-1>", lambda _e, a=act: (a(), "break")[1])
        qb.pack(side="left", padx=(0, 8))
    root.ask_quick_row = qr
    try:
        popup_flow.flow(qr)
    except Exception:
        pass
    try:
        import importlib.util as _iu2
        _atp2 = sys.modules.get("ask_text_popup_r")
        if _atp2 is None:
            _sp2 = _iu2.spec_from_file_location("ask_text_popup_r", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ask-text-popup.py"))
            _atp2 = _iu2.module_from_spec(_sp2); _sp2.loader.exec_module(_atp2); sys.modules["ask_text_popup_r"] = _atp2
        _atp2.fav_row(wrap, lambda t: _qsend(t), {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB}, F).pack(fill="x", pady=(0, 6), after=qr)
    except Exception as ex:
        print("[즐겨찾는 대답 줄 못 붙임]", ex, flush=True)

    def _note(msg):
        try:
            root.ask_hint.configure(text=msg)
        except Exception:
            pass
    lrow = popup_links.row(wrap, [tuple(x) for x in (pay.get("links") or [])],
                           F, BG, note=_note, sub=SUB,
                           pb_name=os.environ.get("ASK_TEST_PB") or None)
    if lrow is not None:
        lrow.pack(fill="x", pady=(10, 0))
    dockp = getattr(root, "dock_frame", None)
    fbox = tk.Frame(dockp, bg=BG) if dockp is not None else wrap
    foot = tk.Frame(fbox, bg=BG)
    foot.pack(fill="x", pady=(12 if dockp is None else 6, 0))
    hint = tk.Label(foot, text="고르고 「보내기」", font=(F, 10), fg=SUB,
                    bg=BG, anchor="w", wraplength=470, justify="left")
    hint.pack(side="left")
    root.ask_hint = hint
    root.ask_links = lrow
    send_btn = tk.Label(foot, text="보내기", font=(F, 12, "bold"), fg="white",
                        bg=ACC, padx=16, pady=6, cursor="pointinghand")
    send_btn.pack(side="right")
    tools = None
    if dockp is not None:
        _hint0 = popup_flow.quiet_hint(hint, also=("보기를 고르고 「보내기」(⌘Enter) · 코멘트만 보내도 됩니다",), side="left")
        tools = tk.Frame(foot, bg=BG)
        tools.pack(side="right", padx=(0, 8))
        try:
            import ui_chip
            ui_chip.tip(send_btn, "보기를 고르고 「보내기」(⌘Enter) · 코멘트만 보내도 됩니다")
        except Exception:
            pass
        try:
            root.ask_later = popup_reask.later_row(foot, {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC}, lambda: later(), F)
            root.ask_later.pack(side="left")
            import popup_detail as _pdt
            _prev = root.ask_later
            for _fl in _pdt.footer_links(foot, pay, {"BG": BG, "TEXT": TEXT}, F):
                _fl.pack_configure(side="left", after=_prev)
                _prev = _fl
        except Exception as ex:
            print("[나중에 줄 못 붙임]", ex, flush=True)

    cm = popup_comment.attach(root, fbox, pay.get("sid") or "", hint, foot, send_btn,
                              {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC},
                              room=pay.get("room") or "",
                              draft_key=popup_history.draft_key("ask-pick", pay.get("sid"), ((pay.get("questions") or [{}])[0] or {}).get("question")),
                              compact=dockp is not None,
                              head_before=getattr(root, "ask_later", None) if dockp is not None else None, tools=tools)
    root.ask_comment = cm
    hint.configure(text="보기를 고르고 「보내기」(⌘Enter) · 코멘트만 보내도 됩니다")
    try:
        import popup_term
        _tb = popup_term.button(tools if tools is not None else foot, pay, F, {"BG": BG, "CARD": CARD, "TEXT": TEXT},
                                note=lambda m: hint.configure(text=m), compact=True)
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
    popup_flow.flow(foot)

    def later():
        pass
        if getattr(root, "ask_reask", None) is not None:
            root.ask_reask.once = True
        mins = reask.get()[1]
        hint.configure(text=(f"답이 없어 닫습니다 — {mins}분 뒤 다시 묻습니다" if mins
                             else "답이 없어 닫습니다 — 「📭 닫은 질문」 에서 다시 열 수 있습니다"), fg=ACC)
        root.after(800, lambda: on_pick(None, None))
    try:
        if dockp is not None:
            raise StopIteration
        lrow2 = tk.Frame(fbox, bg=BG)
        lrow2.pack(fill="x", pady=(6, 0))
        root.ask_later = popup_reask.later_row(lrow2, {"BG": BG, "CARD": CARD, "TEXT": TEXT, "SUB": SUB, "ACC": ACC}, later, F)
        root.ask_later.pack(side="left")
        import popup_detail as _pdt
        _pdt.footer_links(lrow2, pay, {"BG": BG, "TEXT": TEXT}, F)
        popup_flow.flow(lrow2)
    except StopIteration:
        pass
    except Exception as ex:
        print("[나중에 줄 못 붙임]", ex, flush=True)
    if dockp is not None:
        root.ask_foot = fbox
        try:
            root._host.show_foot(root)
        except Exception:
            pass

    def do_send(_e=None):
        if qdec["box"] is not None and qdec["box"].winfo_exists() and not picked:
            return qdec["box"].send()
        if not picked and not cm.has():
            return "break"
        extra = cm.compose(hint) if cm.has() else ""
        if not picked:
            on_pick(0, "", extra)
            return "break"
        on_pick(0, pick_line(pay, picked), extra)
        return "break"
    send_btn.bind("<Button-1>", do_send)
    sc.bind_send(root, do_send)
    root.ask_head_note = head_note
    return btns

def pick_line(pay, picked):
    pass
    qs = pay.get("questions") or []
    line = " · ".join(
        f"{(qs[i].get('header') or qs[i].get('question') or '')[:18]}: {v}"
        for i, v in sorted(picked.items()))
    if (pay.get("wrap") or (len(qs) == 1 and not (qs[0].get("header") or "").strip())) \
            and len(picked) == 1:
        line = next(iter(picked.values()))
    return line

def send_pick(pay, label, extra=""):
    pass
    sid = pay.get("sid") or ""
    popup_diag.log("send_press", ask_id=pay.get("ask_id"), label=(label or "")[:30], chars=len(extra or ""))
    qs = (pay.get("questions") or [{}])
    tail = wrap_ask.tail_of((qs[0] or {}).get("question"))
    if label and pay.get("wrap"):
        base = wrap_ask.message_for(pay, label).split("\n(물음:")[0]
        text = base + (f"\n코멘트: {extra}" if extra else "") + tail
    elif label:
        text = (f"🗳️ 알림창에서 고르셨습니다: {label}"
                + (f" — 코멘트: {extra}" if extra else "") + tail)
    elif (extra or "").startswith("__Q__"):
        extra = extra[5:]
        text = f"🗣️ 알림창에서 답하셨습니다: {extra}" + tail
    else:
        text = f"🗣️ 알림창에서 답하셨습니다(기타): {extra}" + tail
    jr = popup_diag.journal_begin(sid, text, pay.get("room") or "", pay.get("ask_id") or "")
    try:
        sc.outbox_add(sid, text, title=pay.get("room") or "")
    except Exception as ex:
        popup_diag.journal_done(jr)
        popup_diag.log("send_failed", ask_id=pay.get("ask_id"), err=str(ex)[:200])
        return False, str(ex), extra
    popup_diag.journal_done(jr)
    popup_diag.log("send_ok", ask_id=pay.get("ask_id"), to=sid[:8], room=pay.get("room"))
    try:
        popup_history.record(sid, pay.get("room") or "", text, "pick")
        popup_history.clear_after_send(popup_history.draft_key("ask-pick", sid, ((pay.get("questions") or [{}])[0] or {}).get("question")))
        if pay.get("ask_id"):
            pending_asks.mark(pay["ask_id"], "답함", "팝업", answer=(str(label or "") + (f" — 코멘트: {extra}" if extra else "")) or text)
    except Exception as ex:
        popup_diag.log("send_bookkeeping_failed", err=str(ex)[:200])
        print("보낸 뒤 기록 실패:", ex, file=sys.stderr, flush=True)
    return True, "", extra

def show(path, host=None):
    import tkinter as tk
    pay = json.load(open(path, encoding="utf-8"))
    sid, tuid = pay.get("sid") or "", pay.get("tool_use_id") or ""
    if host is None:
        popup_zoom.install()
        root = tk.Tk()
        root.title("고르기")
        zlive = popup_zoom.Live(root, min_w=0)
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
        root = host.new_tab(path, pay, "pick")
        zlive = type("_Z", (), {"start": lambda s: None})()
    done = {"v": False}
    undoing = {"v": False}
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
            return len(root.ask_comment.text()) + len(getattr(root, "ask_picked", {}) or {})
        except Exception:
            return 0

    def _attended():
        return _chars() > 0 or (time.time() - touch["t"]) < HOLD

    def real_close(why="?"):
        pass
        if done["v"]:
            return
        done["v"] = True
        popup_diag.closed(why, pay.get("ask_id") or os.path.basename(path), _chars(), kind="pick")
        try:
            os.remove(path)
        except OSError:
            pass
        try:
            d = getattr(getattr(root, "ask_comment", None), "dictation", None)
            if d is not None and d.label:
                d.stop(commit=False)
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass

    def finish(_qi, label, extra=""):
        if done["v"] or undoing["v"]:
            return
        if extra == "__ALREADY__":
            try:
                if pay.get("ask_id"):
                    pending_asks.mark(pay["ask_id"], "답함", "사장님: 이미 대답함")
            except Exception as ex:
                print("이미 대답함 기록 실패:", ex, flush=True)
            real_close("이미대답함 단추")
            return
        if label or extra:
            ok, err, extra = send_pick(pay, label, extra)
            if not ok:
                try:
                    root.ask_hint.configure(text=f"⚠️ 보내지 못했습니다 — 고른 것과 글은 그대로 있습니다 ({err[:60]}). 다시 보내 주세요", fg="#E5484D")
                except Exception:
                    pass
                return
            if host is not None:
                try:
                    host.note_sent(pay.get("room") or "")
                except Exception:
                    pass
            if pay.get("ask_id"):
                pending_asks.mark(pay["ask_id"], "답함", "팝업", answer=(str(label or "") + (f" — 코멘트: {extra}" if extra else "")) or "답함")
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
        except Exception:
            pass

    def _say(msg):
        if popup_busy.defer_if_typing(root, 'held-banner', lambda: _say(msg)):
            return
        try:
            root.ask_hint.configure(text=msg, fg="#D97757")
        except Exception:
            pass

    class _H:
        is_done = staticmethod(lambda: done["v"])
        undoing = staticmethod(lambda: undoing["v"])
        close = staticmethod(lambda why="외부답": real_close(why))
        attended = staticmethod(_attended)
        say = staticmethod(_say)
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
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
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

    note = {"shown": False}

    def watch(n=0):
        if done["v"]:
            return
        if not os.path.exists(path):
            if auto_close("쪽지 사라짐(새 질문·죽은쪽지 정리)", "🔄 같은 방이 새 질문을 올렸습니다 — 보시던 이 창은 닫지 않았어요. 필요 없으면 ✕"):
                return
        else:
            if pay.get("wrap"):
                got, real = (wrap_ask.user_replied_since(
                    wrap_ask.tr_path(sid, pay.get("transcript") or ""),
                    pay.get("start_size") or 0, ask=wrap_ask.ask_text(pay)), True)
            else:
                got, real = _tail_result(sid, tuid)
            if n % 2 == 0 and pay.get("ask_id") and pending_asks.state_of(pay["ask_id"]) in ("답함", "대체됨"):

                if auto_close("다른 창에서 먼저 답함", "👌 말풍선에서 이미 답하셨습니다 — 보시던 이 창은 닫지 않았어요. 필요 없으면 ✕"):
                    return
            if got and real:
                if pay.get("ask_id"):
                    pending_asks.mark(pay["ask_id"], "답함", "앱")
                if auto_close("앱에서 먼저 답함", "👌 앱에서 이미 답하셨습니다 — 보시던 이 창은 닫지 않았어요. 필요 없으면 ✕"):
                    return
            elif got and not real and not note["shown"]:
                note["shown"] = True
                def show_note():
                    if popup_busy.defer_if_typing(root, "head-note", show_note):
                        return
                    try:
                        head_note = root.ask_head_note
                        head_note.configure(
                            text="앱 질문은 닫혔어요 — 여기서 고르시면 그 방으로 바로 갑니다")
                        head_note.pack(fill="x", pady=(0, 8), after=head_note._after)
                    except Exception:
                        pass
                show_note()
            if n > 1800 and not reask.active() and not rctl.once and not (got and real):
                if auto_close("30분 지남", "⏳ 30분이 지났지만 보시던 창이라 닫지 않았어요"):
                    return
        root.after(1000, lambda: watch(n + 1))
    root.after(1500, watch)
    if host is None:
        root.mainloop()
    return 0

def selftest():
    pass
    import tkinter as tk
    box = "/tmp/ask-popup-test-outbox.json"
    os.environ["CLAUDE_HOOKS_OUTBOX"] = box
    os.environ["CLAUDE_HOOKS_TEST"] = "1"
    json.dump({}, open(box, "w"))
    import importlib
    importlib.reload(sc)
    bad = 0
    pay = {"sid": "가짜방-1", "room": "🕶️ 메타 레이밴 직구", "tool_use_id": "toolu_x",
           "questions": [{"question": "안심보장100(약 3.6만 원)에 가입할까요?",
                          "header": "보증",
                          "options": [{"label": "가입", "description": "3.6만 원"},
                                      {"label": "안 함", "description": "그대로 산다"}]}]}
    got = {}
    root = tk.Tk()
    root.attributes("-alpha", 0.0)
    btns = build(root, pay, lambda qi, lab, extra="": got.update(qi=qi, lab=lab, extra=extra))
    root.update(); root.update_idletasks()
    ok1 = len(btns) == 2
    bad += 0 if ok1 else 1
    print(f"① 보기 단추 {len(btns)}개 (2 이어야) {'✅' if ok1 else '❌'}", flush=True)

    texts = []

    def walk(w):
        for c in w.winfo_children():
            try:
                texts.append(c.cget("text"))
            except Exception:
                pass
            try:
                if c.winfo_class() == "Text":
                    texts.append(c.get("1.0", "end-1c"))
            except Exception:
                pass
            walk(c)
    walk(root)
    ok2 = any("메타 레이밴" in str(t) for t in texts) and \
        any("안심보장100" in str(t) for t in texts) and \
        any("✕" == str(t) for t in texts)
    bad += 0 if ok2 else 1
    print(f"② 방 이름·질문·✕ 다 있나 {'✅' if ok2 else '❌'}", flush=True)

    btns[0].winfo_children()[0].event_generate("<Button-1>", x=5, y=5)
    root.update()
    ok3a = got.get("lab") is None
    send = []

    def _find(w):
        for c in w.winfo_children():
            try:
                if str(c.cget("text")).startswith("보내기"):
                    send.append(c)
            except Exception:
                pass
            _find(c)
    _find(root)
    ok3b = bool(send) and "1/1" in str(send[0].cget("text"))
    if send:
        send[0].event_generate("<Button-1>", x=5, y=5)
        root.update()
    ok3 = ok3a and ok3b and "가입" in str(got.get("lab"))
    bad += 0 if ok3 else 1
    print(f"③ 고르고 「보내기」 → {str(got.get('lab'))[:40]!r} "
          f"(고르기만으론 안 감 {ok3a} · 단추 {ok3b}) {'✅' if ok3 else '❌'}",
          flush=True)

    import tempfile
    tmpj = os.path.join(tempfile.gettempdir(), "ask-popup-test.jsonl")
    os.makedirs(os.path.expanduser(
        "~/.claude/projects/-Users-USER-Projects"), exist_ok=True)
    jp = os.path.expanduser(
        "~/.claude/projects/-Users-USER-Projects/가짜시험방.jsonl")
    with open(jp, "w", encoding="utf-8") as f:
        f.write('{"type":"user","content":[{"type":"tool_result",'
                '"tool_use_id":"toolu_A","content":"The user did not answer '
                'the questions."}]}\n')
        f.write('{"type":"user","content":[{"type":"tool_result",'
                '"tool_use_id":"toolu_B","content":"보증: 가입"}]}\n')
    gotA = _tail_result("가짜시험방", "toolu_A")
    gotB = _tail_result("가짜시험방", "toolu_B")
    ok3c = gotA == (True, False) and gotB == (True, True)
    bad += 0 if ok3c else 1
    print(f"③-2 「did not answer」{gotA} → 안 닫음 · 진짜 답{gotB} → 닫음 "
          f"{'✅' if ok3c else '❌'}", flush=True)
    os.remove(jp)

    sc.outbox_add(pay["sid"], f"🗳️ 알림창에서 고르셨습니다: {got.get('lab')}")
    left = json.load(open(box, encoding="utf-8"))
    ok4 = any("가입" in r["text"] for r in left.get(pay["sid"], []))
    bad += 0 if ok4 else 1
    print(f"④ 그 방 우편함에 들어감 {left.get(pay['sid'], [])[:1]} "
          f"{'✅' if ok4 else '❌'}", flush=True)

    ok5 = sc.OUTBOX == box and box.startswith("/tmp")
    bad += 0 if ok5 else 1
    print(f"⑤ 시험은 사본 우편함만 {sc.OUTBOX} {'✅' if ok5 else '❌'}", flush=True)
    root.destroy()
    print(f"== 실패 {bad}건", flush=True)
    return 0 if bad == 0 else 1

def shot(out):
    pass
    import tkinter as tk
    pay = {"sid": "가짜방-1", "room": "((맥)) 🧐 비서 역할 세션 관리",
           "tool_use_id": "t",
           "questions": [
               {"question": "어느 요금제로 갈까요?", "header": "요금제",
                "options": [{"label": "Max 5x", "description": "가장 넉넉"},
                            {"label": "Pro", "description": "지금 쓰는 것"},
                            {"label": "Team", "description": "여러 명"}]},
               {"question": "몇 개월로 끊을까요?", "header": "기간",
                "options": [{"label": "6개월", "description": ""},
                            {"label": "4개월", "description": ""},
                            {"label": "1년", "description": "제일 쌈"}]},
               {"question": "구매 방식은?", "header": "구매",
                "options": [{"label": "S2B 대행", "description": ""},
                            {"label": "공식 학교카드", "description": ""}]}]}
    root = tk.Tk()
    root.attributes("-alpha", 0.0)
    build(root, pay, lambda *_a: None, test_badge="🔴 02 방 시험 중 — 화면에 안 띄움")
    for w in root.winfo_children()[0].winfo_children():
        try:
            if str(w.cget("bg")) == "#C8643F":
                w.configure(text="앱 질문은 닫혔어요 — 여기서 고르시면 "
                                 "그 방으로 바로 갑니다")
                w.pack(fill="x", pady=(0, 8), after=w._after)
                break
        except Exception:
            pass
    _t0 = time.time()
    while time.time() - _t0 < 0.4:
        root.update(); time.sleep(0.02)
    root.update(); root.update_idletasks()
    try:
        import AppKit
        os.makedirs(os.path.dirname(out), exist_ok=True)
        rep = None
        for w in AppKit.NSApp.windows():
            fr = w.frame()
            if fr.size.width < 160 or fr.size.height < 120:
                continue
            v = w.contentView()
            rp = v.bitmapImageRepForCachingDisplayInRect_(v.bounds())
            v.cacheDisplayInRect_toBitmapImageRep_(v.bounds(), rp)
            rep = rp
            break
        if rep is not None:
            rep.representationUsingType_properties_(
                AppKit.NSBitmapImageFileTypePNG, None
            ).writeToFile_atomically_(out, True)
            print("그림:", out, flush=True)
        else:
            print("그림 못 만듦 — 창을 못 찾음", flush=True)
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
    if a == "--show":
        popup_diag.install("ask-pick")
        import popup_tabs
        if popup_tabs.enabled() or popup_tabs.widget_on():
            _fd = popup_tabs.route(sys.argv[2], "pick")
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
