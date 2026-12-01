"""สมุดทำนายเลข — Streamlit version.

Log in first; then see each theory's picks for the next draw, record every real result, and watch a
scoreboard that checks every theory against plain chance after each draw.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

import streamlit as st

import auth
import lotto_core as lc
from storage import StoreError, make_store

APP_DIR = Path(__file__).parent
st.set_page_config(page_title="สมุดทำนายเลข", layout="centered")

LIGHT = {"bg": "#ffffff", "ink": "#17181b", "mut": "#585c64", "rule": "#e1e2e6", "paper": "#f4f4f6", "band": "#e3e5ea",
         "red": "#c4122f", "redS": "#fde3e7", "onRed": "#ffffff", "mast": "#c4122f", "blue": "#1a4fd6", "blueS": "#e3eaff"}
DARK = {"bg": "#171614", "ink": "#edebe8", "mut": "#a8a49c", "rule": "#34312c", "paper": "#24221f", "band": "#34312c",
        "red": "#ff6474", "redS": "#4a1f28", "onRed": "#1a0a0d", "mast": "#5c1220", "blue": "#93b1ff", "blueS": "#1d2b4e"}
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600;700&family=IBM+Plex+Sans+Thai:wght@400;600&display=swap');
.stApp,.stApp button,.stApp input,.stApp textarea{font-family:'IBM Plex Sans Thai',system-ui,sans-serif}
[data-testid="stMainBlockContainer"]{padding-top:2.5rem}
.lt{color:var(--ink);font-size:16px;line-height:1.55;font-family:'IBM Plex Sans Thai',system-ui,sans-serif}
.lt .n,.lt-cell,.lt-chip,.lt-dg b,.lt-ptop b,.lt-led .nums{font-family:'Chakra Petch',ui-sans-serif,system-ui,sans-serif}
.lt-mast{background:var(--mast);color:#fff;border-radius:14px;padding:18px 18px 16px}
.lt-mast p{margin:0}.lt-over{font-weight:600}
.lt-big{font:700 clamp(32px,8vw,46px)/1.08 'Chakra Petch',sans-serif;margin:2px 0 8px!important}
.lt-due{margin-top:12px!important;background:#fff;color:#17181b;border-radius:10px;padding:8px 12px;font-weight:600}
.lt-fp{margin-top:18px}
.lt-digits{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.lt-dg{width:46px;text-align:center;border:1.5px solid rgba(255,255,255,.6);background:rgba(255,255,255,.14);border-radius:8px;padding:4px 0 2px}
.lt-dg b{display:block;font-size:24px;line-height:1.2}.lt-dg small{display:block;font-size:13px}
.lt-fpnote{font-size:14px}
.lt-board{display:grid;grid-template-columns:repeat(10,minmax(0,1fr));gap:3px;max-width:440px}
.lt-cell{aspect-ratio:1;display:grid;place-items:center;border-radius:5px;background:var(--paper);color:var(--mut);font-weight:600;font-size:14px}
.lt-cell.h1{background:var(--redS);color:var(--red)}.lt-cell.h2{background:var(--red);color:var(--onRed)}
.lt-cell.cold{background:var(--blueS);color:var(--blue)}.lt-cell.ring{box-shadow:inset 0 0 0 2px var(--ink)}
.lt-cell.ring.plain{background:var(--bg);color:var(--ink)}
.lt-legend{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:10px;font-size:14px;color:var(--mut)}
.lt-legend span{display:inline-flex;align-items:center;gap:6px}
.lt-sw{width:14px;height:14px;border-radius:3px;display:inline-block;flex:none}
.lt-sw.h2,.lt-sw.hot{background:var(--red)}.lt-sw.h1{background:var(--redS);box-shadow:inset 0 0 0 1px var(--red)}
.lt-sw.cold{background:var(--blue)}.lt-sw.ring{box-shadow:inset 0 0 0 2px var(--ink)}
.lt-item{padding:12px 0;border-top:1px solid var(--rule)}.lt-item:first-child{border-top:0;padding-top:0}
.lt-name{font-weight:600;font-size:17px}
.lt-small{font-size:14px;color:var(--mut);margin:2px 0 0}
.lt-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.lt-chip{display:inline-grid;place-items:center;min-width:44px;height:38px;padding:0 6px;border-radius:7px;border:1.5px solid var(--rule);font-weight:700;font-size:17px;background:var(--bg);color:var(--ink)}
.lt-chip.hot{color:var(--red);border-color:var(--red)}.lt-chip.cold{color:var(--blue);border-color:var(--blue)}.lt-chip.ring{border:2px solid var(--ink)}
.lt-ptop{display:flex;justify-content:space-between;gap:12px;align-items:baseline}.lt-ptop b{font-size:22px;white-space:nowrap}
.lt-pbar{position:relative;height:10px;border-radius:5px;background:var(--band);margin:10px 0 6px}
.lt-pbar i{position:absolute;left:0;top:0;bottom:0;border-radius:5px;background:var(--mut)}
.lt-pbar em{position:absolute;top:-5px;width:3px;height:20px;margin-left:-1.5px;background:var(--red);border-radius:2px}
.lt-honest{padding:12px 14px;border-left:3px solid var(--red);background:var(--paper)}
.lt-led .when{font-weight:600;margin-right:8px}.lt-led .nums{font-weight:700;font-size:17px;white-space:nowrap}
.lt-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.lt-tag{font-size:14px;padding:2px 10px;border-radius:999px;border:1px solid var(--rule);background:var(--bg);color:var(--ink)}
.lt-tag.hit{background:var(--ink);color:var(--bg);border-color:var(--ink)}.lt-tag.warn{border-color:var(--red);color:var(--red)}
.lt-old{color:var(--mut)}
.lt-axis{position:relative;height:20px;font-size:13px;color:var(--mut)}
.lt-axis span{position:absolute;transform:translateX(-50%);white-space:nowrap}.lt-axis span:first-child{transform:none}
.lt-row{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:4px 12px}
.lt-verdict{font-size:14px;font-weight:600;padding:1px 10px;border-radius:999px;border:1px solid var(--rule);white-space:nowrap}
.lt-verdict.good{background:var(--red);border-color:var(--red);color:var(--onRed)}
.lt-track{position:relative;height:24px;margin:8px 0 4px}
.lt-track:before{content:"";position:absolute;left:0;right:0;top:11px;height:2px;background:var(--rule)}
.lt-bandr{position:absolute;top:4px;height:16px;background:var(--band);border-radius:4px}
.lt-one{position:absolute;top:0;bottom:0;border-left:2px dashed var(--mut)}
.lt-dot{position:absolute;top:5px;width:14px;height:14px;margin-left:-7px;border-radius:50%;background:var(--ink);box-shadow:0 0 0 2px var(--bg)}
.lt-dot.sig{background:var(--red)}
.nw{white-space:nowrap}
.lt-combo{border:2px solid var(--ink);border-radius:14px;padding:16px 16px 14px;background:var(--bg);margin-bottom:8px}
.lt-ctitle{font:700 24px/1.3 'IBM Plex Sans Thai',system-ui,sans-serif;margin:0}
.lt-label{margin:14px 0 0;font-weight:600;font-size:14px;color:var(--mut)}
.lt-chip.combo{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.lt-cfirst{display:flex;gap:6px;margin:8px 0 4px}
.lt-cfirst b{display:grid;place-items:center;width:40px;height:44px;border-radius:8px;background:var(--ink);color:var(--bg);font:700 24px/1 'Chakra Petch',sans-serif}
.lt-layers{margin:14px 0 0;padding-left:1.3em;display:grid;gap:6px;font-size:15px}
.lt-layers li::marker{font-weight:700}
.lt-crec{margin-top:14px!important;padding-top:10px;border-top:1px solid var(--rule)}
.lt-cell{position:relative}
.lt-cell.combo:after{content:"";position:absolute;top:2px;right:2px;width:6px;height:6px;border-radius:50%;background:var(--ink);box-shadow:0 0 0 1.5px var(--bg)}
.lt-sw.combo{width:9px;height:9px;border-radius:50%;background:var(--ink);margin:0 2px}
"""


