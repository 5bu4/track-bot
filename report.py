import io
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

REPLIED = {"اختبار", "مقابلة", "عرض", "رفض"}
INTERVIEW = {"مقابلة", "عرض"}
OFFER = {"عرض"}
UNKNOWN = "غير محدد"

# الألوان
BG = "#F4F6F9"
CARD = "#FFFFFF"
NAVY = "#1F3A5F"
TEAL = "#2A9D8F"
AMBER = "#E9A23B"
PLUM = "#8E6BB8"
GRAY = "#D5DBE3"
TEXT = "#2B2F36"
MUTED = "#7A828E"

FIG_W, FIG_H = 8, 12.6


def _pick_font():
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in ["Segoe UI", "Tahoma", "Arial", "Noto Sans Arabic", "DejaVu Sans"]:
        if name in available:
            return name
    return "DejaVu Sans"


plt.rcParams["font.family"] = _pick_font()
plt.rcParams["axes.unicode_minus"] = False


def _stages(row):
    """كل الحالات اللي مر فيها التقديم (من السجل). لو ما فيه سجل نستخدم الحالة الحالية."""
    if len(row) > 6 and row[6]:
        return set(row[6])
    return {row[2]}


def _card(fig, x, y, w, h, color=CARD, radius=0.018):
    fig.add_artist(FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0,rounding_size={radius}",
        mutation_aspect=FIG_W / FIG_H,
        transform=fig.transFigure,
        facecolor=color, edgecolor="none", zorder=0,
    ))


def _pill(fig, x, y, w, h, color):
    fig.add_artist(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0,rounding_size=0.002",
        mutation_aspect=FIG_W / FIG_H,
        transform=fig.transFigure,
        facecolor=color, edgecolor="none",
    ))


def _style_axes(ax):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.set_facecolor("none")
    ax.xaxis.set_visible(False)
    ax.yaxis.tick_right()
    ax.tick_params(axis="y", length=0, labelsize=11, labelcolor=TEXT, pad=10)


def _panel(fig, top, height, title):
    """بطاقة بيضاء بعنوان، وترجع محور الرسم داخلها."""
    _card(fig, 0.04, top - height, 0.92, height)
    fig.text(0.93, top - 0.026, title, ha="right", va="center",
             fontsize=14, fontweight="bold", color=NAVY)
    ax = fig.add_axes([0.09, top - height + 0.02, 0.60, height - 0.075])
    _style_axes(ax)
    return ax


def _funnel(fig, top, height, total, replied, interview, offer):
    ax = _panel(fig, top, height, "مسار التقديم")
    labels = ["قدّمت", "ردّوا", "مقابلة أو أبعد", "عرض"]
    values = [total, replied, interview, offer]
    colors = [NAVY, "#3F6A8F", "#2A9D8F", "#6CC3B8"]

    ax.barh(labels, values, color=colors, height=0.62)
    ax.invert_yaxis()
    top_value = max(total, 1)
    ax.set_xlim(top_value * 1.45, 0)

    for i, v in enumerate(values):
        pct = f"  ({v / total:.0%})" if total else ""
        ax.text(v + top_value * 0.03, i, f"{v}{pct}", ha="right", va="center",
                fontsize=11, fontweight="bold", color=TEXT)


def _group_bars(fig, top, height, rows, index, title):
    ax = _panel(fig, top, height, title)

    groups = defaultdict(lambda: [0, 0])  # [العدد، كم ردّوا]
    for r in rows:
        key = r[index] or UNKNOWN
        groups[key][0] += 1
        if _stages(r) & REPLIED:
            groups[key][1] += 1

    items = sorted(groups.items(), key=lambda kv: (-kv[1][0], -kv[1][1]))[:8]
    labels = [k for k, _ in items]
    replied = [v[1] for _, v in items]
    waiting = [v[0] - v[1] for _, v in items]

    ax.barh(labels, replied, color=TEAL, height=0.62)
    ax.barh(labels, waiting, left=replied, color=GRAY, height=0.62)
    ax.invert_yaxis()

    biggest = max(v[0] for _, v in items)
    ax.set_xlim(biggest * 1.5 + 0.3, 0)

    for i, (_, (n, rep)) in enumerate(items):
        ax.text(n + biggest * 0.04, i, f"{rep} من {n}", ha="right", va="center",
                fontsize=11, fontweight="bold", color=TEXT)

    # مفتاح الألوان في سطر العنوان (جهة اليسار)
    y = top - 0.026
    _pill(fig, 0.075, y - 0.004, 0.018, 0.008, TEAL)
    fig.text(0.10, y, "ردّوا", ha="left", va="center", fontsize=10, color=MUTED)
    _pill(fig, 0.175, y - 0.004, 0.018, 0.008, GRAY)
    fig.text(0.20, y, "بدون رد بعد", ha="left", va="center", fontsize=10, color=MUTED)


