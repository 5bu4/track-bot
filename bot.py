import os
import asyncio
import time
import logging
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

import db
import llm
import report

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# مستوى INFO في httpx يطبع روابط الطلبات، ورابط تلقرام فيه التوكن
logging.getLogger("httpx").setLevel(logging.WARNING)

TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID_RAW = os.getenv("OWNER_ID")

if not TOKEN or not OWNER_ID_RAW or not OWNER_ID_RAW.isdigit():
    raise SystemExit("تأكد إن BOT_TOKEN و OWNER_ID موجودين في ملف .env (شوف .env.example)")

OWNER_ID = int(OWNER_ID_RAW)

# حالات تدل إن الرسالة عن تقدّم في تقديم موجود (مو تقديم جديد)
UPDATE_STATUSES = ["اختبار", "مقابلة", "عرض", "رفض", "ما ردوا"]

UNKNOWN = "غير محدد"
MAX_PENDING = 20


def _pending_store(context):
    """طلبات التأكيد المعلّقة، كل طلب مربوط برقم رسالة البوت اللي عليها الأزرار."""
    return context.user_data.setdefault("pending", {})


def _save_pending(context, message_id, data):
    store = _pending_store(context)
    store[message_id] = data
    while len(store) > MAX_PENDING:
        store.pop(next(iter(store)))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "هلا، أنا Track Bot 👋\n\n"
        "اكتب لي بكلامك مثل:\n"
        "قدمت على BA في بنك كذا\n"
        "جاني رد من بنك كذا، يبون مقابلة\n"
        "وأعرض لك اللي فهمته وتأكده قبل الحفظ.\n\n"
        "الأوامر:\n"
        "/add الجهة | المسمى | الحالة\n"
        "/list لعرض تقديماتك\n"
        "/report ملخص بالرسوم البيانية\n"
        "/status الرقم | الحالة الجديدة\n"
        "/sector الرقم | القطاع\n"
        "/category الرقم | الفئة\n"
        "/delete الرقم"
    )


async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args)
    parts = [p.strip() for p in text.split("|")]

    if len(parts) not in (2, 3) or not all(parts):
        await update.message.reply_text(
            "الصيغة:\n/add الجهة | المسمى | الحالة\n"
            "(الحالة اختيارية، الافتراضي: قدمت)"
        )
        return

    company, title = parts[0], parts[1]
    status_value = parts[2] if len(parts) == 3 else "قدمت"

    if status_value not in llm.STATUSES:
        await update.message.reply_text(
            "الحالة غير معروفة. الخيارات:\n" + "، ".join(llm.STATUSES)
        )
        return

    # نخلي النموذج يصنّف القطاع والفئة (لو فشل نخليها غير محدد)
    data = await asyncio.to_thread(llm.parse_message, f"قدمت على {title} في {company}")
    sector = data["sector"] if data and data["sector"] else UNKNOWN
    category = data["category"] if data and data["category"] else UNKNOWN

    position = db.add_application(company, title, status_value, sector, category)
    await update.message.reply_text(
        f"تم الحفظ ✅ (رقم {position})\n"
        f"{company} | {title} | {status_value}\n"
        f"{sector} · {category}"
    )


async def list_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = db.list_applications()

    if not rows:
        await update.message.reply_text("ما عندك تقديمات محفوظة للحين.")
        return

    lines = []
    for i, r in enumerate(rows, start=1):
        company, title, status_value, created, sector, category = r
        lines.append(
            f"{i}. {company} | {title} | {status_value}\n"
            f"    {sector or UNKNOWN} · {category or UNKNOWN} · {created}"
        )
    lines.append("\nالأرقام تتغير بعد الحذف، فاعرض /list قبل ما تعدّل أو تحذف.")
    await update.message.reply_text("\n".join(lines))