def theme_css() -> str:
    try:
        dark = st.context.theme.type == "dark"
    except Exception:
        dark = False
    pal = DARK if dark else LIGHT
    return "<style>.lt{" + ";".join(f"--{k}:{v}" for k, v in pal.items()) + "}" + CSS + "</style>"


def block(inner: str) -> None:
    st.html(f'<div class="lt">{inner}</div>')


def secrets_dict() -> dict:
    try:
        return st.secrets.to_dict()
    except Exception:          # no secrets file at all
        return {}


@st.cache_resource
def guard() -> auth.Guard:
    return auth.Guard()


@st.cache_resource
def get_store():
    return make_store(secrets_dict(), APP_DIR)


@st.cache_data(ttl=120, show_spinner=False)
def store_problem(_store, key: str) -> str:
    try:
        if hasattr(_store, "check"):
            _store.check()
        return ""
    except StoreError as e:
        return str(e)


@st.cache_data(ttl=30, show_spinner="กำลังโหลดผลที่บันทึกไว้…")
def load_entries(_store, key: str) -> list[dict]:
    return _store.load()


@st.cache_data(show_spinner=False)
def history() -> list[lc.Draw]:
    return lc.load_history(APP_DIR / "data" / "history.csv")


@st.cache_data(show_spinner=False, max_entries=16)
def evaluate(draws: tuple, base: int) -> lc.Evaluation:
    return lc.evaluate(list(draws), base)


