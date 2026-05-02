import sqlite3
import logging
import asyncio
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.error import Forbidden, TelegramError

# ==================== LOGGING ====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ==================== CONFIG ====================
BOT_TOKEN = "8742243511:AAGtlv3iUZKQOdRXkeZlGgcVBEBu44AIOwY"
ADMIN_ID = 8202721675

PREMIUM_EMOJIS = {
    "⭐": "6269103435413459285",
    "🎁": "6271652704662065458",
    "⚠️": "6269115585875939943",
    "📢": "6282567341842633593",
}

USE_PREMIUM_EMOJI = True
# ================================================

# ==================== DATABASE ====================
DB_PATH = "bot_data.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS channels 
                 (id INTEGER PRIMARY KEY, channel_username TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS post_content 
                 (id INTEGER PRIMARY KEY, 
                  post_type TEXT,
                  text_content TEXT,
                  file_id TEXT,
                  caption TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS force_join_status 
                 (id INTEGER PRIMARY KEY, enabled INTEGER)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (user_id INTEGER PRIMARY KEY)''')
    
    c.execute("SELECT COUNT(*) FROM post_content WHERE post_type = 'text'")
    if c.fetchone()[0] == 0:
        default_msg = "✨ Welcome to our bot ✨\n\nUse /start to continue"
        c.execute("INSERT INTO post_content (post_type, text_content) VALUES (?, ?)", ("text", default_msg))
    
    c.execute("SELECT COUNT(*) FROM force_join_status")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO force_join_status (enabled) VALUES (1)")
    
    conn.commit()
    conn.close()
    logger.info("Database initialized")

def get_channels():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT channel_username FROM channels")
    channels = [row[0] for row in c.fetchall()]
    conn.close()
    return channels

def add_channel(username):
    username = username.replace('@', '').strip()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO channels (channel_username) VALUES (?)", (username,))
        conn.commit()
        logger.info(f"Channel added: {username}")
        return True
    except:
        logger.info(f"Channel exists: {username}")
        return False
    conn.close()

def remove_channel(username):
    username = username.replace('@', '').strip()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM channels WHERE channel_username = ?", (username,))
    conn.commit()
    conn.close()
    logger.info(f"Channel removed: {username}")

def get_post_content():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT post_type, text_content, file_id, caption FROM post_content WHERE id = 1")
    result = c.fetchone()
    conn.close()
    return {
        "post_type": result[0],
        "text_content": result[1],
        "file_id": result[2],
        "caption": result[3]
    }

def set_text_post(text):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE post_content SET post_type = 'text', text_content = ?, file_id = NULL, caption = NULL WHERE id = 1", (text,))
    conn.commit()
    conn.close()

def set_video_post(file_id, caption):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE post_content SET post_type = 'video', file_id = ?, caption = ?, text_content = NULL WHERE id = 1", (file_id, caption))
    conn.commit()
    conn.close()

def set_photo_post(file_id, caption):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE post_content SET post_type = 'photo', file_id = ?, caption = ?, text_content = NULL WHERE id = 1", (file_id, caption))
    conn.commit()
    conn.close()

def set_mix_post(text, file_id, file_type, caption):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE post_content SET post_type = 'mix', text_content = ?, file_id = ?, caption = ? WHERE id = 1", (text, file_id, f"{file_type}|{caption}" if caption else file_type))
    conn.commit()
    conn.close()

def set_file_post(file_id, file_name, caption):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE post_content SET post_type = 'file', file_id = ?, caption = ?, text_content = ? WHERE id = 1", (file_id, caption, file_name))
    conn.commit()
    conn.close()

def get_force_join_status():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT enabled FROM force_join_status")
    result = c.fetchone()
    conn.close()
    return bool(result[0]) if result else True

def set_force_join_status(enabled):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE force_join_status SET enabled = ?", (1 if enabled else 0,))
    conn.commit()
    conn.close()

def save_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def user_exists(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
    exists = c.fetchone() is not None
    conn.close()
    return exists

def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    users = [row[0] for row in c.fetchall()]
    conn.close()
    return users
# ================================================

bot = Bot(token=BOT_TOKEN)

async def safe_send_message(chat_id, text=None, reply_markup=None, parse_mode=None, 
                            video=None, photo=None, document=None, caption=None):
    try:
        if video:
            return await bot.send_video(chat_id, video, caption=caption, parse_mode=parse_mode)
        elif photo:
            return await bot.send_photo(chat_id, photo, caption=caption, parse_mode=parse_mode)
        elif document:
            return await bot.send_document(chat_id, document, caption=caption, parse_mode=parse_mode)
        else:
            return await bot.send_message(chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
    except Forbidden:
        logger.warning(f"Cannot send to {chat_id}")
        return None
    except Exception as e:
        logger.error(f"Error sending to {chat_id}: {e}")
        return None

async def is_user_joined(user_id):
    channels = get_channels()
    if not channels or not get_force_join_status():
        return True
    
    for ch in channels:
        try:
            member = await bot.get_chat_member(chat_id=f"@{ch}", user_id=user_id)
            if member.status in ['left', 'kicked']:
                return False
        except:
            return False
    return True

def convert_to_premium_html(text):
    result = text
    for emoji, emoji_id in PREMIUM_EMOJIS.items():
        result = result.replace(f"{{{emoji}}}", f'<tg-emoji emoji-id="{emoji_id}">{emoji}</tg-emoji>')
    return result

def create_join_button(channel_name):
    if USE_PREMIUM_EMOJI:
        return InlineKeyboardButton(
            text="Join Channel",
            url=f"https://t.me/{channel_name}",
            icon_custom_emoji_id=PREMIUM_EMOJIS["⭐"]
        )
    else:
        return InlineKeyboardButton(text="Join Channel", url=f"https://t.me/{channel_name}")

def create_claim_button():
    if USE_PREMIUM_EMOJI:
        return InlineKeyboardButton(
            text="Claim",
            callback_data="check_joined",
            icon_custom_emoji_id=PREMIUM_EMOJIS["🎁"]
        )
    else:
        return InlineKeyboardButton(text="Claim", callback_data="check_joined")

def create_admin_button(text, callback):
    return InlineKeyboardButton(text=text, callback_data=callback)

async def send_post(chat_id, edit_message_id=None):
    if not user_exists(chat_id):
        logger.warning(f"Skipping post to {chat_id}")
        return False
    
    post = get_post_content()
    post_type = post["post_type"]
    
    try:
        if post_type == "text":
            text = convert_to_premium_html(post["text_content"])
            if edit_message_id:
                await bot.edit_message_text(chat_id, edit_message_id, text, parse_mode='HTML')
            else:
                await safe_send_message(chat_id, text=text, parse_mode='HTML')
        
        elif post_type == "video":
            if edit_message_id:
                await bot.delete_message(chat_id, edit_message_id)
            caption = convert_to_premium_html(post["caption"]) if post["caption"] else None
            await safe_send_message(chat_id, video=post["file_id"], caption=caption, parse_mode='HTML')
        
        elif post_type == "photo":
            if edit_message_id:
                await bot.delete_message(chat_id, edit_message_id)
            caption = convert_to_premium_html(post["caption"]) if post["caption"] else None
            await safe_send_message(chat_id, photo=post["file_id"], caption=caption, parse_mode='HTML')
        
        elif post_type == "file":
            if edit_message_id:
                await bot.delete_message(chat_id, edit_message_id)
            caption = convert_to_premium_html(post["caption"]) if post["caption"] else None
            await safe_send_message(chat_id, document=post["file_id"], caption=caption, parse_mode='HTML')
        
        elif post_type == "mix":
            if edit_message_id:
                await bot.delete_message(chat_id, edit_message_id)
            text = convert_to_premium_html(post["text_content"])
            await safe_send_message(chat_id, text=text, parse_mode='HTML')
            if post["file_id"]:
                capt = post["caption"].split("|")[1] if "|" in post["caption"] else ""
                capt = convert_to_premium_html(capt)
                await safe_send_message(chat_id, photo=post["file_id"], caption=capt, parse_mode='HTML')
    except Exception as e:
        logger.error(f"Error sending post: {e}")
    
    return True

# ==================== FORCE JOIN PAGE PREVIEW (FIXED) ====================
async def show_force_join_page(chat_id):
    """Show force join page exactly as user would see"""
    channels = get_channels()
    
    logger.info(f"Showing force join page preview to admin {chat_id}")
    logger.info(f"Channels found: {channels}")
    
    if not channels:
        await bot.send_message(chat_id, "❌ No channels added yet!\n\nAdd channels from admin panel first.")
        return
    
    buttons = []
    row = []
    for i, ch in enumerate(channels):
        row.append(create_join_button(ch))
        if len(row) == 2 or i == len(channels) - 1:
            buttons.append(row)
            row = []
    
    buttons.append([create_claim_button()])
    
    msg = (
        f"<tg-emoji emoji-id=\"{PREMIUM_EMOJIS['⚠️']}\">⚠️</tg-emoji> <b>Access Restricted</b> <tg-emoji emoji-id=\"{PREMIUM_EMOJIS['⚠️']}\">⚠️</tg-emoji>\n\n"
        f"<tg-emoji emoji-id=\"{PREMIUM_EMOJIS['📢']}\">📢</tg-emoji> <b>Must Join All Channels To Use This Bot</b> <tg-emoji emoji-id=\"{PREMIUM_EMOJIS['📢']}\">📢</tg-emoji>"
    )
    
    await bot.send_message(chat_id, msg, reply_markup=InlineKeyboardMarkup(buttons), parse_mode='HTML')
    logger.info("Force join page preview sent")

# ==================== START COMMAND ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)
    
    if get_force_join_status() and get_channels():
        if not await is_user_joined(user_id):
            channels = get_channels()
            buttons = []
            row = []
            for i, ch in enumerate(channels):
                row.append(create_join_button(ch))
                if len(row) == 2 or i == len(channels) - 1:
                    buttons.append(row)
                    row = []
            buttons.append([create_claim_button()])
            
            msg = (
                f"<tg-emoji emoji-id=\"{PREMIUM_EMOJIS['⚠️']}\">⚠️</tg-emoji> <b>Access Restricted</b> <tg-emoji emoji-id=\"{PREMIUM_EMOJIS['⚠️']}\">⚠️</tg-emoji>\n\n"
                f"<tg-emoji emoji-id=\"{PREMIUM_EMOJIS['📢']}\">📢</tg-emoji> <b>Must Join All Channels To Use This Bot</b> <tg-emoji emoji-id=\"{PREMIUM_EMOJIS['📢']}\">📢</tg-emoji>"
            )
            
            await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(buttons), parse_mode='HTML')
            return
    
    await send_post(user_id)

async def check_joined(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if await is_user_joined(user_id):
        await send_post(user_id, query.message.message_id)
    else:
        await query.answer("Please join all channels first!", show_alert=True)

# ==================== ADMIN PANEL ====================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Unauthorized!")
        return
    
    buttons = [
        [create_admin_button("🔘 Force Join ON/OFF", "admin_force")],
        [create_admin_button("📋 Check Page", "admin_check_page")],
        [create_admin_button("➕ Add Channel", "admin_add_channel")],
        [create_admin_button("➖ Remove Channel", "admin_remove_channel")],
        [create_admin_button("📝 Text Post", "admin_text_post")],
        [create_admin_button("🎥 Video Post", "admin_video_post")],
        [create_admin_button("🖼️ Photo Post", "admin_photo_post")],
        [create_admin_button("📁 File Post", "admin_file_post")],
        [create_admin_button("🎨 Mix Post", "admin_mix_post")],
        [create_admin_button("📨 Broadcast", "admin_broadcast")],
        [create_admin_button("❓ Help", "admin_help")],
        [create_admin_button("📋 Show Channels", "admin_show_channels")],
        [create_admin_button("ℹ️ Status", "admin_status")],
    ]
    
    await update.message.reply_text("🔧 Admin Panel", reply_markup=InlineKeyboardMarkup(buttons))

# ==================== HELP SECTION ====================
async def help_section(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    help_text = """📖 *Premium Emoji Help*

*Available Shortcuts:*
{⭐} - Star Emoji (6269103435413459285)
{🎁} - Gift Emoji (6271652704662065458)  
{⚠️} - Warning Emoji (6269115585875939943)
{📢} - Announcement Emoji (6282567341842633593)

*HTML Format (Tap to copy):*

Left Side:
`<tg-emoji emoji-id="ID">⭐</tg-emoji> Your Text`

Right Side:
`Your Text <tg-emoji emoji-id="ID">⭐</tg-emoji>`

Both Sides:
`<tg-emoji emoji-id="ID">⭐</tg-emoji> Your Text <tg-emoji emoji-id="ID">⭐</tg-emoji>`

*Example:*
`Hello {⭐} World {🎁}`

Result: Hello ⭐ World 🎁

Tap on any code to copy!"""
    
    await query.edit_message_text(help_text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Exception: {context.error}")

# ==================== ADMIN CALLBACKS ====================
async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if user_id != ADMIN_ID:
        await query.edit_message_text("Unauthorized!")
        return
    
    data = query.data
    
    if data == "admin_force":
        current = get_force_join_status()
        set_force_join_status(not current)
        status = "ON ✅" if not current else "OFF ❌"
        await query.edit_message_text(f"Force Join is now {status}", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_check_page":
        await query.edit_message_text("🔄 Loading force join page preview...")
        await show_force_join_page(user_id)
        await query.delete_message()
    
    elif data == "admin_add_channel":
        if len(get_channels()) >= 40:
            await query.edit_message_text("Max 40 channels allowed!", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
        else:
            context.user_data['admin_action'] = 'add_channel'
            await query.edit_message_text("Send channel username (without @)\nExample: mychannel\n\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_remove_channel":
        channels = get_channels()
        if not channels:
            await query.edit_message_text("No channels!", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
            return
        buttons = [[create_admin_button(f"❌ @{ch}", f"remove_{ch}")] for ch in channels]
        buttons.append([create_admin_button("◀️ Back", "admin_back")])
        await query.edit_message_text("Select channel to remove:", reply_markup=InlineKeyboardMarkup(buttons))
    
    elif data.startswith("remove_"):
        ch = data.replace("remove_", "")
        remove_channel(ch)
        await query.edit_message_text(f"Removed @{ch}", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_text_post":
        context.user_data['admin_action'] = 'text_post'
        await query.edit_message_text("📝 Send your text message\n\n💡 Use {⭐} for premium emojis\n\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_video_post":
        context.user_data['admin_action'] = 'video_post'
        await query.edit_message_text("🎥 Send video file then caption\n\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_photo_post":
        context.user_data['admin_action'] = 'photo_post'
        await query.edit_message_text("🖼️ Send photo then caption\n\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_file_post":
        context.user_data['admin_action'] = 'file_post'
        await query.edit_message_text("📁 Send file then caption\n\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_mix_post":
        context.user_data['admin_action'] = 'mix_post_text'
        await query.edit_message_text("🎨 Mix Post - Step 1/3\n\nSend text message\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_broadcast":
        context.user_data['admin_action'] = 'broadcast'
        await query.edit_message_text("📨 Send broadcast message\n\n💡 Use {⭐} for premium emojis\n\nSend /cancel to cancel", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_help":
        await help_section(update, context)
    
    elif data == "admin_show_channels":
        channels = get_channels()
        if channels:
            text = "📢 Your Channels ({}/40):\n\n".format(len(channels)) + "\n".join([f"• @{ch}" for ch in channels])
        else:
            text = "❌ No channels added"
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_status":
        channels = get_channels()
        force_status = "ON ✅" if get_force_join_status() else "OFF ❌"
        users_count = len(get_all_users())
        post = get_post_content()
        text = f"🤖 Bot Status\n\n🔘 Force Join: {force_status}\n📢 Channels: {len(channels)}/40\n👥 Users: {users_count}\n📝 Post Type: {post['post_type'].upper()}"
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
    
    elif data == "admin_back":
        buttons = [
            [create_admin_button("🔘 Force Join ON/OFF", "admin_force")],
            [create_admin_button("📋 Check Page", "admin_check_page")],
            [create_admin_button("➕ Add Channel", "admin_add_channel")],
            [create_admin_button("➖ Remove Channel", "admin_remove_channel")],
            [create_admin_button("📝 Text Post", "admin_text_post")],
            [create_admin_button("🎥 Video Post", "admin_video_post")],
            [create_admin_button("🖼️ Photo Post", "admin_photo_post")],
            [create_admin_button("📁 File Post", "admin_file_post")],
            [create_admin_button("🎨 Mix Post", "admin_mix_post")],
            [create_admin_button("📨 Broadcast", "admin_broadcast")],
            [create_admin_button("❓ Help", "admin_help")],
            [create_admin_button("📋 Show Channels", "admin_show_channels")],
            [create_admin_button("ℹ️ Status", "admin_status")],
        ]
        await query.edit_message_text("🔧 Admin Panel", reply_markup=InlineKeyboardMarkup(buttons))

# ==================== MEDIA HANDLER ====================
async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        return
    
    action = context.user_data.get('admin_action')
    
    if update.message.text and update.message.text == "/cancel":
        context.user_data['admin_action'] = None
        await update.message.reply_text("❌ Cancelled", reply_markup=InlineKeyboardMarkup([[create_admin_button("◀️ Back", "admin_back")]]))
        return
    
    if action == 'add_channel' and update.message.text:
        if len(get_channels()) >= 40:
            await update.message.reply_text("Max 40 channels reached!")
        else:
            add_channel(update.message.text)
            await update.message.reply_text(f"✅ Added @{update.message.text}")
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))
    
    elif action == 'text_post' and update.message.text:
        set_text_post(update.message.text)
        preview = convert_to_premium_html(update.message.text)
        await update.message.reply_text(f"✅ Text Post Updated!\n\nPreview:\n{preview}", parse_mode='HTML')
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))
    
    elif action == 'video_post' and update.message.video:
        set_video_post(update.message.video.file_id, update.message.caption or "")
        await update.message.reply_text(f"✅ Video Post Updated!")
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))
    
    elif action == 'photo_post' and update.message.photo:
        set_photo_post(update.message.photo[-1].file_id, update.message.caption or "")
        await update.message.reply_text(f"✅ Photo Post Updated!")
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))
    
    elif action == 'file_post' and update.message.document:
        set_file_post(update.message.document.file_id, update.message.document.file_name, update.message.caption or "")
        await update.message.reply_text(f"✅ File Post Updated!")
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))
    
    elif action == 'mix_post_text' and update.message.text:
        context.user_data['mix_text'] = update.message.text
        context.user_data['admin_action'] = 'mix_post_media'
        await update.message.reply_text("Step 2/3 - Send Photo or Video\n\nSend /cancel to cancel")
    
    elif action == 'mix_post_media' and (update.message.photo or update.message.video):
        file_type = "photo" if update.message.photo else "video"
        file_id = update.message.photo[-1].file_id if update.message.photo else update.message.video.file_id
        context.user_data['mix_file_id'] = file_id
        context.user_data['mix_file_type'] = file_type
        context.user_data['mix_caption'] = update.message.caption or ""
        context.user_data['admin_action'] = 'mix_post_preview'
        await update.message.reply_text("Step 3/3 - Send caption (optional)\n\nOr type 'skip'\nSend /cancel to cancel")
    
    elif action == 'mix_post_preview':
        caption = update.message.text if update.message.text != 'skip' else ""
        set_mix_post(
            context.user_data.get('mix_text', ''),
            context.user_data.get('mix_file_id', ''),
            context.user_data.get('mix_file_type', 'photo'),
            caption
        )
        await update.message.reply_text(f"✅ Mix Post Updated!")
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))
    
    elif action == 'broadcast' and update.message.text:
        broadcast_html = convert_to_premium_html(update.message.text)
        users = get_all_users()
        success = 0
        for uid in users:
            try:
                await bot.send_message(uid, broadcast_html, parse_mode='HTML')
                success += 1
            except:
                pass
        await update.message.reply_text(f"✅ Broadcast sent to {success}/{len(users)} users")
        context.user_data['admin_action'] = None
        await update.message.reply_text("Admin Panel:", reply_markup=InlineKeyboardMarkup([[create_admin_button("🔧 Open", "admin_back")]]))

# ==================== MAIN ====================
def main():
    init_db()
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CallbackQueryHandler(check_joined, pattern="check_joined"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern="^(admin_|remove_)"))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_media))
    app.add_error_handler(error_handler)
    
    print("=" * 50)
    print("🤖 BOT STARTED!")
    print("=" * 50)
    print(f"👑 Admin ID: {ADMIN_ID}")
    print(f"🔘 Force Join: {'ON ✅' if get_force_join_status() else 'OFF ❌'}")
    print(f"📢 Channels: {get_channels()}")
    print(f"👥 Users: {len(get_all_users())}")
    print("=" * 50)
    print("📱 Commands:")
    print("  /start  - User start")
    print("  /admin  - Admin panel")
    print("=" * 50)
    print("📋 'Check Page' button will show force join page preview")
    print("=" * 50)

    app.run_polling()

if __name__ == "__main__":
    main()
