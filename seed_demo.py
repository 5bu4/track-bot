import os
import random
from datetime import date, timedelta

import db

# قاعدة تجريبية منفصلة تماماً، ما تلمس track_bot.db حقتك
db.DB_FILE = "demo.db"
if os.path.exists(db.DB_FILE):
    os.remove(db.DB_FILE)
db.init_db()

random.seed(7)  # نفس البيانات كل مرة

N = 150  # عدد التقديمات التجريبية

# القطاع: (الوزن، اسم الجهة، احتمال الرد)
SECTORS = {
    "بنوك":      (0.28, "بنك تجريبي", 0.55),
    "استشارات":  (0.18, "شركة استشارات وهمية", 0.45),
    "تقنية":     (0.20, "شركة تقنية وهمية", 0.55),
    "حكومي":     (0.10, "جهة حكومية وهمية", 0.25),
    "شبه حكومي": (0.14, "شركة وطنية وهمية", 0.40),
    "قطاع خاص":  (0.10, "شركة مقاولات وهمية", 0.30),
}

CATEGORIES = {
    "BA": 0.34, "SE": 0.20, "QA": 0.10, "Application Support": 0.12,
    "Programmer": 0.08, "ERP": 0.05, "Data/BI": 0.06, "PM": 0.05,
}

# مسارات الحالات بعد الرد (الوزن)
REPLY_PATHS = [
    (["رفض"], 0.22),
    (["اختبار"], 0.14),
    (["اختبار", "مقابلة"], 0.14),
    (["مقابلة"], 0.14),
    (["مقابلة", "رفض"], 0.14),
    (["اختبار", "مقابلة", "رفض"], 0.08),
    (["مقابلة", "عرض"], 0.14),
]


def pick(weighted):
    items = list(weighted.items()) if isinstance(weighted, dict) else weighted
    names = [i[0] for i in items]
    weights = [i[1][0] if isinstance(i[1], tuple) else i[1] for i in items]
    return random.choices(names, weights=weights)[0]


counters = {}
today = date.today()

for _ in range(N):
    sector = pick(SECTORS)
    _, prefix, reply_rate = SECTORS[sector]
    counters[sector] = counters.get(sector, 0) + 1
    company = f"{prefix} {counters[sector]}"
    category = pick(CATEGORIES)

    position = db.add_application(company, category, "قدمت", sector, category)

    if random.random() < reply_rate:
        path = random.choices([p for p, _ in REPLY_PATHS], weights=[w for _, w in REPLY_PATHS])[0]
    else:
        path = ["ما ردوا"] if random.random() < 0.5 else []

    for status in path:
        db.update_status_by_position(position, status)

    # توزيع تواريخ الإضافة على آخر 30 يوم
    created = (today - timedelta(days=random.randint(0, 30))).isoformat()
    with db.get_conn() as conn:
        conn.execute("UPDATE applications SET created_at = ? WHERE id = ?", (created, position))

rows = db.report_rows()
print("عدد التقديمات:", len(rows))

from report import build_summary_image

img = build_summary_image(rows, demo=True)
with open("demo_report.png", "wb") as f:
    f.write(img.read())
print("تم حفظ demo_report.png")