# ---------- login ----------
def setup_page() -> None:
    block('<div class="lt-mast"><p class="lt-over">ตั้งค่าครั้งแรก</p><p class="lt-big">สร้างบัญชีผู้ใช้</p>'
          '<p>ยังไม่มีผู้ใช้ในระบบ จึงยังเปิดแอปไม่ได้ กรอกด้านล่างเพื่อสร้างข้อความสำหรับ Secrets</p></div>')
    with st.form("setup"):
        username = st.text_input("ชื่อผู้ใช้ (a-z 0-9 _ . - อย่างน้อย 3 ตัว)")
        name = st.text_input("ชื่อที่แสดง")
        role = st.selectbox("สิทธิ์", ["admin", "viewer"],
                            format_func=lambda r: "admin: บันทึกและลบผลได้" if r == "admin" else "viewer: ดูอย่างเดียว")
        pw = st.text_input("รหัสผ่าน (อย่างน้อย 8 ตัว)", type="password", autocomplete="new-password")
        pw2 = st.text_input("ยืนยันรหัสผ่าน", type="password", autocomplete="new-password")
        go = st.form_submit_button("สร้างข้อความสำหรับ Secrets", type="primary", width="stretch")
    if go:
        u = username.strip().lower()
        if not auth.USERNAME_RE.match(u):
            st.error("ชื่อผู้ใช้ต้องเป็น a-z 0-9 _ . - ยาว 3–32 ตัว")
        elif len(pw) < 8 or pw != pw2:
            st.error("รหัสผ่านสั้นเกินไปหรือไม่ตรงกัน")
        else:
            st.success("คัดลอกข้อความนี้ไปวางใน Settings → Secrets ของแอป แล้วกด Save")
            st.code(auth.secrets_snippet(u, (name.strip() or u).replace('"', "'"), role, pw), language="toml")
    st.caption("รหัสผ่านไม่ถูกเก็บที่ไหน ระบบแสดงเฉพาะค่า hash ที่ใช้ตรวจรหัส")


def login_gate(users: dict) -> dict:
    cur = st.session_state.get("auth_user")
    if cur and cur["username"] in users:        # a user removed from Secrets is logged out on the next click
        u = users[cur["username"]]
        return {"username": cur["username"], "name": u["name"], "role": u["role"]}
    st.session_state.pop("auth_user", None)
    block('<div class="lt-mast"><p class="lt-over">สมุดทำนายเลข</p><p class="lt-big">เข้าสู่ระบบ</p>'
          '<p>ทำนายงวดถัดไปจากผลจริง บันทึกผลทุกงวด และดูว่าทฤษฎีไหนแม่นกว่าการสุ่มจริงหรือไม่</p></div>')
    with st.form("login"):
        username = st.text_input("ชื่อผู้ใช้", autocomplete="username")
        password = st.text_input("รหัสผ่าน", type="password", autocomplete="current-password")
        go = st.form_submit_button("เข้าสู่ระบบ", type="primary", width="stretch")
    if go:
        user, msg = auth.check_login(users, guard(), username, password)
        if user:
            st.session_state["auth_user"] = user
            st.rerun()
        st.error(msg)
    st.stop()


# ---------- prediction ----------
def mast_html(draws: list[lc.Draw], ev: lc.Evaluation, now) -> str:
    last = draws[-1]
    nd = lc.next_draw(last.date)
    gap, announced = lc.draw_status(nd, now)
    when = (f"อีก {gap} วันออกรางวัล" if gap > 1 else "พรุ่งนี้ออกรางวัล" if gap == 1 else
            ("ออกรางวัลวันนี้" if announced else "ออกรางวัลวันนี้ ประกาศผลช่วงบ่าย") if gap == 0 else "ออกรางวัลไปแล้ว")
    due = ""
    if announced:
        due = ('<p class="lt-due">ประกาศผลแล้ว กรอกผลงวดวันนี้ที่แท็บ “บันทึกผล” เพื่อทำนายงวดต่อไป</p>' if gap == 0 else
               f'<p class="lt-due">งวด {lc.th_short(nd)} ออกรางวัลแล้ว แต่ยังไม่ได้กรอกผล — ไปที่แท็บ “บันทึกผล”</p>')
    digits = "".join(f'<div class="lt-dg"><b>{d}</b><small>{c}</small></div>' for d, c in ev.first)
    p = ev.pos
    return (f'<div class="lt-mast"><p class="lt-over">ทำนายงวดถัดไป</p><p class="lt-big">{lc.th_long(nd)}</p>'
            f'<p>{when} · คำนวณจากผลจริง {len(draws):,} งวด ล่าสุดงวด {lc.th_short(last.date)} '
            f'(<span class="n">{last.first} · {last.last2}</span>)</p>{due}'
            f'<div class="lt-fp"><p class="lt-over">รางวัลที่ 1 · เลขที่ออกบ่อยสุดของแต่ละหลัก</p>'
            f'<div class="lt-digits">{digits}</div>'
            f'<p class="lt-fpnote">เลขเล็ก = จำนวนครั้งที่ออกในหลักนั้น · ที่ผ่านมาทายถูก {p.hits:,} จาก {p.trials:,} หลัก '
            f'({lc.pct(p.hits / p.trials)}) สุ่มได้ 10%</p></div></div>')