def _insight_lines(rows):
    total = len(rows)
    groups = defaultdict(lambda: [0, 0])
    for r in rows:
        key = r[4] or UNKNOWN
        groups[key][0] += 1
        if _stages(r) & REPLIED:
            groups[key][1] += 1

    eligible = [(s, n, rep) for s, (n, rep) in groups.items() if n >= 3 and s != UNKNOWN]

    lines = []
    if eligible:
        s, n, rep = max(eligible, key=lambda x: (x[2] / x[1], x[1]))
        lines.append(f"أعلى نسبة رد: {s} ({rep} من {n})")
    else:
        lines.append("ما فيه قطاع وصل 3 تقديمات، فالمقارنة بين القطاعات مبكرة")
    if total < 10:
        lines.append(f"العينة صغيرة ({total} تقديم)، فالنسب للاطلاع فقط")
    return lines


def _kpi(fig, x, w, y, h, value, label, sub, color):
    _card(fig, x, y, w, h)
    _pill(fig, x + 0.012, y + h - 0.012, w - 0.024, 0.005, color)  # شريط لون أعلى البطاقة
    cx = x + w / 2
    fig.text(cx, y + h * 0.60, value, ha="center", va="center",
             fontsize=30, fontweight="bold", color=color)
    fig.text(cx, y + h * 0.28, label, ha="center", va="center",
             fontsize=11.5, fontweight="bold", color=TEXT)
    fig.text(cx, y + h * 0.12, sub, ha="center", va="center", fontsize=9, color=MUTED)


def build_summary_image(rows, demo=False):
    """
    rows: (الجهة، المسمى، الحالة الحالية، التاريخ، القطاع، الفئة، مجموعة الحالات اللي مر فيها).
    demo=True يضيف علامة "بيانات تجريبية" على الصورة.
    يرجع صورة PNG في الذاكرة، أو None لو ما فيه بيانات.
    """
    if not rows:
        return None

    total = len(rows)
    replied = sum(1 for r in rows if _stages(r) & REPLIED)
    interview = sum(1 for r in rows if _stages(r) & INTERVIEW)
    offer = sum(1 for r in rows if _stages(r) & OFFER)

    fig = plt.figure(figsize=(FIG_W, FIG_H), facecolor=BG)

    # العنوان
    fig.text(0.94, 0.968, "ملخص تقديماتك", ha="right", va="center",
             fontsize=23, fontweight="bold", color=NAVY)
    subtitle = "عرض تجريبي ببيانات وهمية" if demo else "نظرة سريعة على رحلة تقديماتك"
    fig.text(0.94, 0.940, subtitle, ha="right", va="center", fontsize=11, color=MUTED)

    if demo:
        _card(fig, 0.04, 0.955, 0.22, 0.026, color="#FFF1CC", radius=0.008)
        fig.text(0.15, 0.968, "بيانات تجريبية", ha="center", va="center",
                 fontsize=11, fontweight="bold", color="#8A5A00")

    # بطاقات الأرقام (من اليمين لليسار)
    card_w, gap, y, h = 0.205, 0.0267, 0.805, 0.105
    xs = [0.96 - card_w - i * (card_w + gap) for i in range(4)]
    _kpi(fig, xs[0], card_w, y, h, str(total), "التقديمات", "الإجمالي", NAVY)
    _kpi(fig, xs[1], card_w, y, h, str(replied), "ردّوا", f"{replied / total:.0%} من التقديمات", TEAL)
    _kpi(fig, xs[2], card_w, y, h, str(interview), "مقابلة أو أبعد", f"{interview / total:.0%} من التقديمات", AMBER)
    _kpi(fig, xs[3], card_w, y, h, str(offer), "عروض", f"{offer / total:.0%} من التقديمات", PLUM)

    _funnel(fig, 0.775, 0.170, total, replied, interview, offer)
    _group_bars(fig, 0.585, 0.215, rows, 4, "حسب القطاع")
    _group_bars(fig, 0.350, 0.235, rows, 5, "حسب فئة الوظيفة")

    # الملاحظة الختامية
    lines = _insight_lines(rows)
    box_h = 0.026 + 0.020 * len(lines)
    _card(fig, 0.04, 0.036, 0.92, box_h, color="#E3F4F1", radius=0.014)
    fig.text(0.5, 0.036 + box_h / 2, "\n".join(lines), ha="center", va="center",
             fontsize=11.5, fontweight="bold", color="#1B6B60", linespacing=1.5)

    fig.text(0.5, 0.018,
             "ردّوا = وصلهم اختبار أو مقابلة أو عرض أو رفض في أي وقت",
             ha="center", va="center", fontsize=9, color=MUTED)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf