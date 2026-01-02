from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ConversationHandler, CallbackQueryHandler, ContextTypes, filters
import asyncio
import time

# --- Holatlar ---
NAME, CLASS, SUBJECT, QUARTER, QUESTION = range(5)

# --- Sinflar ---
a_classes = ["5a1","5a2","6a1","6a2","7a1","7a2","8a1","8a2","9a1","9a2","10a1","10a2","11a1","11a2"]
t_classes = ["7t","8t","9t","10t","11t"]
all_classes = a_classes + t_classes

# --- Fanlar ---
a_subjects = ["Matematika","Informatika","Ingliz tili","Fizika"]
t_subjects = ["Biologiya","Kimyo","Ingliz tili"]

# --- Choraklar ---
quarters = ["1","2","3","4"]

# --- Natijalarni yuborish uchun target user ---
RESULT_USER = "@Genius0125"

# --- Test savollari (misol uchun 5a1 Matematika chorak1) ---
test_questions = {
    "5a1": {
        "Matematika": {
            "1": [
                ("2 + 2 = ?", ["3","4","5","6","7"], 1),
                ("5 * 3 = ?", ["10","15","20","25","30"], 1),
                ("12 / 4 = ?", ["2","3","4","5","6"], 2),
                ("7 - 3 = ?", ["3","4","5","6","7"], 2),
                ("9 + 6 = ?", ["14","15","16","17","18"], 1)
            ]
        }
    }
}

# --- BOT FUNKSIYALARI ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salom! Test botga xush kelibsiz.\n"
        "Boshlash uchun ismingiz va familiyangizni kiriting:"
    )
    return NAME

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start - Testni boshlash\n"
        "/help - Qo‘llanma\n"
        "/cancel - Testni bekor qilish\n"
        "/menu - Test menyusi"
    )

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Test bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END

# --- Ism olish ---
async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['name'] = update.message.text

    # Inline keyboard bilan sinf tanlash
    keyboard = []
    for cls in all_classes:
        keyboard.append([InlineKeyboardButton(cls, callback_data=f"class_{cls}")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Sinfingizni tanlang:", reply_markup=reply_markup)
    return CLASS

# --- Callback: sinf tanlash ---
async def class_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cls = query.data.split("_")[1]
    context.user_data['class'] = cls

    # Fanlar
    subjects = a_subjects if cls in a_classes else t_subjects
    keyboard = [[InlineKeyboardButton(s, callback_data=f"subj_{s}")] for s in subjects]
    await query.edit_message_text("Fan tanlang:", reply_markup=InlineKeyboardMarkup(keyboard))
    return SUBJECT

# --- Callback: fan tanlash ---
async def subject_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    subj = query.data.split("_")[1]
    context.user_data['subject'] = subj

    keyboard = [[InlineKeyboardButton(q, callback_data=f"quarter_{q}")] for q in quarters]
    await query.edit_message_text("Chorak tanlang:", reply_markup=InlineKeyboardMarkup(keyboard))
    return QUARTER

# --- Callback: chorak tanlash ---
async def quarter_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    quarter = query.data.split("_")[1]
    context.user_data['quarter'] = quarter

    user_id = query.from_user.id
    key = f"{context.user_data['class']}_{context.user_data['subject']}_{quarter}"

    # Tekshirish: agar ishlagan bo'lsa
    if context.bot_data.get(user_id, {}).get(key, 0) >= 1:
        await query.edit_message_text("Siz allaqachon testni ishladingiz. Qayta ishlash mumkin emas.")
        return ConversationHandler.END

    # Testni boshlash
    context.user_data['score'] = 0
    context.user_data['q_index'] = 0
    context.user_data['start_time'] = time.time()
    context.user_data['remaining'] = 3600

    await query.edit_message_text(
        f"Test boshlanadi!\nIsm: {context.user_data['name']}\n"
        f"Sinf: {context.user_data['class']}\n"
        f"Fan: {context.user_data['subject']}\n"
        f"Chorak: {quarter}\n"
        f"Sizga 1 soat vaqt berildi."
    )

    context.application.create_task(timer_countdown(query, context))
    return await ask_question(query, context)

# --- Timer ---
async def timer_countdown(update_or_query, context):
    while context.user_data.get('remaining', 0) > 0:
        await asyncio.sleep(60)
        context.user_data['remaining'] -= 60
    await end_test(update_or_query, context, timeout=True)

# --- Savol berish ---
async def ask_question(update_or_query, context):
    cls = context.user_data['class']
    subj = context.user_data['subject']
    qtr = context.user_data['quarter']
    idx = context.user_data['q_index']

    questions = test_questions.get(cls, {}).get(subj, {}).get(qtr, [])
    if idx >= len(questions):
        return await end_test(update_or_query, context)

    q, options, _ = questions[idx]
    keyboard = [[InlineKeyboardButton(opt, callback_data=f"ans_{i}")] for i, opt in enumerate(options)]
    try:
        await update_or_query.edit_message_text(q, reply_markup=InlineKeyboardMarkup(keyboard))
    except:
        await update_or_query.message.reply_text(q, reply_markup=InlineKeyboardMarkup(keyboard))
    return QUESTION

# --- Javob olish ---
async def answer_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    idx = int(query.data.split("_")[1])

    cls = context.user_data['class']
    subj = context.user_data['subject']
    qtr = context.user_data['quarter']
    q_index = context.user_data['q_index']
    questions = test_questions.get(cls, {}).get(subj, {}).get(qtr, [])
    _, _, correct_idx = questions[q_index]

    if idx == correct_idx:
        context.user_data['score'] += 1

    context.user_data['q_index'] += 1
    return await ask_question(query, context)

# --- Testni yakunlash ---
async def end_test(update_or_query, context, timeout=False):
    user_id = update_or_query.from_user.id if hasattr(update_or_query, 'from_user') else update_or_query.message.chat_id
    key = f"{context.user_data['class']}_{context.user_data['subject']}_{context.user_data['quarter']}"
    if user_id not in context.bot_data:
        context.bot_data[user_id] = {}
    context.bot_data[user_id][key] = 1

    score = context.user_data.get('score', 0)
    cls = context.user_data.get('class')
    subj = context.user_data.get('subject')
    start_time = context.user_data.get('start_time', time.time())
    elapsed = int(time.time() - start_time)
    total_q = len(test_questions.get(cls, {}).get(subj, {}).get(context.user_data.get('quarter','1'), []))
    percent = (score/total_q*100) if total_q>0 else 0

    text = f"Test tugadi!\nBall: {score}/{total_q}\nFoiz: {percent:.1f}%\nKetgan vaqt: {elapsed//60} min {elapsed%60} sec"
    try:
        await update_or_query.edit_message_text(text)
    except:
        await update_or_query.message.reply_text(text)

    # Natija yuborish
    result_text = (
        f"Test natijasi:\nIsm: {context.user_data.get('name')}\n"
        f"Sinf: {cls}\nFan: {subj}\nChorak: {context.user_data.get('quarter')}\n"
        f"Ball: {score}/{total_q}\nFoiz: {percent:.1f}%\n"
        f"Ketgan vaqt: {elapsed//60} min {elapsed%60} sec\n"
        f"{'⏰ Vaqt tugadi!' if timeout else ''}"
    )
    try:
        await context.bot.send_message(chat_id=RESULT_USER, text=result_text)
    except:
        pass

    context.user_data.clear()
    return ConversationHandler.END

# --- BOT ISHGA TUSHURISH ---
if __name__ == "__main__":
    app = ApplicationBuilder().token("8582312470:AAEEPE97gx98hNArQnpJa_8Y50VvcnheMkQ").build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            CLASS: [CallbackQueryHandler(class_callback, pattern="^class_")],
            SUBJECT: [CallbackQueryHandler(subject_callback, pattern="^subj_")],
            QUARTER: [CallbackQueryHandler(quarter_callback, pattern="^quarter_")],
            QUESTION: [CallbackQueryHandler(answer_callback, pattern="^ans_")]
        },
        fallbacks=[CommandHandler('cancel', cancel), CommandHandler('help', help_command)]
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler('help', help_command))
    print("Bot ishga tushdi...")
    app.run_polling()
