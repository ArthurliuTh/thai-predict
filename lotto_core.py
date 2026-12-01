"""Theories, walk-forward scoring and chance bands for the lottery notebook.

Every draw from the 25th on is predicted from earlier draws only and then scored, with the same
rules and tie-breaks as the original analysis. Pure Python with no Streamlit, so it can be tested alone.
"""
from __future__ import annotations

import csv
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

WARMUP = 24            # about a year of draws is seen before any pick is scored
BKK = ZoneInfo("Asia/Bangkok")
RESULTS_HOUR = 16      # results are out by about 4 pm on draw day
NUMS = [f"{i:02d}" for i in range(100)]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
MONTHS = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
          "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"]
MON = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


@dataclass(frozen=True)
class Draw:
    date: str    # YYYY-MM-DD
    first: str   # first prize, 6 digits
    last2: str   # two-digit ending, 2 digits


@dataclass(frozen=True)
class Theory:
    id: str
    name: str
    desc: str
    k: int       # how many numbers it picks per draw
    mark: str    # how the number board marks it: hot, cold, ring or combo


THEORIES = (
    Theory("hot_all", "เลขร้อน", "10 ตัวที่ออกบ่อยสุดตั้งแต่ต้น", 10, "hot"),
    Theory("hot_48", "เลขร้อนช่วงสั้น", "10 ตัวที่ออกบ่อยสุดใน 48 งวดล่าสุด", 10, "hot"),
    Theory("overdue", "เลขที่หายนาน", "10 ตัวที่ไม่ออกนานที่สุด", 10, "cold"),
    Theory("repeat", "เลขซ้ำ", "เลขท้าย 2 ตัวของงวดก่อน", 1, "ring"),
    Theory("reverse", "เลขกลับ", "กลับหลักเลขท้าย 2 ตัวของงวดก่อน", 1, "ring"),
    Theory("prev_top2", "ท้ายรางวัลที่ 1", "2 ตัวท้ายของรางวัลที่ 1 งวดก่อน", 1, "ring"),
    Theory("combo", "สูตรผสม 4 ศาสตร์", "ฟิสิกส์ ความน่าจะเป็น แพทเทิร์น และโหราศาสตร์ไทย", 10, "combo"),
)
COMBO = 6                                  # index of the combined formula in THEORIES
FIRST_POS_NAME = "รางวัลที่ 1 รายหลัก"
COMBO_FIRST_NAME = "รางวัลที่ 1 สูตรผสม"


def _shape(s: str) -> str:
    return "".join(str(v) for v in sorted(Counter(s).values(), reverse=True))


@dataclass(frozen=True)
class Pattern:
    name: str
    p: float      # exact probability for a fair draw
    show: str
    test: Callable[[Draw], bool]


PATTERNS = (
    Pattern("รางวัลที่ 1 มีเลขซ้ำ 1 คู่ ที่เหลือไม่ซ้ำ", 0.4536, "45.36%", lambda d: _shape(d.first) == "21111"),
    Pattern("ผลรวม 6 หลักของรางวัลที่ 1 อยู่ระหว่าง 22–32", 0.556282, "55.63%",
            lambda d: 22 <= sum(map(int, d.first)) <= 32),
    Pattern("รางวัลที่ 1 เป็นเลขคี่ 3 หลัก เลขคู่ 3 หลัก", 0.3125, "31.25%",
            lambda d: sum(int(c) % 2 for c in d.first) == 3),
    Pattern("เลขท้าย 2 ตัวไม่ใช่เลขเบิ้ล (00, 11 … 99)", 0.9, "90%", lambda d: d.last2[0] != d.last2[1]),
)


# ---------- dates ----------
def parse(d: str) -> date:
    return date.fromisoformat(d)


def th_long(d: str) -> str:
    x = parse(d)
    return f"{x.day} {MONTHS[x.month - 1]} {x.year + 543}"


def th_short(d: str) -> str:
    x = parse(d)
    return f"{x.day} {MON[x.month - 1]} {str(x.year + 543)[2:]}"


# One-off moves announced by the lottery office; add a line when a draw is moved
MOVED = {"2026-12-16": "2026-12-17"}       # royal cremation ceremony