def combo_html(ev: lc.Evaluation) -> str:
    t, s, pc, P = ev.thaksa, ev.scores[lc.COMBO], ev.pos_combo, lc.PLANET
    chips = "".join(f'<span class="lt-chip combo">{x}</span>' for x in ev.picks[lc.COMBO])
    digits = "".join(f"<b>{d}</b>" for d, _ in ev.combo_first)
    astro = (f"งวด {lc.th_short(ev.next_date)} ตรงกับวัน{P[t.day]} (ออกรางวัลตอนกลางวัน) ตามทักษา: "
             f"ดาวประจำวัน {t.day} ({P[t.day]}) · เดช {t.det} ({P[t.det]}) · ศรี {t.sri} ({P[t.sri]}) · "
             f"กาลกิณี {t.kali} ({P[t.kali]}) → เลขที่มี {t.sri} ได้ +2, มี {t.det} หรือ {t.day} ได้ +1, ตัดเลขที่มี {t.kali}")
    return ('<div class="lt-combo"><p class="lt-ctitle" role="heading" aria-level="3">สูตรผสม 4 ศาสตร์</p>'
            '<p class="lt-small">ฟิสิกส์ ความน่าจะเป็น แพทเทิร์น และโหราศาสตร์ไทย (ทักษา) รวมเป็นสูตรเดียว '
            'แล้วให้คะแนนแบบเดียวกับทฤษฎีอื่น</p>'
            f'<p class="lt-label">เลขท้าย 2 ตัว 10 ตัว</p><div class="lt-chips">{chips}</div>'
            f'<p class="lt-label">รางวัลที่ 1</p><div class="lt-cfirst">{digits}</div>'
            f'<p class="lt-small">แต่ละหลักใช้เลขที่ออกบ่อยสุดในหลักนั้น ยกเว้นเลขกาลกิณี {t.kali} (ใช้อันดับรองลงมาแทน)</p>'
            '<ol class="lt-layers">'
            '<li><b>ฟิสิกส์ + ความน่าจะเป็น:</b> ทุกเลขเริ่มที่ 1% เท่ากัน เพราะเครื่องคละลูกเต็มที่และข้อมูลไม่พบลูกไหนเอียง '
            'ชั้นถัดไปจึงทำได้แค่จัดลำดับ ไม่ได้เพิ่มโอกาส</li>'
            '<li><b>แพทเทิร์น:</b> ตัดเลขเบิ้ล (00, 11 … 99) เพราะ 90% ของงวดไม่ใช่เลขเบิ้ล</li>'
            f'<li><b>โหราศาสตร์ไทย:</b> {astro}</li>'
            '<li><b>สถิติ:</b> คะแนนเท่ากันให้เลขที่เคยออกบ่อยกว่ามาก่อน</li></ol>'
            f'<p class="lt-small lt-crec">ย้อนหลังทายเลขท้าย 2 ตัวถูก {s.hits:,} จาก {s.trials:,} งวด ({lc.pct(s.hits / s.trials)}) '
            f'และรางวัลที่ 1 ถูก {pc.hits:,} จาก {pc.trials:,} หลัก ({lc.pct(pc.hits / pc.trials)}) · การสุ่มได้ 10% ทั้งคู่ · '
            'ชุดนี้มีโอกาสถูก 10% เท่ากับเลข 10 ตัวใดก็ได้ แอปจึงนับคะแนนต่อทุกงวดในแท็บ “ความแม่น”</p></div>')


def board_html(ev: lc.Evaluation) -> str:
    P = ev.picks
    hot = {}
    for x in P[0] + P[1]:
        hot[x] = hot.get(x, 0) + 1
    cold, ring, combo = set(P[2]), {P[3][0], P[4][0], P[5][0]}, set(P[lc.COMBO])
    cells = []
    for s in lc.NUMS:
        cls = ["lt-cell", {2: "h2", 1: "h1"}.get(hot.get(s, 0), ""), "cold" if s in cold else "",
               "ring" if s in ring else "", "combo" if s in combo else ""]
        if s in ring and not hot.get(s) and s not in cold:
            cls.append("plain")
        cells.append(f'<span class="{" ".join(c for c in cls if c)}">{s}</span>')
    legend = ('<div class="lt-legend"><span><i class="lt-sw h2"></i>อยู่ในเลขร้อนทั้ง 2 แบบ</span>'
              '<span><i class="lt-sw h1"></i>เลขร้อนแบบเดียว</span><span><i class="lt-sw cold"></i>เลขที่หายนาน</span>'
              '<span><i class="lt-sw ring"></i>เลขซ้ำ / เลขกลับ / ท้ายรางวัลที่ 1</span>'
              '<span><i class="lt-sw combo"></i>สูตรผสม 4 ศาสตร์</span></div>')
    return f'<div class="lt-board" role="img" aria-label="แผงเลข 00 ถึง 99">{"".join(cells)}</div>{legend}'


def theories_html(ev: lc.Evaluation) -> str:
    out = []
    for j, t in enumerate(lc.THEORIES):
        if j == lc.COMBO:          # shown in its own card above the board
            continue
        s = ev.scores[j]
        hint = f" · {ev.hints[j]}" if ev.hints[j] else ""
        chips = "".join(f'<span class="lt-chip {t.mark}">{x}</span>' for x in ev.picks[j])
        out.append(f'<div class="lt-item"><div class="lt-name"><i class="lt-sw {t.mark}"></i> {t.name}</div>'
                   f'<p class="lt-small">ถูก {s.hits:,}/{s.trials:,} งวด · {lc.pct(s.hits / s.trials)} (สุ่มได้ {t.k}%)</p>'
                   f'<p class="lt-small">{t.desc}{hint}</p><div class="lt-chips">{chips}</div></div>')
    return "".join(out)


def patterns_html(ev: lc.Evaluation, n_all: int, n_app: int) -> str:
    out = []
    for p, (k, app) in zip(lc.PATTERNS, ev.patterns):
        extra = f" · ในแอป {app}/{n_app} งวด" if n_app else ""
        out.append(f'<div class="lt-item"><div class="lt-ptop"><span>{p.name}</span><b>{p.show}</b></div>'
                   f'<div class="lt-pbar"><i style="width:{p.p * 100:.2f}%"></i><em style="left:{k / n_all * 100:.2f}%"></em></div>'
                   f'<p class="lt-small">เกิดจริง {lc.pct(k / n_all)} ({k:,} จาก {n_all:,} งวด){extra}</p></div>')
    return "".join(out)


def predict_tab(draws, ev, rows, now, n_app) -> None:
    block(mast_html(draws, ev, now))
    block(combo_html(ev))
    st.subheader("เลขท้าย 2 ตัว")
    st.caption("แต่ละทฤษฎีเลือกเลขให้ พร้อมสถิติว่าที่ผ่านมาทายถูกกี่งวด")
    block(board_html(ev))
    block(theories_html(ev))
    with st.expander("คัดลอกเลขทั้งหมดไปส่งต่อ"):
        st.code(lc.copy_text(ev, lc.next_draw(draws[-1].date), lc.finding(rows)), language=None, wrap_lines=True)
    st.subheader("รูปแบบที่ออกบ่อยที่สุด")
    st.caption("ทายรูปแบบ ไม่ใช่ตัวเลข: ถูกบ่อยเพราะเลขแบบนี้มีจำนวนมาก ไม่ใช่เพราะการออกรางวัลเอียง · "
               "แถบ = ความน่าจะเป็นตามทฤษฎี ขีดแดง = ที่เกิดจริง")
    block(patterns_html(ev, len(draws), n_app))
    block('<div class="lt-honest">ทุกเลขมีโอกาสออกเท่ากัน: เลขท้าย 2 ตัวตัวละ 1 ใน 100 รางวัลที่ 1 ตัวละ 1 ในล้าน '
          'ทฤษฎีข้างบนไม่ได้เพิ่มโอกาส แอปจึงให้คะแนนทุกทฤษฎีทุกงวดว่าทายถูกบ่อยกว่าการสุ่มหรือไม่ (แท็บ “ความแม่น”)</div>')


# ---------- record ----------
def tags_html(ev: lc.Evaluation, i: int) -> str:
    x = ev.per_draw[i]
    if not x:
        return ""
    hit, right = x
    names = [f'<span class="lt-tag hit">✓ {t.name}</span>' for t, h in zip(lc.THEORIES, hit) if h]
    head = "".join(names) or '<span class="lt-tag">เลขท้าย 2 ตัว: ไม่มีทฤษฎีไหนถูก</span>'
    return f'{head}<span class="lt-tag">รางวัลที่ 1 ถูก {right} หลัก</span>'


