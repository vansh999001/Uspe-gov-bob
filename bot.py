import sqlite3, re, asyncio, os, threading
from datetime import datetime, timezone, timedelta
from flask import Flask
from telegram import Update, ChatPermissions
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ========== CONFIG ==========
BOT_TOKEN = "8714540012:AAHGMdivv7-vyQpiG05Uz-s8qcDVYRDYuag"
OWNER_ID = 8651588471
SUPPORT = "@TITANXSELLER"

# ========== DATABASE ==========
conn = sqlite3.connect('/tmp/moderation.db', check_same_thread=False)
conn.execute('''CREATE TABLE IF NOT EXISTS banned_words (word TEXT PRIMARY KEY, action TEXT)''')
conn.execute('''CREATE TABLE IF NOT EXISTS warn_users (user_id INTEGER, chat_id INTEGER, warns INTEGER, PRIMARY KEY (user_id, chat_id))''')
conn.execute('''CREATE TABLE IF NOT EXISTS banned_users (user_id INTEGER, chat_id INTEGER, PRIMARY KEY (user_id, chat_id))''')
conn.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
conn.commit()

# ========== WORD MANAGEMENT ==========
def add_banned_word(word, action='warn'):
    """Add word with action: 'warn' or 'ban'"""
    conn.execute('INSERT OR REPLACE INTO banned_words VALUES (?,?)', (word.lower(), action))
    conn.commit()

def remove_banned_word(word):
    conn.execute('DELETE FROM banned_words WHERE word=?', (word.lower(),))
    conn.commit()

def get_banned_words():
    return conn.execute('SELECT word, action FROM banned_words').fetchall()

def get_word_action(word):
    row = conn.execute('SELECT action FROM banned_words WHERE word=?', (word.lower(),)).fetchone()
    return row[0] if row else None

# ========== WARN MANAGEMENT ==========
def get_warns(user_id, chat_id):
    row = conn.execute('SELECT warns FROM warn_users WHERE user_id=? AND chat_id=?', (user_id, chat_id)).fetchone()
    return row[0] if row else 0

def add_warn(user_id, chat_id):
    warns = get_warns(user_id, chat_id) + 1
    conn.execute('INSERT OR REPLACE INTO warn_users VALUES (?,?,?)', (user_id, chat_id, warns))
    conn.commit()
    return warns

def reset_warns(user_id, chat_id):
    conn.execute('DELETE FROM warn_users WHERE user_id=? AND chat_id=?', (user_id, chat_id))
    conn.commit()

# ========== BAN MANAGEMENT ==========
def ban_user(user_id, chat_id):
    conn.execute('INSERT OR IGNORE INTO banned_users VALUES (?,?)', (user_id, chat_id))
    conn.commit()

def is_banned(user_id, chat_id):
    return conn.execute('SELECT 1 FROM banned_users WHERE user_id=? AND chat_id=?', (user_id, chat_id)).fetchone() is not None

def unban_user(user_id, chat_id):
    conn.execute('DELETE FROM banned_users WHERE user_id=? AND chat_id=?', (user_id, chat_id))
    conn.commit()

# ========== SETTINGS ==========
def set_setting(key, value):
    conn.execute('INSERT OR REPLACE INTO settings VALUES (?,?)', (key, value))
    conn.commit()

def get_setting(key):
    row = conn.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    return row[0] if row else None

# ========== CHECK ADMIN ==========
async def is_admin(update, context):
    user_id = update.effective_user.id
    if user_id == OWNER_ID:
        return True
    try:
        admins = await context.bot.get_chat_administrators(update.effective_chat.id)
        return any(admin.user.id == user_id for admin in admins)
    except:
        return False

app = Application.builder().token(BOT_TOKEN).build()

# ========== START ==========
async def start(update, context):
    user_id = update.effective_user.id
    
    if user_id != OWNER_ID:
        await update.message.reply_text("❌ This bot is only for TITAN ESCROW SERVICE Group Admins!")
        return
    
    msg = """🔥 **TITAN GROUP MODERATION BOT** 🔥

📌 **BANNED WORDS COMMANDS:**
/addwarn word - Add word (auto warn on use)
/addban word - Add word (auto ban on use)
/removeword word - Remove banned word
/listwords - List all banned words

📌 **MODERATION COMMANDS:**
/warn @user - Warn a user
/unwarn @user - Remove warning
/resetwarns @user - Reset all warns
/ban @user - Ban user
/unban @user - Unban user
/mute @user - Mute user
/unmute @user - Unmute user

📌 **AUTO LOCK/UNLOCK COMMANDS:**
/setlock HH:MM - Set auto lock time (24hr UTC)
/setunlock HH:MM - Set auto unlock time
/removelock - Remove auto lock
/removeunlock - Remove auto unlock
/locknow - Lock group immediately
/unlocknow - Unlock group immediately
/status - Check current settings

📞 {SUPPORT}"""
    
    await update.message.reply_text(msg, parse_mode='Markdown')

# ========== ADD WORDS ==========
async def addwarn(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /addwarn word\nExample: /addwarn gandu")
        return
    
    word = context.args[0].lower()
    add_banned_word(word, 'warn')
    await update.message.reply_text(f"✅ Added word: {word} (Auto Warn on use)")

async def addban(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /addban word\nExample: /addban gandu")
        return
    
    word = context.args[0].lower()
    add_banned_word(word, 'ban')
    await update.message.reply_text(f"✅ Added word: {word} (Auto Ban on use)")

async def removeword(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /removeword word")
        return
    
    word = context.args[0].lower()
    remove_banned_word(word)
    await update.message.reply_text(f"✅ Removed word: {word}")

async def listwords(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    words = get_banned_words()
    if not words:
        await update.message.reply_text("No banned words found")
        return
    
    msg = "🚫 BANNED WORDS:\n\n"
    for w, action in words:
        emoji = "⚠️" if action == 'warn' else "🔨"
        msg += f"{emoji} {w} → {action.upper()}\n"
    
    await update.message.reply_text(msg)

# ========== MANUAL WARN ==========
async def warn(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /warn @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    warns = add_warn(user.id, chat_id)
    
    await update.message.reply_text(f"⚠️ {user.mention_html()} has been warned!\nWarns: {warns}/3", parse_mode='HTML')
    
    if warns >= 3:
        await context.bot.restrict_chat_member(chat_id, user.id, ChatPermissions(can_send_messages=False))
        reset_warns(user.id, chat_id)
        await update.message.reply_text(f"🔇 {user.mention_html()} has been muted due to 3 warnings!", parse_mode='HTML')

async def unwarn(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /unwarn @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    warns = get_warns(user.id, chat_id)
    
    if warns > 0:
        new_warns = warns - 1
        if new_warns == 0:
            reset_warns(user.id, chat_id)
        else:
            conn.execute('INSERT OR REPLACE INTO warn_users VALUES (?,?,?)', (user.id, chat_id, new_warns))
            conn.commit()
        await update.message.reply_text(f"✅ {user.mention_html()} unwarned! Now: {new_warns}/3", parse_mode='HTML')
    else:
        await update.message.reply_text(f"❌ {user.mention_html()} has no warnings!", parse_mode='HTML')

async def resetwarns(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /resetwarns @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    reset_warns(user.id, chat_id)
    await update.message.reply_text(f"✅ Reset all warnings for {user.mention_html()}!", parse_mode='HTML')

# ========== BAN/UNBAN/MUTE ==========
async def ban(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /ban @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    await context.bot.ban_chat_member(chat_id, user.id)
    ban_user(user.id, chat_id)
    await update.message.reply_text(f"✅ {user.mention_html()} has been BANNED!", parse_mode='HTML')

async def unban(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /unban @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    await context.bot.unban_chat_member(chat_id, user.id)
    unban_user(user.id, chat_id)
    await update.message.reply_text(f"✅ {user.mention_html()} has been UNBANNED!", parse_mode='HTML')

async def mute(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /mute @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    await context.bot.restrict_chat_member(chat_id, user.id, ChatPermissions(can_send_messages=False))
    await update.message.reply_text(f"🔇 {user.mention_html()} has been MUTED!", parse_mode='HTML')

async def unmute(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /unmute @user")
        return
    
    try:
        user_id = context.args[0].replace('@', '')
        user = await context.bot.get_chat(user_id)
    except:
        await update.message.reply_text("❌ User not found!")
        return
    
    chat_id = update.effective_chat.id
    await context.bot.restrict_chat_member(chat_id, user.id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
    await update.message.reply_text(f"🔊 {user.mention_html()} has been UNMUTED!", parse_mode='HTML')

# ========== AUTO LOCK/UNLOCK ==========
async def setlock(update, context):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("❌ Only owner can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /setlock HH:MM (UTC)\nExample: /setlock 14:55")
        return
    
    lock_time = context.args[0]
    set_setting('lock_time', lock_time)
    await update.message.reply_text(f"✅ Auto lock set at {lock_time} UTC")

async def setunlock(update, context):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("❌ Only owner can use this command!")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("Usage: /setunlock HH:MM (UTC)\nExample: /setunlock 14:56")
        return
    
    unlock_time = context.args[0]
    set_setting('unlock_time', unlock_time)
    await update.message.reply_text(f"✅ Auto unlock set at {unlock_time} UTC")

async def removelock(update, context):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("❌ Only owner can use this command!")
        return
    
    set_setting('lock_time', None)
    await update.message.reply_text("✅ Auto lock removed!")

async def removeunlock(update, context):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("❌ Only owner can use this command!")
        return
    
    set_setting('unlock_time', None)
    await update.message.reply_text("✅ Auto unlock removed!")

async def locknow(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    chat_id = update.effective_chat.id
    await context.bot.set_chat_permissions(chat_id, ChatPermissions(can_send_messages=False))
    await update.message.reply_text("🔒 GROUP LOCKED! Only admins can send messages.")

async def unlocknow(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    chat_id = update.effective_chat.id
    await context.bot.set_chat_permissions(chat_id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
    await update.message.reply_text("🔓 GROUP UNLOCKED! Everyone can send messages.")

async def status(update, context):
    if not await is_admin(update, context):
        await update.message.reply_text("❌ Only admins can use this command!")
        return
    
    lock_time = get_setting('lock_time')
    unlock_time = get_setting('unlock_time')
    words = get_banned_words()
    
    warn_words = len([w for w, a in words if a == 'warn'])
    ban_words = len([w for w, a in words if a == 'ban'])
    
    msg = f"""📊 **CURRENT SETTINGS**

🔒 Auto Lock: {lock_time if lock_time else 'Not set'}
🔓 Auto Unlock: {unlock_time if unlock_time else 'Not set'}

🚫 **Banned Words:**
   ⚠️ Warn Words: {warn_words}
   🔨 Ban Words: {ban_words}
   📝 Total: {len(words)}"""
    
    await update.message.reply_text(msg, parse_mode='Markdown')

# ========== AUTO MESSAGE HANDLER ==========
async def handle_message(update, context):
    if not update.message or not update.message.text:
        return
    
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    text = update.message.text.lower()
    
    # Check if user is banned
    if is_banned(user_id, chat_id):
        await update.message.delete()
        await update.message.reply_text(f"❌ {update.effective_user.mention_html()} You are banned from this group!", parse_mode='HTML')
        return
    
    # Check for banned words
    words = get_banned_words()
    for word, action in words:
        if re.search(rf'\b{re.escape(word)}\b', text):
            await update.message.delete()
            
            if action == 'ban':
                # Direct ban
                await context.bot.ban_chat_member(chat_id, user_id)
                ban_user(user_id, chat_id)
                await update.message.reply_text(f"🔨 {update.effective_user.mention_html()} has been BANNED for using banned word: {word}", parse_mode='HTML')
                return
            
            elif action == 'warn':
                # Warn system
                warns = add_warn(user_id, chat_id)
                await update.message.reply_text(f"⚠️ {update.effective_user.mention_html()} Don't use banned word: {word}\nWarn: {warns}/3", parse_mode='HTML')
                
                if warns >= 3:
                    await context.bot.restrict_chat_member(chat_id, user_id, ChatPermissions(can_send_messages=False))
                    reset_warns(user_id, chat_id)
                    await update.message.reply_text(f"🔇 {update.effective_user.mention_html()} has been MUTED due to 3 warnings!", parse_mode='HTML')
                return

# ========== AUTO LOCK SCHEDULER ==========
async def check_auto_lock(context):
    chat_id = context.job.chat_id
    lock_time = get_setting('lock_time')
    unlock_time = get_setting('unlock_time')
    
    # Use UTC time (Render default)
    now = datetime.now().strftime("%H:%M")
    
    if lock_time and now == lock_time:
        await context.bot.set_chat_permissions(chat_id, ChatPermissions(can_send_messages=False))
        await context.bot.send_message(chat_id, "🔒 !lock all - Group locked automatically!")
    
    if unlock_time and now == unlock_time:
        await context.bot.set_chat_permissions(chat_id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
        await context.bot.send_message(chat_id, "🔓 !unlock all - Group unlocked automatically!")

# ========== REGISTER HANDLERS ==========
app.add_handler(CommandHandler('start', start))
app.add_handler(CommandHandler('addwarn', addwarn))
app.add_handler(CommandHandler('addban', addban))
app.add_handler(CommandHandler('removeword', removeword))
app.add_handler(CommandHandler('listwords', listwords))
app.add_handler(CommandHandler('warn', warn))
app.add_handler(CommandHandler('unwarn', unwarn))
app.add_handler(CommandHandler('resetwarns', resetwarns))
app.add_handler(CommandHandler('ban', ban))
app.add_handler(CommandHandler('unban', unban))
app.add_handler(CommandHandler('mute', mute))
app.add_handler(CommandHandler('unmute', unmute))
app.add_handler(CommandHandler('setlock', setlock))
app.add_handler(CommandHandler('setunlock', setunlock))
app.add_handler(CommandHandler('removelock', removelock))
app.add_handler(CommandHandler('removeunlock', removeunlock))
app.add_handler(CommandHandler('locknow', locknow))
app.add_handler(CommandHandler('unlocknow', unlocknow))
app.add_handler(CommandHandler('status', status))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

# ========== START SCHEDULER ==========
async def post_init(application):
    # Job every minute for auto lock/unlock
    application.job_queue.run_repeating(check_auto_lock, interval=60, first=10, chat_id=OWNER_ID)

app.job_queue.start()
app.post_init = post_init

# ========== FLASK ==========
flask_app = Flask(__name__)
@flask_app.route('/')
def home():
    return "Bot Running", 200

def run_flask():
    flask_app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 10000)))

threading.Thread(target=run_flask, daemon=True).start()

if __name__ == '__main__':
    print("🔥 TITAN GROUP MODERATION BOT STARTED!")
    print("✅ Auto Warn + Auto Ban Active!")
    app.run_polling()