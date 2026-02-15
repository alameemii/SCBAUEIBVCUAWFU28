import telebot
from telebot import types
import json
import os
import time
import random
import string
import threading
from datetime import datetime, timedelta, timezone
from keep_alive import keep_alive

# ==========================================
# 1. إعدادات البوتات (ضع بياناتك هنا)
# ==========================================

# بيانات البوت الأول
BOT1_TOKEN = '8559455365:AAFeITjm2u3L_Mx8tslFfwr3449GmcrFSyM'
BOT1_ADMIN = 6686788177 # آيدي الأدمن للبوت الأول

# بيانات البوت الثاني
BOT2_TOKEN = '8509111909:AAFcR9y8nJ-u8_tDFIzHn-3BDePWyMgyHcU'
BOT2_ADMIN = 383225247 # آيدي الأدمن للبوت الثاني (غيره)

# ==========================================
# 2. القالب المشترك (لا تغير أي شيء هنا)
# ==========================================

def start_bot_instance(API_TOKEN, ADMIN_ID, DATA_FILE):
    bot = telebot.TeleBot(API_TOKEN)
    BAD_WORDS = ["كلب", "حمار", "تفه", "وسخ"]

    def load_data():
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                    d['blocked'] = set(d.get('blocked', []))
                    d['all_users'] = set(d.get('all_users', []))
                    d['muted_users'] = d.get('muted_users', {})
                    d['user_codes'] = d.get('user_codes', {})
                    d['active_log'] = d.get('active_log', {})
                    if 'channels' not in d: d['channels'] = []
                    if 'sub_channels' not in d: d['sub_channels'] = []
                    if 'filters' not in d:
                        d['filters'] = {
                            "photo": True, "audio": True, "document": True, 
                            "sticker": True, "video": True, "voice": True,
                            "contact": True, "forward": True, "bad_words": True,
                            "links": True, "tg_links": True
                        }
                    if 'auto_id' not in d: d['auto_id'] = False
                    return d
            except: pass
        return {
            "welcome": "مرحباً بك في بوت التواصل!", 
            "auto_reply": "تم استلام رسالتك بنجاح، سيتم الرد عليك قريباً.", 
            "sub_channels": [], "channels": [], "forward": False, "auto_id": False, 
            "blocked": set(), "all_users": set(), "muted_users": {}, "user_codes": {}, 
            "active_log": {}, "state": None,
            "filters": {
                "photo": True, "audio": True, "document": True, 
                "sticker": True, "video": True, "voice": True,
                "contact": True, "forward": True, "bad_words": True,
                "links": True, "tg_links": True
            }
        }

    data = load_data()
    msg_map = {}   
    user_spam = {} 

    def save_data():
        temp = data.copy()
        temp['blocked'] = list(data['blocked'])
        temp['all_users'] = list(data['all_users'])
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(temp, f, ensure_ascii=False, indent=4)

    def get_user_unique_code(user_id):
        uid_str = str(user_id)
        if uid_str not in data['user_codes']:
            new_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
            data['user_codes'][uid_str] = new_code
            save_data()
        return data['user_codes'][uid_str]

    def is_subscribed(user_id):
        if not data.get('sub_channels'): return True
        for channel in data['sub_channels']:
            try:
                status = bot.get_chat_member(channel, user_id).status
                if status not in ['creator', 'administrator', 'member']:
                    return False
            except: return True
        return True

    def escape_html(text):
        if not text: return ""
        return text.replace('<', '&lt;').replace('>', '&gt;').replace('&', '&amp;')

    # --- Keyboards ---
    def cancel_kb():
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("❌ الغاء", callback_data="cancel_input"))
        return markup

    def main_kb():
        kb = types.InlineKeyboardMarkup(row_width=2)
        def mark(val): return "✅" if val else "❌"
        kb.add(types.InlineKeyboardButton("📝 رسالة الترحيب", callback_data="set_welcome"),
               types.InlineKeyboardButton("🤖 الرد التلقائي", callback_data="set_auto"))
        kb.add(types.InlineKeyboardButton("📢 قناة الرد", callback_data="chan_menu"), 
               types.InlineKeyboardButton(f"حالة الرد {mark(data['forward'])}", callback_data="tg_forward"))
        kb.add(types.InlineKeyboardButton("📊 الإحصائيات", callback_data="stats_menu"),
               types.InlineKeyboardButton("📜 الأوامر", callback_data="cmd_list"))
        kb.add(types.InlineKeyboardButton("📣 الإذاعة", callback_data="broadcast_start"),
               types.InlineKeyboardButton("🔒 الاشتراك الإجباري", callback_data="sub_chan_menu"))
        kb.add(types.InlineKeyboardButton(f"🔍 الكشف التلقائي {mark(data['auto_id'])}", callback_data="tg_auto_id"),
               types.InlineKeyboardButton("🚫 فلاتر الوسائط", callback_data="media_filters"))
        kb.add(types.InlineKeyboardButton("📚 دليل البوت", callback_data="guide_bot"))
        return kb

    def filters_kb():
        kb = types.InlineKeyboardMarkup(row_width=2)
        f = data['filters']
        def mark(val): return "✅" if val else "❌"
        buttons = [("الصور", "f_photo"), ("الملفات الصوتية", "f_audio"), ("الملفات", "f_document"), ("الملصقات", "f_sticker"), ("الفيديوهات", "f_video"), ("البصمات", "f_voice"), ("جهات الاتصال", "f_contact"), ("التوجيه", "f_forward"), ("الكلمات السيئة", "f_bad_words"), ("الروابط", "f_links"), ("روابط تليجرام", "f_tg_links")]
        for text, call in buttons:
            key = call.replace("f_", ""); kb.add(types.InlineKeyboardButton(mark(f[key]), callback_data=call), types.InlineKeyboardButton(text, callback_data="none"))
        kb.add(types.InlineKeyboardButton("رجوع", callback_data="back_to_main"))
        return kb

    def stats_kb():
        kb = types.InlineKeyboardMarkup(row_width=1)
        kb.add(types.InlineKeyboardButton("🕒 المتفاعلين خلال اخر 24 ساعة", callback_data="stats_24h"), types.InlineKeyboardButton("👥 قائمة جميع الاعضاء", callback_data="stats_all_list"), types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_to_main"))
        return kb

    def chan_kb():
        kb = types.InlineKeyboardMarkup(row_width=1)
        for c in data['channels']: kb.add(types.InlineKeyboardButton(f"🗑️ حذف: {c}", callback_data=f"del_{c}"))
        kb.add(types.InlineKeyboardButton("➕ اضف قناة رد جديدة", callback_data="add_chan_link"), types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_to_main"))
        return kb

    def sub_chan_kb():
        kb = types.InlineKeyboardMarkup(row_width=1)
        for c in data['sub_channels']: kb.add(types.InlineKeyboardButton(f"🗑️ حذف: {c}", callback_data=f"del_sub_{c}"))
        kb.add(types.InlineKeyboardButton("➕ اضف قناة اشتراك", callback_data="add_sub_chan_link"), types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_to_main"))
        return kb

    # --- Handlers ---
    @bot.message_handler(commands=['start'])
    def start_cmd(m):
        uid = m.from_user.id
        data['all_users'].add(uid); save_data()
        if uid == ADMIN_ID:
            bot.send_message(ADMIN_ID, "اهلا بك في لوحة الادمن الخاصة بالبوت", reply_markup=main_kb())
        else:
            if str(uid) in data.get('muted_users', {}):
                now = time.time()
                if now < data['muted_users'][str(uid)]: return 
                else: del data['muted_users'][str(uid)]; save_data()
            if uid in data['blocked']: return
            if not is_subscribed(uid):
                markup = types.InlineKeyboardMarkup(row_width=1)
                msg_text = "عذراً.. يجب الاشتراك في القنوات التالية لاستخدام البوت:\n\n"
                for channel in data['sub_channels']:
                    clean_chan = channel.replace("@", ""); markup.add(types.InlineKeyboardButton(f"اشتراك في {channel}", url=f"t.me/{clean_chan}"))
                    msg_text += f"- {channel}\n"
                markup.add(types.InlineKeyboardButton("تحقق من الاشتراك ✅", callback_data="check_sub"))
                bot.send_message(m.chat.id, msg_text, reply_markup=markup)
                return
            bot.send_message(m.chat.id, data['welcome'])

    @bot.message_handler(func=lambda m: True, content_types=['text', 'photo', 'voice', 'video', 'sticker', 'document', 'audio', 'contact'])
    def handle_msg(m):
        uid = m.from_user.id
        now = time.time()
        if uid == ADMIN_ID:
            state = data.get('state')
            if state:
                if state == 'wait_welcome':
                    data['welcome'] = m.text; data['state'] = None; save_data(); bot.send_message(ADMIN_ID, "لقد تم تغيير رسالة الترحيب ✅"); return
                if state == 'wait_auto':
                    data['auto_reply'] = m.text; data['state'] = None; save_data(); bot.send_message(ADMIN_ID, "لقد تم تغيير الرد التلقائي ✅"); return
                if state == 'wait_sub_chan':
                    c = m.text.replace("https://t.me/", "@").strip(); c = c if c.startswith('@') else f"@{c}"
                    if c not in data['sub_channels']: data['sub_channels'].append(c)
                    data['state'] = None; save_data(); bot.send_message(ADMIN_ID, "لقد تم ربط القناة بنجاح ✅"); return
                if state == 'wait_chan_link':
                    c = m.text if m.text.startswith('@') else f"@{m.text}"
                    if c not in data['channels']: data['channels'].append(c)
                    data['state'] = None; save_data(); bot.send_message(ADMIN_ID, "لقد تم ربط القناة بنجاح ✅"); return
                if state == 'wait_broadcast':
                    count = 0
                    for user in list(data['all_users']):
                        try: bot.copy_message(user, ADMIN_ID, m.message_id); count += 1
                        except: pass
                    data['state'] = None; save_data(); bot.send_message(ADMIN_ID, f"✅ تم النشر لـ {count} عضو."); return
            if m.reply_to_message:
                target_id = msg_map.get(m.reply_to_message.message_id)
                if target_id:
                    if m.text == "حظر":
                        data['blocked'].add(target_id); save_data(); bot.delete_message(ADMIN_ID, m.message_id); bot.send_message(ADMIN_ID, "🚫 تم حظر العضو."); return
                    if m.text == "الغاء الحظر":
                        if target_id in data['blocked']: data['blocked'].remove(target_id)
                        data['muted_users'].pop(str(target_id), None); save_data(); bot.delete_message(ADMIN_ID, m.message_id); bot.send_message(ADMIN_ID, "✅ تم فك القيود."); return
                    if m.text == "كشف":
                        u = bot.get_chat(target_id); u_code = get_user_unique_code(target_id)
                        user_link = f"@{u.username}" if u.username else f"<a href='tg://user?id={target_id}'>رابط الحساب</a>"
                        info = f"👤 <b>الاسم:</b> {escape_html(u.first_name)}\n🆔 <b>آيدي:</b> <code>{target_id}</code>\n🔑 <b>كود:</b> <code>{u_code}</code>\n🔗 <b>اليوزر:</b> {user_link}"
                        bot.delete_message(ADMIN_ID, m.message_id); bot.send_message(ADMIN_ID, info, parse_mode="HTML"); return
                    if m.text == "تحذير":
                        bot.send_message(target_id, "⚠️ <b>تحذير:</b> يرجى الالتزام بالقوانين.", parse_mode="HTML")
                        bot.delete_message(ADMIN_ID, m.message_id); bot.send_message(ADMIN_ID, "✅ تم التحذير."); return
                    if m.text == "تثبيت":
                        bot.pin_chat_message(ADMIN_ID, m.reply_to_message.message_id); bot.delete_message(ADMIN_ID, m.message_id); bot.send_message(ADMIN_ID, "📌 تم التثبيت."); return
                    try:
                        sent = bot.copy_message(target_id, ADMIN_ID, m.message_id)
                        kb = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("🗑️ حذف ردي", callback_data=f"rm_{target_id}_{sent.message_id}"))
                        bot.reply_to(m, "✅ تم الإرسال.", reply_markup=kb)
                    except: bot.send_message(ADMIN_ID, "❌ فشل الإرسال.")
            return

        if str(uid) in data.get('muted_users', {}):
            if now < data['muted_users'][str(uid)]: return 
            else: del data['muted_users'][str(uid)]; save_data()

        if uid not in user_spam: user_spam[uid] = []
        user_spam[uid] = [t for t in user_spam[uid] if now - t < 5] 
        user_spam[uid].append(now)
        if len(user_spam[uid]) >= 3:
            mute_expiry = now + 300; data['muted_users'][str(uid)] = mute_expiry; save_data()
            bot.send_message(uid, "لقد تم كتمك لمدة خمس دقائق, السبب : الازعاج")
            u = m.from_user; user_link = f"@{u.username}" if u.username else f"<a href='tg://user?id={uid}'>رابط الحساب</a>"
            kb = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("رفع الكتم", callback_data=f"unmute_{uid}"))
            bot.send_message(ADMIN_ID, f"لقد تم كتم هذا العضو {user_link} لمدة خمس دقائق", reply_markup=kb, parse_mode="HTML")
            user_spam[uid] = []; return

        f = data['filters']
        is_blocked = False; reason = ""
        if m.content_type == 'photo' and not f['photo']: is_blocked = True; reason = "الصور"
        elif m.content_type == 'audio' and not f['audio']: is_blocked = True; reason = "الصوت"
        elif m.content_type == 'document' and not f['document']: is_blocked = True; reason = "الملفات"
        elif m.content_type == 'sticker' and not f['sticker']: is_blocked = True; reason = "الملصقات"
        elif m.content_type == 'video' and not f['video']: is_blocked = True; reason = "الفيديو"
        elif m.content_type == 'voice' and not f['voice']: is_blocked = True; reason = "البصمات"
        elif m.content_type == 'contact' and not f['contact']: is_blocked = True; reason = "جهات الاتصال"
        elif (m.forward_from or m.forward_from_chat) and not f['forward']: is_blocked = True; reason = "التوجيه"
        if m.text:
            if not f['bad_words'] and any(word in m.text for word in BAD_WORDS): is_blocked = True; reason = "الكلمات السيئة"
            if not f['tg_links'] and ("t.me/" in m.text or "@" in m.text): is_blocked = True; reason = "روابط التليجرام"
            if not f['links'] and ("http" in m.text or ".com" in m.text): is_blocked = True; reason = "الروابط"
        if is_blocked: bot.delete_message(m.chat.id, m.message_id); bot.send_message(uid, f"⚠️ إرسال {reason} ممنوع."); return
        if uid in data['blocked'] or not is_subscribed(uid): return

        res = bot.copy_message(ADMIN_ID, m.chat.id, m.message_id)
        msg_map[res.message_id] = uid; data.setdefault('active_log', {})[str(uid)] = now; save_data()
        if data['auto_id']:
            u = m.from_user; info_msg = f"اسم المستخدم: {escape_html(u.first_name)}\nايدي المستخدم: {uid}\nيوزر المستخدم: {'@'+u.username if u.username else 'لا يوجد'}"
            bot.send_message(ADMIN_ID, info_msg, parse_mode="HTML")
        bot.send_message(m.chat.id, data['auto_reply'])
        if data['forward']:
            for c in data['channels']:
                try: bot.copy_message(c, m.chat.id, m.message_id)
                except: pass

    @bot.callback_query_handler(func=lambda c: True)
    def cb(c):
        if c.data == "check_sub":
            if is_subscribed(c.from_user.id): bot.delete_message(c.message.chat.id, c.message.message_id); bot.send_message(c.message.chat.id, data['welcome'])
            else: bot.answer_callback_query(c.id, "❌ لم تشترك في جميع القنوات بعد!", show_alert=True)
        elif c.data == "cancel_input": data['state'] = None; bot.delete_message(ADMIN_ID, c.message.message_id)
        elif c.data == "back_to_main": data['state'] = None; bot.edit_message_text("اهلا بك في لوحة الادمن الخاصة بالبوت", ADMIN_ID, c.message.message_id, reply_markup=main_kb())
        elif c.data == "tg_auto_id": data['auto_id'] = not data['auto_id']; save_data(); bot.edit_message_reply_markup(ADMIN_ID, c.message.message_id, reply_markup=main_kb())
        elif c.data == "cmd_list":
            txt = "📜 <b>قائمة الأوامر وشرحها:</b>\n\n• <b>حظر</b>: منع العضو نهائياً.\n• <b>الغاء الحظر</b>: فك الحظر.\n• <b>كشف</b>: عرض بيانات العضو.\n• <b>تحذير</b>: إرسال تنبيه.\n• <b>تثبيت</b>: تثبيت الرسالة."
            bot.edit_message_text(txt, ADMIN_ID, c.message.message_id, reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_to_main")), parse_mode="HTML")
        elif c.data == "set_welcome": data['state'] = 'wait_welcome'; bot.send_message(ADMIN_ID, "ارسل رسالة الترحيب بالمشتركين الجدد", reply_markup=cancel_kb())
        elif c.data == "set_auto": data['state'] = 'wait_auto'; bot.send_message(ADMIN_ID, "ارسل رسالة رد البوت التلقائي", reply_markup=cancel_kb())
        elif c.data == "media_filters": bot.edit_message_text("<b>فلترة الوسائط (علامة ✅ تعني مسموح):</b>", ADMIN_ID, c.message.message_id, reply_markup=filters_kb(), parse_mode="HTML")
        elif c.data.startswith("f_"):
            key = c.data.replace("f_", ""); data['filters'][key] = not data['filters'][key]; save_data(); bot.edit_message_reply_markup(ADMIN_ID, c.message.message_id, reply_markup=filters_kb())
        elif c.data == "stats_menu": bot.edit_message_text("هذه احصائيات بوت التواصل الخاص بك", ADMIN_ID, c.message.message_id, reply_markup=stats_kb())
        elif c.data == "stats_24h":
            now = time.time(); active = sum(1 for ts in data.get('active_log', {}).values() if now - float(ts) < 86400)
            blocked_bot_count = 0
            for uid in list(data['all_users']):
                try: bot.get_chat_member(uid, bot.get_me().id)
                except: blocked_bot_count += 1
            bot.edit_message_text(f"📊 <b>إحصائيات 24 ساعة:</b>\n\n🟢 المتفاعلين: {active}\n🚫 أشخاص حظروا البوت: {blocked_bot_count}", ADMIN_ID, c.message.message_id, reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="stats_menu")), parse_mode="HTML")
        elif c.data == "stats_all_list":
            u_list = "👥 <b>قائمة جميع الأعضاء:</b>\n\n"
            for i, u_id in enumerate(list(data['all_users'])[:60], 1):
                try: u = bot.get_chat(u_id); link = f"@{u.username}" if u.username else f"<a href='tg://user?id={u_id}'>رابط الحساب</a>"; u_list += f"{i}. {link}\n"
                except: pass
            bot.send_message(ADMIN_ID, u_list, parse_mode="HTML")
        elif c.data.startswith("rm_"):
            _, uid, mid = c.data.split("_"); bot.delete_message(uid, mid); bot.send_message(ADMIN_ID, "🗑️ تم الحذف.")
        elif c.data.startswith("unmute_"):
            target = c.data.replace("unmute_", ""); data['muted_users'].pop(target, None); save_data(); bot.edit_message_text(f"✅ تم رفع الكتم عن العضو `{target}` بنجاح.", ADMIN_ID, c.message.message_id, parse_mode="Markdown")
        elif c.data == "broadcast_start": data['state'] = 'wait_broadcast'; bot.send_message(ADMIN_ID, "ارسل رسالة لجميع اعضاء البوت", reply_markup=cancel_kb())
        elif c.data == "sub_chan_menu": bot.edit_message_text("ارسل قناة الاشتراك الاجباري:", ADMIN_ID, c.message.message_id, reply_markup=sub_chan_kb())
        elif c.data == "add_sub_chan_link": data['state'] = 'wait_sub_chan'; bot.send_message(ADMIN_ID, "ارسل معرف القناة (مثال: @Channel)", reply_markup=cancel_kb())
        elif c.data.startswith("del_sub_"):
            chan = c.data.replace("del_sub_", ""); data['sub_channels'].remove(chan); save_data(); bot.edit_message_text("✅ تم حذف القناة.", ADMIN_ID, c.message.message_id, reply_markup=sub_chan_kb())
        elif c.data == "chan_menu": bot.edit_message_text("ارسل معرف القناة لردود:", ADMIN_ID, c.message.message_id, reply_markup=chan_kb())
        elif c.data == "add_chan_link": data['state'] = 'wait_chan_link'; bot.send_message(ADMIN_ID, "ارسل معرف القناة الجديدة", reply_markup=cancel_kb())
        elif c.data.startswith("del_"):
            chan = c.data.replace("del_", ""); data['channels'].remove(chan); save_data(); bot.edit_message_text("✅ تم حذف القناة.", ADMIN_ID, c.message.message_id, reply_markup=chan_kb())
        elif c.data == "tg_forward": data['forward'] = not data['forward']; save_data(); bot.edit_message_reply_markup(ADMIN_ID, c.message.message_id, reply_markup=main_kb())
        bot.answer_callback_query(c.id)

    print(f"BEEP: {API_TOKEN[:10]}... Is Running")
    while True:
        try: bot.polling(none_stop=True, interval=0, timeout=20)
        except: time.sleep(5)

# --- تشغيل البوتات ---
if __name__ == '__main__':
    keep_alive() # تشغيل السيرفر الوهمي مرة واحدة
    
    # البوت الأول
    t1 = threading.Thread(target=start_bot_instance, args=(BOT1_TOKEN, BOT1_ADMIN, 'bot1_data.json'))
    # البوت الثاني
    t2 = threading.Thread(target=start_bot_instance, args=(BOT2_TOKEN, BOT2_ADMIN, 'bot2_data.json'))
    
    t1.start()
    t2.start()