async def report_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = db.report_rows()

    if not rows:
        await update.message.reply_text("ما عندك تقديمات للملخص بعد.")
        return

    img = await asyncio.to_thread(report.build_summary_image, rows)
    await update.message.reply_photo(photo=img, caption="ملخص تقديماتك 📊")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args)
    parts = [p.strip() for p in text.split("|")]

    if len(parts) != 2 or not all(parts) or not parts[0].isdigit():
        await update.message.reply_text("الصيغة:\n/status الرقم | الحالة الجديدة\nمثال: /status 1 | مقابلة")
        return

    position, new_status = int(parts[0]), parts[1]

    if new_status not in llm.STATUSES:
        await update.message.reply_text(
            "الحالة غير معروفة. الخيارات:\n" + "، ".join(llm.STATUSES)
        )
        return

    result = db.update_status_by_position(position, new_status)

    if result is None:
        await update.message.reply_text(f"ما لقيت تقديم برقم {position}.")
    else:
        company, title = result
        await update.message.reply_text(f"تم التحديث ✅\n{company} | {title} ← {new_status}")


async def _edit_field(update, context, field, allowed, label, example):
    text = " ".join(context.args)
    parts = [p.strip() for p in text.split("|")]

    if len(parts) != 2 or not parts[0].isdigit() or parts[1] not in allowed:
        await update.message.reply_text(
            f"الصيغة:\n/{label[0]} الرقم | {label[1]}\nمثال: {example}\n\n"
            "الخيارات:\n" + "، ".join(allowed)
        )
        return

    position, value = int(parts[0]), parts[1]
    result = db.update_field_by_position(position, field, value)

    if result is None:
        await update.message.reply_text(f"ما لقيت تقديم برقم {position}.")
    else:
        company, title = result
        await update.message.reply_text(f"تم التحديث ✅\n{company} | {title} ← {value}")


async def sector_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _edit_field(
        update, context, "sector", llm.SECTORS,
        ("sector", "القطاع"), "/sector 2 | بنوك",
    )


async def category_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _edit_field(
        update, context, "job_category", llm.CATEGORIES,
        ("category", "الفئة"), "/category 2 | BA",
    )


async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("الصيغة:\n/delete الرقم\nمثال: /delete 1")
        return

    position = int(context.args[0])
    result = db.delete_by_position(position)

    if result is None:
        await update.message.reply_text(f"ما لقيت تقديم برقم {position}.")
    else:
        company, title = result
        await update.message.reply_text(f"تم الحذف 🗑️\n{company} | {title}")