def next_draw(d: str) -> str:
    """Draws fall on the 1st and 16th; recent years move 1 Jan to the 2nd, 16 Jan to the 17th, 1 May to the 2nd."""
    x = parse(d)
    if x.day < 16:
        out = date(x.year, x.month, 17 if x.month == 1 else 16).isoformat()
    else:
        y, m = (x.year + 1, 1) if x.month == 12 else (x.year, x.month + 1)
        out = date(y, m, 2 if m in (1, 5) else 1).isoformat()
    return MOVED.get(out, out)


# ---------- Thai astrology ----------
TAKSA = (1, 2, 3, 4, 7, 5, 8, 6)           # ทักษา wheel: อาทิตย์ จันทร์ อังคาร พุธ เสาร์ พฤหัสบดี ราหู ศุกร์
PLANET = {1: "อาทิตย์", 2: "จันทร์", 3: "อังคาร", 4: "พุธ", 5: "พฤหัสบดี", 6: "ศุกร์", 7: "เสาร์", 8: "ราหู"}


@dataclass(frozen=True)
class Thaksa:
    day: int     # the weekday's own planet (บริวาร); its name is also the weekday's name
    det: int     # เดช
    sri: int     # ศรี
    kali: int    # กาลกิณี


def thaksa(d: str) -> Thaksa:
    """ทักษา of the draw's weekday; draws are in the afternoon, so daytime planets (Wednesday is 4)."""
    day = (parse(d).weekday() + 1) % 7 + 1          # Sunday 1, Monday 2 … Saturday 7
    s = TAKSA.index(day)
    return Thaksa(day, TAKSA[(s + 2) % 8], TAKSA[(s + 3) % 8], TAKSA[(s + 7) % 8])


def now_bkk() -> datetime:
    return datetime.now(BKK)


def draw_status(next_date: str, now: datetime) -> tuple[int, bool]:
    """Days until the next draw, and whether its result should already be out."""
    gap = (parse(next_date) - now.date()).days
    return gap, gap < 0 or (gap == 0 and now.hour >= RESULTS_HOUR)


# ---------- input ----------
def clean_digits(s: str | None) -> str:
    """Thai digits become 0-9; anything that isn't a digit is dropped."""
    return re.sub(r"\D", "", (s or "").translate(THAI_DIGITS))


def valid_record(rec: dict, after: str) -> bool:
    try:
        return (isinstance(rec.get("date"), str) and bool(DATE_RE.match(rec["date"])) and rec["date"] > after
                and parse(rec["date"]) is not None
                and isinstance(rec.get("first"), str) and bool(re.fullmatch(r"\d{6}", rec["first"]))
                and isinstance(rec.get("last2"), str) and bool(re.fullmatch(r"\d{2}", rec["last2"])))
    except ValueError:
        return False


def load_history(path: str | Path) -> list[Draw]:
    draws = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rec = {k: (row.get(k) or "").strip() for k in ("date", "first", "last2")}
            if valid_record(rec, "0000-00-00"):
                draws[rec["date"]] = Draw(rec["date"], rec["first"], rec["last2"])
    return [draws[k] for k in sorted(draws)]


def merge(history: list[Draw], entries: list[dict]) -> list[Draw]:
    """History plus valid saved results after it, oldest first, one per date."""
    after = history[-1].date
    extra = {e["date"]: Draw(e["date"], e["first"], e["last2"]) for e in entries if valid_record(e, after)}
    return history + [extra[k] for k in sorted(extra)]


# ---------- walk-forward ----------
@dataclass
class Score:
    hits: int = 0
    trials: int = 0
    app_hits: int = 0
    app_trials: int = 0

    def add(self, hits: int, trials: int, in_app: bool) -> None:
        self.hits += hits
        self.trials += trials
        if in_app:
            self.app_hits += hits
            self.app_trials += trials


@dataclass
class Evaluation:
    scores: list[Score]                    # one per theory in THEORIES
    pos: Score                             # first prize, scored digit by digit
    pos_combo: Score                       # first prize by the combined formula, digit by digit
    per_draw: list                         # index -> (hit per theory, first-prize digits right) or None
    picks: list[list[str]]                 # next draw, one list per theory
    hints: list[str]
    first: list[tuple[str, int]]           # next draw: digit and how often it came up, per position
    combo_first: list[tuple[str, int]]     # next draw by the combined formula
    next_date: str
    thaksa: Thaksa                         # of the next draw
    patterns: list[tuple[int, int]] = field(default_factory=list)   # (all draws, saved in app) per pattern