def save(store, rec: dict, user: dict) -> None:
    try:
        store.upsert(rec, user["username"])
    except StoreError as e:
        st.error(str(e))
        return
    load_entries.clear()
    st.session_state["overlay"] = ("put", dict(rec))   # shown at once even if GitHub is a moment behind
    st.session_state["flash"] = ("saved", rec["date"])
    st.session_state["reset_form"] = True
    st.rerun()


def remove(store, rec: dict) -> None:
    try:
        store.delete(rec["date"])
    except StoreError as e:
        st.error(str(e))
        return
    load_entries.clear()
    st.session_state["overlay"] = ("del", rec["date"])
    st.session_state["undo"] = {k: rec[k] for k in ("date", "first", "last2")}
    st.session_state.pop("armed", None)
    st.rerun()


def apply_overlay(rows: list[dict]) -> list[dict]:
    """Make this session's last save or delete visible even before the store reflects it."""
    ov = st.session_state.get("overlay")
    if not ov:
        return rows
    kind, x = ov
    by_date = {r["date"]: r for r in rows}
    if kind == "put":
        cur = by_date.get(x["date"])
        if cur and (cur["first"], cur["last2"]) == (x["first"], x["last2"]):
            st.session_state.pop("overlay")
            return rows
        by_date[x["date"]] = x
    else:
        if x not in by_date:
            st.session_state.pop("overlay")
            return rows
        by_date.pop(x)
    return list(by_date.values())


def entry_form(store, user, hist, draws, entries) -> None:
    nd = lc.parse(lc.next_draw(draws[-1].date))
    if st.session_state.pop("reset_form", False):
        st.session_state.update(f_first="", f_last2="", f_date=nd)
    st.session_state.setdefault("f_date", nd)
    pending = st.session_state.get("pending")
    if pending and pending["date"] not in entries:
        st.session_state.pop("pending")
        pending = None
    if pending:
        old = entries[pending["date"]]
        st.warning(f"งวด {lc.th_short(pending['date'])} บันทึกไว้แล้วเป็น {old['first']} · {old['last2']} "
                   f"จะบันทึกทับเป็น {pending['first']} · {pending['last2']} ใช่ไหม")
        c1, c2 = st.columns(2)
        if c1.button("บันทึกทับ", type="primary", width="stretch"):
            st.session_state.pop("pending")
            save(store, pending, user)
        if c2.button("ยกเลิก", width="stretch"):
            st.session_state.pop("pending")
            st.rerun()
    with st.form("entry"):
        d = st.date_input("วันที่ออกรางวัล", key="f_date", min_value=lc.min_entry_date(hist), format="DD/MM/YYYY")
        first = st.text_input("รางวัลที่ 1", key="f_first", max_chars=6, placeholder="6 หลัก", autocomplete="off")
        last2 = st.text_input("เลขท้าย 2 ตัว", key="f_last2", max_chars=2, placeholder="2 หลัก", autocomplete="off")
        go = st.form_submit_button("บันทึกผล", type="primary", width="stretch")
    if d:
        st.caption(f"งวดวันที่ {lc.th_long(d.isoformat())}")
    if not go:
        return
    ds, f, l = (d.isoformat() if d else ""), lc.clean_digits(first), lc.clean_digits(last2)
    today = lc.now_bkk().date().isoformat()
    if not ds:
        st.error("เลือกวันที่ออกรางวัล")
    elif ds <= hist[-1].date:
        st.error(f"ผลถึงงวด {lc.th_short(hist[-1].date)} มีอยู่ในข้อมูลแล้ว")
    elif ds > today:
        st.error(f"งวด {lc.th_short(ds)} ยังไม่ออกรางวัล")
    elif len(f) != 6:
        st.error("รางวัลที่ 1 ต้องเป็นตัวเลข 6 หลัก")
    elif len(l) != 2:
        st.error("เลขท้าย 2 ตัวต้องเป็นตัวเลข 2 หลัก")
    else:
        rec, old = {"date": ds, "first": f, "last2": l}, entries.get(ds)
        if old and (old["first"], old["last2"]) == (f, l):
            st.info(f"ผลงวด {lc.th_short(ds)} บันทึกไว้แล้ว")
        elif old:
            st.session_state["pending"] = rec
            st.rerun()
        else:
            save(store, rec, user)