async def understand(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    t0 = time.time()
    # نشغل الاتصال بجوجل في خيط جانبي عشان ما يوقف البوت
    data = await asyncio.to_thread(llm.parse_message, text)
    print(f"Gemini أخذ {time.time() - t0:.1f} ثانية")

    if data is None:
        await update.message.reply_text("صار خطأ وأنا أحاول أفهم. جرب بعد شوي أو استخدم /add")
        return

    # ---------- مسار التحديث: تقدّم في تقديم موجود ----------
    if data["status"] in UPDATE_STATUSES and data["company"]:
        matches = db.find_matches(data["company"])

        # لو ذكرت المسمى، نضيّق على التقديمات بنفس المسمى (إذا فيه)
        if data["title"]:
            wanted = data["title"].strip().lower()
            same_title = [m for m in matches if m[3].strip().lower() == wanted]
            if same_title:
                matches = same_title

        if matches:
            new_entry = None
            if data["title"]:
                new_entry = {
                    "company": data["company"],
                    "title": data["title"],
                    "status": data["status"],
                    "sector": data["sector"],
                    "category": data["category"],
                }

            lines = [f"{m[0]}. {m[2]} | {m[3]} | {m[4]}" for m in matches]
            buttons = []
            for m in matches:
                label = "✅ حدّث" if len(matches) == 1 else f"🔄 حدّث رقم {m[0]}"
                buttons.append([InlineKeyboardButton(label, callback_data=f"upd:{m[1]}")])

            if new_entry:
                buttons.append([InlineKeyboardButton("➕ أضفه كتقديم جديد", callback_data="new")])
            buttons.append([InlineKeyboardButton("❌ إلغاء", callback_data="cancel")])

            sent = await update.message.reply_text(
                "لقيت عندك:\n"
                + "\n".join(lines)
                + f"\n\nأحدّث الحالة إلى: {data['status']}؟",
                reply_markup=InlineKeyboardMarkup(buttons),
            )
            _save_pending(context, sent.message_id, {
                "new": new_entry,
                "update_status": data["status"],
                "matches": {m[1]: (m[2], m[3]) for m in matches},
            })
            return

    # ---------- مسار التقديم الجديد ----------
    if not data["company"] or not data["title"]:
        await update.message.reply_text(
            "ما قدرت أحدد الجهة والمسمى من رسالتك.\n"
            "اكتبها كاملة، أو استخدم:\n/add الجهة | المسمى | الحالة"
        )
        return

    status_value = data["status"] or "قدمت"

    keyboard = InlineKeyboardMarkup(
        [[
            InlineKeyboardButton("✅ حفظ", callback_data="confirm"),
            InlineKeyboardButton("❌ إلغاء", callback_data="cancel"),
        ]]
    )

    sent = await update.message.reply_text(
        "فهمت:\n"
        f"الجهة: {data['company']}\n"
        f"المسمى: {data['title']}\n"
        f"الحالة: {status_value}\n"
        f"القطاع: {data['sector']}\n"
        f"الفئة: {data['category']}\n\n"
        "أحفظها؟",
        reply_markup=keyboard,
    )
    _save_pending(context, sent.message_id, {
        "new": {
            "company": data["company"],
            "title": data["title"],
            "status": status_value,
            "sector": data["sector"],
            "category": data["category"],
        },
        "update_status": None,
        "matches": {},
    })


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != OWNER_ID:
        return

    # الطلب المعلّق يرتبط برقم الرسالة اللي ضغطت أزرارها، فكل أزرار تحفظ بياناتها هي
    pending = _pending_store(context).pop(query.message.message_id, None)

    if query.data == "cancel":
        await query.edit_message_text("تم الإلغاء ❌")
        return

    if pending is None:
        await query.edit_message_text("انتهت صلاحية الطلب، أرسل الرسالة من جديد.")
        return

    # حفظ كتقديم جديد (من زر الحفظ أو زر "أضفه كتقديم جديد")
    if query.data in ("confirm", "new"):
        entry = pending["new"]
        if entry is None:
            await query.edit_message_text("ما عندي بيانات كافية للإضافة، أرسل الرسالة من جديد.")
            return

        position = db.add_application(
            entry["company"],
            entry["title"],
            entry["status"],
            entry["sector"] or UNKNOWN,
            entry["category"] or UNKNOWN,
        )
        await query.edit_message_text(
            f"تم الحفظ ✅ (رقم {position})\n"
            f"{entry['company']} | {entry['title']} | {entry['status']}\n"
            f"{entry['sector'] or UNKNOWN} · {entry['category'] or UNKNOWN}"
        )
        return

    # تحديث تقديم موجود
    if query.data.startswith("upd:"):
        app_id = int(query.data.split(":")[1])

        if app_id not in pending["matches"]:
            await query.edit_message_text("ما قدرت أحدد التقديم، أرسل الرسالة من جديد.")
            return

        new_status = pending["update_status"]
        changed = db.update_status_by_id(app_id, new_status)

        if changed == 0:
            await query.edit_message_text("ما لقيت التقديم (يمكن انحذف). اعرض /list.")
            return

        company, title = pending["matches"][app_id]
        await query.edit_message_text(f"تم التحديث ✅\n{company} | {title} ← {new_status}")
        return


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    logging.error("خطأ غير متوقع", exc_info=context.error)


def main():
    db.init_db()

    app = (
        ApplicationBuilder()
        .token(TOKEN)
        .concurrent_updates(True)
        .connect_timeout(20)
        .read_timeout(20)
        .write_timeout(20)
        .pool_timeout(20)
        .get_updates_connect_timeout(20)
        .get_updates_read_timeout(30)
        .build()
    )

    only_me = filters.User(user_id=OWNER_ID)

    app.add_handler(CommandHandler("start", start, filters=only_me))
    app.add_handler(CommandHandler("add", add, filters=only_me))
    app.add_handler(CommandHandler("list", list_all, filters=only_me))
    app.add_handler(CommandHandler("report", report_cmd, filters=only_me))
    app.add_handler(CommandHandler("status", status, filters=only_me))
    app.add_handler(CommandHandler("sector", sector_cmd, filters=only_me))
    app.add_handler(CommandHandler("category", category_cmd, filters=only_me))
    app.add_handler(CommandHandler("delete", delete, filters=only_me))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(only_me & filters.TEXT & ~filters.COMMAND, understand))
    app.add_error_handler(on_error)

    print("Track Bot شغال...")
    app.run_polling(bootstrap_retries=5)


if __name__ == "__main__":
    main()