def _top10(counts: list[int], last: list[int], start: int) -> list[str]:
    # count first, then most recent inside the window, then the smaller number
    order = sorted(range(100), key=lambda i: (-counts[i], -(last[i] if last[i] >= start else -1), i))
    return [NUMS[i] for i in order[:10]]


def _combo10(cnt: list[int], last: list[int], th: Thaksa) -> list[str]:
    """The combined formula. 1 physics + probability: every ending starts at the same 1%, so the layers
    below only re-rank. 2 pattern: drop doubles. 3 astrology: +2 for the ศรี digit, +1 for เดช, +1 for the
    day's planet, drop numbers holding the กาลกิณี digit. 4 statistics: ties go to the more frequent,
    then the more recent, then the smaller number."""
    sri, det, day, kali = str(th.sri), str(th.det), str(th.day), str(th.kali)
    keep = [i for i in range(100) if NUMS[i][0] != NUMS[i][1] and kali not in NUMS[i]]
    keep.sort(key=lambda i: (-(2 * (sri in NUMS[i]) + (det in NUMS[i]) + (day in NUMS[i])), -cnt[i], -last[i], i))
    return [NUMS[i] for i in keep[:10]]


def evaluate(draws: list[Draw], base: int) -> Evaluation:
    """Score every theory on every draw from WARMUP on; draws at index >= base were saved in the app."""
    n = len(draws)
    cnt, cnt48, last = [0] * 100, [0] * 100, [-1] * 100
    pos = [[0] * 10 for _ in range(6)]
    scores, pscore, cscore, per = [Score() for _ in THEORIES], Score(), Score(), [None] * n

    def picks_at(t: int, th: Thaksa) -> list[list[str]]:
        prev = draws[t - 1]
        overdue = [NUMS[i] for i in sorted(range(100), key=lambda i: (last[i], i))[:10]]
        return [_top10(cnt, last, 0), _top10(cnt48, last, max(0, t - 48)), overdue,
                [prev.last2], [prev.last2[::-1]], [prev.first[-2:]], _combo10(cnt, last, th)]

    def first_guess(skip: int = -1) -> list[tuple[str, int]]:
        out = []
        for c in pos:   # most frequent digit, ties go to the smaller one; the combined formula skips กาลกิณี
            best = max((d for d in range(10) if d != skip), key=lambda d: (c[d], -d))
            out.append((str(best), c[best]))
        return out

    def right(guess: list[tuple[str, int]], first: str) -> int:
        return sum(g == first[i] for i, (g, _) in enumerate(guess))

    for t, d in enumerate(draws):
        if t >= WARMUP:
            in_app, th = t >= base, thaksa(d.date)
            hit = tuple(d.last2 in p for p in picks_at(t, th))
            for s, h in zip(scores, hit):
                s.add(int(h), 1, in_app)
            ph = right(first_guess(), d.first)
            pscore.add(ph, 6, in_app)
            cscore.add(right(first_guess(th.kali), d.first), 6, in_app)
            per[t] = (hit, ph)
        x = int(d.last2)
        cnt[x] += 1
        cnt48[x] += 1
        last[x] = t
        if t >= 48:
            cnt48[int(draws[t - 48].last2)] -= 1
        for i, c in enumerate(d.first):
            pos[i][int(c)] += 1

    nd = next_draw(draws[-1].date)
    th = thaksa(nd)
    picks = picks_at(n, th)
    od = int(picks[2][0])
    hints = [f"ออกบ่อยสุด {picks[0][0]} ({cnt[int(picks[0][0])]} ครั้ง)",
             f"ออกบ่อยสุด {picks[1][0]} ({cnt48[int(picks[1][0])]} ครั้งใน 48 งวด)",
             f"{picks[2][0]} ยังไม่เคยออก" if last[od] < 0 else f"{picks[2][0]} ไม่ออกมา {n - 1 - last[od]} งวดแล้ว",
             "", "", "", ""]
    pats = [(sum(p.test(d) for d in draws), sum(p.test(d) for d in draws[base:])) for p in PATTERNS]
    return Evaluation(scores, pscore, cscore, per, picks, hints, first_guess(), first_guess(th.kali), nd, th, pats)