def ledger(store, user, can_write, hist, draws, ev, entries) -> None:
    st.subheader("สมุดผลรายงวด")
    st.caption("ทฤษฎีที่ทายถูกในแต่ละงวด")
    undo = st.session_state.get("undo")
    if undo and can_write:
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.caption(f"ลบผลงวด {lc.th_short(undo['date'])} แล้ว")
        if c2.button("เลิกทำ", key="undo_btn"):
            st.session_state.pop("undo")
            save(store, undo, user)
    base = len(hist)
    if len(draws) == base:
        st.caption(f"ยังไม่ได้บันทึกผลในแอป งวดแรกที่กรอกได้คือ {lc.th_short(lc.next_draw(hist[-1].date))}")
    armed = st.session_state.get("armed")
    for i in range(len(draws) - 1, base - 1, -1):
        d = draws[i]
        skipped = lc.days_between(draws[i - 1].date, d.date) > 19
        warn = '<span class="lt-tag warn">อาจมีงวดที่ยังไม่ได้กรอกก่อนหน้านี้</span>' if skipped else ""
        with st.container(border=True):
            block(f'<div class="lt-led"><span class="when">{lc.th_short(d.date)}</span>'
                  f'<span class="nums">{d.first} · {d.last2}</span><div class="lt-tags">{tags_html(ev, i)}{warn}</div></div>')
            if can_write:
                if armed == d.date:
                    c1, c2 = st.columns(2)
                    if c1.button("ลบเลย", key=f"del_{d.date}", type="primary", width="stretch"):
                        remove(store, entries[d.date])
                    if c2.button("ยกเลิก", key=f"keep_{d.date}", width="stretch"):
                        st.session_state.pop("armed", None)
                        st.rerun()
                elif st.button("ลบ", key=f"arm_{d.date}", type="tertiary"):
                    st.session_state["armed"] = d.date
                    st.rerun()
    old = "".join(f'<div class="lt-item lt-led lt-old"><span class="when">{lc.th_short(draws[i].date)}</span>'
                  f'<span class="nums">{draws[i].first} · {draws[i].last2}</span>'
                  f'<div class="lt-tags">{tags_html(ev, i)}</div></div>' for i in range(base - 1, base - 5, -1))
    st.caption("ผลก่อนหน้า (ข้อมูลตั้งต้น)")
    block(old)


def record_tab(store, user, problem, hist, draws, ev, entries) -> None:
    can_write = user["role"] == "admin" and not problem
    st.subheader("บันทึกผลที่ออกจริง")
    st.caption("กรอกหลังประกาศผล แอปจะให้คะแนนทุกทฤษฎีแล้วทำนายงวดต่อไปทันที")
    if user["role"] != "admin":
        st.info("บัญชีนี้ดูได้อย่างเดียว ผู้ดูแล (admin) เป็นคนบันทึกผล")
    elif problem:
        st.error(f"ตอนนี้บันทึกผลไม่ได้: {problem}")
    else:
        if store.kind == "local":
            st.warning("ยังไม่ได้ตั้งที่เก็บถาวร ผลจะเก็บเป็นไฟล์ในเครื่อง ซึ่งบน Streamlit Cloud จะหายเมื่อแอปรีสตาร์ท "
                       "(ดูวิธีตั้ง GitHub ใน README)")
        entry_form(store, user, hist, draws, entries)
    ledger(store, user, can_write, hist, draws, ev, entries)


