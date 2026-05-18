import logging
import sqlite3
import os
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

BOT_TOKEN = "8827069615:AAGKoFiAC16ZJA8Jjkn_dgHMOJSQNrQeYYY"
ADMIN_IDS = [8371005171]
ADMIN_USERNAME = "@nihal_manager"
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qulupnay.db")

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)

# ===================== DATABASE =====================
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        tg_id INTEGER PRIMARY KEY,
        name TEXT,
        phone TEXT,
        created_at TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        price_min REAL,
        price_max REAL,
        unit TEXT DEFAULT "kg"
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        quantity REAL,
        price REAL,
        total REAL,
        payment_status TEXT DEFAULT "kutilmoqda",
        paid_amount REAL DEFAULT 0,
        created_at TEXT,
        date TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        note TEXT,
        created_at TEXT,
        date TEXT
    )''')
    if c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        c.executemany("INSERT INTO products (name, price_min, price_max) VALUES (?,?,?)", [
            ("Albion N1", 150000, 150000),
            ("Albion N2", 130000, 130000),
            ("Albion N3", 110000, 110000),
            ("Albion N4", 70000, 70000),
            ("Albion N5", 30000, 50000),
        ])
    conn.commit()
    conn.close()

def q(sql, params=(), fetch="all"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(sql, params)
    if fetch == "all": r = c.fetchall()
    elif fetch == "one": r = c.fetchone()
    else: r = c.lastrowid
    conn.commit()
    conn.close()
    return r

def get_user(tid): return q("SELECT * FROM users WHERE tg_id=?", (tid,), "one")
def save_user(tid, name, phone):
    q("INSERT OR REPLACE INTO users VALUES (?,?,?,?)",
      (tid, name, phone, datetime.now().strftime("%Y-%m-%d %H:%M")), "one")
def get_products(): return q("SELECT * FROM products")
def get_product(pid): return q("SELECT * FROM products WHERE id=?", (pid,), "one")
def is_admin(tid): return tid in ADMIN_IDS

def now_str(): return datetime.now().strftime("%Y-%m-%d %H:%M")
def today_str(): return datetime.now().strftime("%Y-%m-%d")
def month_str(): return datetime.now().strftime("%Y-%m")

# ===================== KLAVIATURALAR =====================
def main_kb():
    return ReplyKeyboardMarkup([
        ["🍓 Qulupnay navlari", "📋 Ma'lumot"],
        ["💬 Mijozlar fikri", "📞 Bog'lanish"],
        ["🛒 Buyurtma berish", "📦 Buyurtmalarim"],
        ["💰 Hisobim"],
    ], resize_keyboard=True)

def reg_kb():
    return ReplyKeyboardMarkup([["📝 Ro'yxatdan o'tish"]], resize_keyboard=True)

# ===================== STATE =====================
def gs(ctx): return ctx.user_data.get("s", "")
def gd(ctx): return ctx.user_data.get("d", {})
def ss(ctx, s, d=None):
    ctx.user_data["s"] = s
    if d is not None: ctx.user_data["d"] = d
def cl(ctx): ctx.user_data.clear()

# ===================== START =====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cl(context)
    tid = update.effective_user.id
    user = get_user(tid)
    if user:
        await update.message.reply_text(
            f"👋 Salom, {user[1]}!\n🍓 Qulupnay.bor ga xush kelibsiz!",
            reply_markup=main_kb())
    else:
        await update.message.reply_text(
            "👋 Salom!\n🍓 *Qulupnay.bor* ga xush kelibsiz!\n\nDavom etish uchun ro'yxatdan o'ting 👇",
            parse_mode="Markdown",
            reply_markup=reg_kb())

# ===================== ASOSIY HANDLER =====================
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tid = update.effective_user.id
    text = update.message.text or ""
    s = gs(context)
    d = gd(context)

    # --- RO'YXATDAN O'TISH ---
    if text == "📝 Ro'yxatdan o'tish":
        if get_user(tid):
            await update.message.reply_text("✅ Siz allaqachon ro'yxatdan o'tgansiz!", reply_markup=main_kb())
            return
        ss(context, "reg_name", {})
        await update.message.reply_text("Ismingizni kiriting:", reply_markup=ReplyKeyboardRemove())
        return

    if s == "reg_name":
        ss(context, "reg_phone", {"name": text})
        btn = KeyboardButton("📱 Raqamni ulashish", request_contact=True)
        await update.message.reply_text(
            f"✅ Ism: *{text}*\n\nTelefon raqamingizni yuboring:",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardMarkup([[btn]], resize_keyboard=True))
        return

    if s == "reg_phone":
        name = d.get("name", "")
        phone = text
        save_user(tid, name, phone)
        cl(context)
        await update.message.reply_text(
            f"🎉 *Muvaffaqiyatli ro'yxatdan o'tdingiz!*\n\nIsm: {name}\nTel: {phone}",
            parse_mode="Markdown",
            reply_markup=main_kb())
        return

    # --- BUYURTMA JARAYONI ---
    if s == "order_qty":
        try:
            qty = float(text.replace(",", "."))
            assert qty > 0
        except:
            await update.message.reply_text("❗ To'g'ri miqdor kiriting (masalan: 2 yoki 0.5)")
            return
        p = get_product(d["pid"])
        price = d.get("price", p[2])
        total = round(qty * price, 2)
        d.update({"qty": qty, "price": price, "total": total})
        ss(context, "order_payment", d)
        await update.message.reply_text(
            f"📦 *{p[1]}*\n💰 {price:,.0f} so'm/kg\n📊 Miqdor: {qty} kg\n💵 Jami: *{total:,.0f} so'm*\n\nTo'lov holatini tanlang:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ To'lov qildim", callback_data="pay_yes")],
                [InlineKeyboardButton("⏳ Keyinroq to'layman", callback_data="pay_later")],
                [InlineKeyboardButton("❌ Bekor", callback_data="cancel")],
            ]))
        return

    if s == "order_price":
        try:
            price = float(text.replace(" ", "").replace(",", ""))
            assert price > 0
        except:
            await update.message.reply_text("❗ To'g'ri narx kiriting")
            return
        d["price"] = price
        ss(context, "order_qty", d)
        p = get_product(d["pid"])
        await update.message.reply_text(
            f"✅ Narx: {price:,.0f} so'm/kg\n\n{p[1]} uchun miqdorni kiriting (kg):")
        return

    # --- MENYU ---
    if text == "🍓 Qulupnay navlari":
        prods = get_products()
        msg = "🍓 *Qulupnay navlari va narxlari:*\n\n"
        for p in prods:
            pid, name, pmin, pmax, unit = p
            if pmin == pmax:
                msg += f"• *{name}* — {pmin:,.0f} so'm/kg\n"
            else:
                msg += f"• *{name}* — {pmin:,.0f}–{pmax:,.0f} so'm/kg\n"
        msg += "\n_Narxlar sifat va miqdorga qarab o'zgarishi mumkin._"
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "📋 Ma'lumot":
        await update.message.reply_text(
            "🍓 *Qulupnay.bor haqida*\n\n"
            "Biz Albion navli qulupnaylarni yetishtiramiz va yetkazib beramiz.\n\n"
            "✅ Har kuni yangi terilgan\n"
            "✅ Sertifikatlangan Albion navi\n"
            "✅ Toshkent bo'ylab yetkazib berish\n"
            "✅ Ulgurji va chakana savdo\n"
            "✅ Sifat kafolati\n\n"
            "📞 Bog'lanish: @nihal_manager",
            parse_mode="Markdown")

    elif text == "💬 Mijozlar fikri":
        await update.message.reply_text(
            "💬 *Mijozlarimiz fikrlari:*\n\n"
            "⭐⭐⭐⭐⭐ *Jasur, Toshkent:*\n_\"Albion N1 judayam mazali, har hafta buyurtma beraman!\"_\n\n"
            "⭐⭐⭐⭐⭐ *Malika, Chilonzor:*\n_\"Toza, yangi qulupnay. Yetkazib berish ham tez.\"_\n\n"
            "⭐⭐⭐⭐⭐ *Sardor, Yunusobod:*\n_\"Narxi ham qulay, sifati ham a'lo!\"_\n\n"
            "⭐⭐⭐⭐⭐ *Gulnora, Mirzo Ulug'bek:*\n_\"Bolalarim judayam yaxshi ko'radi. Tavsiya qilaman!\"_",
            parse_mode="Markdown")

    elif text == "📞 Bog'lanish":
        await update.message.reply_text(
            f"📞 *Bog'lanish*\n\n"
            f"👤 Menejer: {ADMIN_USERNAME}\n"
            f"🕐 Ish vaqti: 8:00 – 20:00\n\n"
            f"Savol va buyurtmalar uchun murojaat qiling!",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💬 Menejer bilan bog'lanish", url=f"https://t.me/nihal_manager")]
            ]))

    elif text == "🛒 Buyurtma berish":
        if not get_user(tid):
            await update.message.reply_text("❗ Avval ro'yxatdan o'ting!", reply_markup=reg_kb())
            return
        prods = get_products()
        kb = []
        for p in prods:
            pid, name, pmin, pmax, unit = p
            if pmin == pmax:
                label = f"🍓 {name} — {pmin:,.0f} so'm/kg"
            else:
                label = f"🍓 {name} — {pmin:,.0f}–{pmax:,.0f} so'm/kg"
            kb.append([InlineKeyboardButton(label, callback_data=f"buy_{pid}")])
        await update.message.reply_text("🛒 Mahsulot tanlang:", reply_markup=InlineKeyboardMarkup(kb))

    elif text == "📦 Buyurtmalarim":
        if not get_user(tid):
            await update.message.reply_text("❗ Avval ro'yxatdan o'ting!", reply_markup=reg_kb())
            return
        orders = q('''SELECT o.id, p.name, o.quantity, o.price, o.total, o.payment_status, o.paid_amount, o.date
                      FROM orders o JOIN products p ON o.product_id=p.id
                      WHERE o.user_id=? ORDER BY o.id DESC LIMIT 10''', (tid,))
        if not orders:
            await update.message.reply_text("📦 Hozircha buyurtmalaringiz yo'q.")
            return
        se = {"to'langan": "✅", "kutilmoqda": "⏳", "qisman": "🔶"}
        msg = "📦 *So'nggi buyurtmalaringiz:*\n\n"
        for o in orders:
            oid, pname, qty, price, total, pstatus, paid, date = o
            emoji = se.get(pstatus, "⏳")
            msg += f"#{oid} | {date}\n🍓 {pname} — {qty}kg × {price:,.0f}\n💰 {total:,.0f} so'm {emoji}\n\n"
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "💰 Hisobim":
        if not get_user(tid):
            await update.message.reply_text("❗ Avval ro'yxatdan o'ting!", reply_markup=reg_kb())
            return
        user = get_user(tid)
        total_bought = q("SELECT COALESCE(SUM(total),0) FROM orders WHERE user_id=?", (tid,), "one")[0]
        total_paid = q("SELECT COALESCE(SUM(paid_amount),0) FROM orders WHERE user_id=?", (tid,), "one")[0]
        total_payments = q("SELECT COALESCE(SUM(amount),0) FROM payments WHERE user_id=?", (tid,), "one")[0]
        all_paid = total_paid + total_payments
        debt = total_bought - all_paid
        orders_count = q("SELECT COUNT(*) FROM orders WHERE user_id=?", (tid,), "one")[0]
        total_kg = q("SELECT COALESCE(SUM(quantity),0) FROM orders WHERE user_id=?", (tid,), "one")[0]
        msg = (
            f"💰 *Shaxsiy hisobingiz*\n\n"
            f"👤 {user[1]}\n"
            f"📦 Jami buyurtmalar: {orders_count} ta\n"
            f"⚖️ Jami sotib olgan: {total_kg:,.1f} kg\n"
            f"🛍 Jami summa: {total_bought:,.0f} so'm\n"
            f"✅ To'langan: {all_paid:,.0f} so'm\n"
            f"{'🔴' if debt > 0 else '🟢'} Qarzdorlik: {debt:,.0f} so'm"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    else:
        if get_user(tid):
            await update.message.reply_text("Quyidagi menyudan tanlang 👇", reply_markup=main_kb())
        else:
            await update.message.reply_text("Ro'yxatdan o'ting 👇", reply_markup=reg_kb())

# ===================== KONTAKT =====================
async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tid = update.effective_user.id
    if gs(context) == "reg_phone":
        phone = update.message.contact.phone_number
        d = gd(context)
        name = d.get("name", "")
        save_user(tid, name, phone)
        cl(context)
        await update.message.reply_text(
            f"🎉 *Muvaffaqiyatli ro'yxatdan o'tdingiz!*\n\nIsm: {name}\nTel: {phone}",
            parse_mode="Markdown",
            reply_markup=main_kb())

# ===================== CALLBACK =====================
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q_cb = update.callback_query
    await q_cb.answer()
    tid = update.effective_user.id
    data = q_cb.data
    d = gd(context)

    if data.startswith("buy_"):
        pid = int(data[4:])
        p = get_product(pid)
        pmin, pmax = p[2], p[3]
        if pmin == pmax:
            ss(context, "order_qty", {"pid": pid, "price": pmin})
            await q_cb.edit_message_text(
                f"🍓 *{p[1]}*\n💰 Narx: {pmin:,.0f} so'm/kg\n\nMiqdorni kiriting (kg):",
                parse_mode="Markdown")
        else:
            ss(context, "order_price", {"pid": pid})
            await q_cb.edit_message_text(
                f"🍓 *{p[1]}*\n💰 Narx oralig'i: {pmin:,.0f}–{pmax:,.0f} so'm/kg\n\nNarxni kiriting (so'm/kg):",
                parse_mode="Markdown")

    elif data in ("pay_yes", "pay_later"):
        pay_status = "to'langan" if data == "pay_yes" else "kutilmoqda"
        paid = d.get("total", 0) if data == "pay_yes" else 0
        oid = q(
            "INSERT INTO orders (user_id,product_id,quantity,price,total,payment_status,paid_amount,created_at,date) VALUES (?,?,?,?,?,?,?,?,?)",
            (tid, d["pid"], d["qty"], d["price"], d["total"], pay_status, paid, now_str(), today_str()),
            "last")
        cl(context)
        user = get_user(tid)
        p = get_product(d["pid"])
        pay_text = "✅ To'langan" if data == "pay_yes" else "⏳ Keyinroq to'lanadi"
        await q_cb.edit_message_text(
            f"🎉 *Buyurtma qabul qilindi!*\n\n"
            f"#{oid}\n🍓 {p[1]} — {d['qty']} kg\n"
            f"💰 {d['total']:,.0f} so'm\n"
            f"💳 {pay_text}",
            parse_mode="Markdown")
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    admin_id,
                    f"🔔 *YANGI BUYURTMA #{oid}*\n\n"
                    f"👤 {user[1]} | 📱 {user[2]}\n"
                    f"🍓 {p[1]} — {d['qty']} kg\n"
                    f"💰 {d['total']:,.0f} so'm\n"
                    f"💳 {pay_text}",
                    parse_mode="Markdown")
            except: pass

    elif data == "cancel":
        cl(context)
        await q_cb.edit_message_text("❌ Bekor qilindi.")

# ===================== MAIN =====================
def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("✅ Qulupnay.bor bot ishga tushdi!")
    app.run_polling()

if __name__ == "__main__":
    main()