# ---------- chance ----------
def binom_stats(n: int, p: float, hits: int) -> tuple[int, int, float]:
    """95% chance band (2.5% and 97.5% quantiles) and P(X >= hits) for Binomial(n, p)."""
    lr, lp, pmf = math.log(p) - math.log1p(-p), n * math.log1p(-p), []
    for k in range(n + 1):
        pmf.append(math.exp(lp))
        if k < n:
            lp += math.log((n - k) / (k + 1)) + lr
    c, lo, hi = 0.0, None, None
    for k, v in enumerate(pmf):
        c += v
        if lo is None and c >= 0.025:
            lo = k
        if hi is None and c >= 0.975:
            hi = k
    return lo, hi, min(1.0, sum(pmf[hits:]))


def holm(ps: list[float]) -> list[float]:
    m, run, adj = len(ps), 0.0, [0.0] * len(ps)
    for r, i in enumerate(sorted(range(m), key=lambda i: ps[i])):
        run = max(run, min(1.0, (m - r) * ps[i]))
        adj[i] = run
    return adj


@dataclass
class ScoreRow:
    name: str
    unit: str
    hits: int
    trials: int
    app_hits: int
    app_trials: int
    expected: float
    lo: int
    hi: int
    p_better: float
    p_adjusted: float = 1.0

    @property
    def better(self) -> bool:
        return self.p_adjusted < 0.05

    @property
    def verdict(self) -> str:
        if self.better:
            return "ดีกว่าสุ่ม"
        if self.hits > self.hi:
            return "สูงกว่าช่วงสุ่ม แต่ยังไม่ผ่านเกณฑ์"
        if self.hits < self.lo:
            return "ต่ำกว่าช่วงสุ่ม"
        return "เท่าสุ่ม"


def score_rows(ev: Evaluation) -> list[ScoreRow]:
    rows = []
    for t, s in zip(THEORIES, ev.scores):
        rows.append((t.name, "งวด", s, t.k / 100))
    rows.append((FIRST_POS_NAME, "หลัก", ev.pos, 0.1))
    rows.append((COMBO_FIRST_NAME, "หลัก", ev.pos_combo, 0.1))
    out = []
    for name, unit, s, p in rows:
        lo, hi, pb = binom_stats(s.trials, p, s.hits)
        out.append(ScoreRow(name, unit, s.hits, s.trials, s.app_hits, s.app_trials, s.trials * p, lo, hi, pb))
    for r, a in zip(out, holm([r.p_better for r in out])):
        r.p_adjusted = a
    return out


def finding(rows: list[ScoreRow]) -> str:
    good = [r.name for r in rows if r.better]
    return f"{', '.join(good)} ทายถูกบ่อยกว่าการสุ่มจริง" if good else "ยังไม่มีทฤษฎีไหนทายแม่นกว่าการสุ่ม"


def pct(x: float, dp: int = 1) -> str:
    return f"{x * 100:.{dp}f}%"


def pct_p(p: float) -> str:
    return "ต่ำกว่า 0.1%" if p < 0.001 else pct(p) if p < 0.1 else pct(p, 0)


def hit_summary(ev: Evaluation, draws: list[Draw], date_str: str) -> str:
    i = next((j for j, d in enumerate(draws) if d.date == date_str), None)
    if i is None or ev.per_draw[i] is None:
        return ""
    hit, right = ev.per_draw[i]
    names = [t.name for t, h in zip(THEORIES, hit) if h]
    head = f"ทายถูก: {', '.join(names)}" if names else "ไม่มีทฤษฎีไหนทายเลขท้าย 2 ตัวถูก"
    return f"{head} · รางวัลที่ 1 ถูก {right} หลัก"


def copy_text(ev: Evaluation, next_date: str, headline: str) -> str:
    p = ev.picks
    lines = [f"ทำนายงวด {th_short(next_date)} (สมุดทำนายเลข)",
             f"{THEORIES[COMBO].name}: {' '.join(p[COMBO])} · รางวัลที่ 1: {''.join(d for d, _ in ev.combo_first)}"]
    lines += [f"{t.name}: {' '.join(p[j])}" for j, t in enumerate(THEORIES[:3])]
    lines.append(" · ".join(f"{t.name}: {p[j + 3][0]}" for j, t in enumerate(THEORIES[3:6])))
    lines.append(f"รางวัลที่ 1 รายหลัก: {''.join(d for d, _ in ev.first)}")
    lines.append(f"ทุกเลขมีโอกาสเท่ากัน · {headline}")
    return "\n".join(lines)


def days_between(a: str, b: str) -> int:
    return (parse(b) - parse(a)).days


def min_entry_date(history: list[Draw]) -> date:
    return parse(history[-1].date) + timedelta(days=1)