# ---------- score ----------
def score_tab(rows: list[lc.ScoreRow], n_app: int) -> None:
    st.subheader(lc.finding(rows))
    app = f" (เป็นผลที่บันทึกในแอป {n_app} งวด)" if n_app else ""
    st.caption(f"ทดสอบทุกงวดตั้งแต่งวดที่ {lc.WARMUP + 1} รวม {rows[0].trials:,} งวด{app} · "
               "จุด = ทายถูกกี่เท่าของการสุ่ม แถบเทา = ช่วงที่การสุ่มล้วนๆ ทำได้")
    x = lambda v: min(v, 2.5) / 2.5 * 100
    out = ['<div class="lt-axis"><span style="left:0">0</span><span style="left:40%">เท่าสุ่ม</span>'
           '<span style="left:80%">2 เท่า</span></div>']
    for r in rows:
        lo, hi = x(r.lo / r.expected), x(r.hi / r.expected)
        app_line = (f"ในแอป: ถูก {r.app_hits} จาก {r.app_trials} {r.unit}" if r.app_trials
                    else "ในแอป: ยังไม่มีงวดที่บันทึก")
        out.append(f'<div class="lt-item"><div class="lt-row"><span class="lt-name">{r.name}</span>'
                   f'<span class="lt-verdict{" good" if r.better else ""}">{r.verdict}</span></div>'
                   f'<div class="lt-track"><span class="lt-bandr" style="left:{lo:.2f}%;width:{hi - lo:.2f}%"></span>'
                   f'<span class="lt-one" style="left:{x(1):.2f}%"></span>'
                   f'<span class="lt-dot{" sig" if r.better else ""}" style="left:{x(r.hits / r.expected):.2f}%"></span></div>'
                   f'<p class="lt-small">ถูก {r.hits:,} จาก {r.trials:,} {r.unit} · ถ้าสุ่มคาดว่า {r.expected:.1f} '
                   f'(ปกติ <span class="nw">{r.lo:,}–{r.hi:,}</span>) · โอกาสที่สุ่มแล้วได้เท่านี้หรือมากกว่า {lc.pct_p(r.p_better)}</p>'
                   f'<p class="lt-small">{app_line}</p></div>')
    block("".join(out))
    with st.expander("วิธีให้คะแนน"):
        st.markdown(
            "- ทุกงวดตั้งแต่งวดที่ 25 (ราว 1 ปีแรกใช้เป็นข้อมูลตั้งต้น) แอปทายโดยใช้เฉพาะผลก่อนหน้างวดนั้น แล้วนับว่าทายถูกหรือไม่ "
            "ผลที่กรอกเพิ่มถูกนับต่อด้วยวิธีเดียวกัน\n"
            "- ถ้าเป็นการสุ่มล้วนๆ ทฤษฎีที่เลือก 10 ตัวถูก 10% ของงวด ทฤษฎีที่เลือก 1 ตัวถูก 1% รางวัลที่ 1 รายหลักถูก 10% ของหลัก\n"
            "- แถบเทา = ช่วงที่การสุ่มล้วนๆ ให้ผล 95% ของครั้ง\n"
            "- “ดีกว่าสุ่ม” ต้องผ่านเกณฑ์ที่ปรับแบบ Holm เพราะทดสอบ 9 สูตรพร้อมกัน "
            "ถ้าไม่ปรับ ทฤษฎีที่บังเอิญดวงดีจะดูเก่งเกินจริง\n"
            "- ไม่มี “เลขร้อนจากทุกรางวัล” เพราะต้องใช้ผลรางวัลที่ 2–5 ทุกงวด ซึ่งแอปนี้ไม่ได้ให้กรอก")


# ---------- page ----------
def main() -> None:
    st.html(theme_css())
    secrets = secrets_dict()
    users = auth.load_users(secrets)
    if not users:
        setup_page()
        st.stop()
    user = login_gate(users)

    store = get_store()
    problem = store_problem(store, store.key)
    hist = history()
    try:
        rows = load_entries(store, store.key)
    except StoreError as e:
        st.error(f"โหลดผลที่บันทึกไว้ไม่ได้: {e}")
        rows, problem = [], problem or str(e)
    entries = {r["date"]: r for r in apply_overlay(rows) if lc.valid_record(r, hist[-1].date)}
    draws = lc.merge(hist, list(entries.values()))
    ev = evaluate(tuple(draws), len(hist))
    scores = lc.score_rows(ev)
    n_app = len(draws) - len(hist)

    with st.sidebar:
        st.markdown(f"**{escape(user['name'])}**  \n{'ผู้ดูแล (บันทึกผลได้)' if user['role'] == 'admin' else 'ดูอย่างเดียว'}")
        st.caption(f"ที่เก็บผล: {store.label}")
        if st.button("ออกจากระบบ", width="stretch"):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()

    flash = st.session_state.pop("flash", None)
    if flash and flash[0] == "saved":
        st.success(f"บันทึกงวด {lc.th_short(flash[1])} แล้ว · {lc.hit_summary(ev, draws, flash[1])} · "
                   f"ตอนนี้ทำนายงวด {lc.th_short(lc.next_draw(draws[-1].date))} ให้แล้วที่แท็บ “ทำนาย”")

    t1, t2, t3 = st.tabs(["ทำนาย", "บันทึกผล", "ความแม่น"], key="view")
    with t1:
        predict_tab(draws, ev, scores, lc.now_bkk(), n_app)
    with t2:
        record_tab(store, user, problem, hist, draws, ev, entries)
    with t3:
        score_tab(scores, n_app)
    st.divider()
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.caption(f"ข้อมูลตั้งต้น: ผลรางวัลย้อนหลัง {len(hist):,} งวด ({lc.th_short(hist[0].date)} – {lc.th_short(hist[-1].date)}) "
               "รวมกับผลที่บันทึกในแอป · แอปนี้ไม่เกี่ยวข้องกับสำนักงานสลากกินแบ่งรัฐบาล ตรวจผลกับประกาศทางการเสมอ")
    if c2.button("ออกจากระบบ", key="logout_foot", type="tertiary"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()


main()
