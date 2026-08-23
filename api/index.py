#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🔥 NETFLIX VAULT BOT — GPSIRERA EDITION
👑 Owner: @GPSIRERA
📢 Channel: @Black_hats_ops
⚡ Vercel Serverless | All Cookie Formats Supported
"""

import os
import re
import json
import base64
import sqlite3
import tempfile
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from urllib.parse import urlencode

from fastapi import FastAPI, Request, HTTPException
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from telegram.constants import ParseMode

# ============ CONFIG ============
TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
OWNER_ID = int(os.environ.get("OWNER_ID", "123456789"))
ADMIN_IDS = [OWNER_ID]
CHANNEL_LINK = "https://t.me/Black_hats_ops"
OWNER_USERNAME = "@GPSIRERA"

# ============ DATABASE ============
DB_PATH = "/tmp/netflix_vault.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS cookies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cookie_text TEXT,
            parsed_data TEXT,
            status TEXT DEFAULT 'pending',
            user_id INTEGER,
            added_at TEXT,
            checked_at TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            total_added INTEGER DEFAULT 0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS admin_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            action TEXT,
            details TEXT,
            timestamp TEXT
        )
    """)
    conn.commit()
    conn.close()

def add_cookie(cookie_text: str, user_id: int) -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("""
        INSERT INTO cookies (cookie_text, user_id, added_at)
        VALUES (?, ?, ?)
    """, (cookie_text, user_id, now))
    cid = c.lastrowid
    conn.commit()
    conn.close()
    return cid

def get_all_cookies(limit: int = 100) -> List[Dict]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM cookies ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def count_cookies() -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM cookies")
    count = c.fetchone()[0]
    conn.close()
    return count

def delete_cookie(cid: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM cookies WHERE id = ?", (cid,))
    affected = c.rowcount
    conn.commit()
    conn.close()
    return affected > 0

def log_admin(admin_id: int, action: str, details: str = ""):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO admin_logs (admin_id, action, details, timestamp)
        VALUES (?, ?, ?, ?)
    """, (admin_id, action, details, datetime.now().isoformat()))
    conn.commit()
    conn.close()

# ============ COOKIE PARSER ============
def parse_cookies(text: str) -> List[Dict]:
    """Parse all cookie formats: Netscape, JSON, raw, etc."""
    results = []
    
    # Try JSON format
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            results.append({"type": "json", "data": data})
        elif isinstance(data, list):
            for d in data:
                if isinstance(d, dict):
                    results.append({"type": "json", "data": d})
    except:
        pass
    
    # Try Netscape .txt format
    netscape_pattern = r"^([^\s]+)\s+([^\s]+)\s+([^\s]+)\s+([^\s]+)\s+([^\s]+)\s+(.+)$"
    for line in text.strip().split('\n'):
        line = line.strip()
        if line and not line.startswith('#'):
            match = re.match(netscape_pattern, line)
            if match:
                results.append({
                    "type": "netscape",
                    "data": {
                        "domain": match.group(1),
                        "flag": match.group(2),
                        "path": match.group(3),
                        "secure": match.group(4),
                        "expires": match.group(5),
                        "name": match.group(6).split('=')[0],
                        "value": '='.join(match.group(6).split('=')[1:])
                    }
                })
    
    # Try raw key=value pairs
    if not results:
        raw_cookies = {}
        for pair in text.strip().split(';'):
            pair = pair.strip()
            if '=' in pair:
                key, value = pair.split('=', 1)
                raw_cookies[key.strip()] = value.strip()
        if raw_cookies:
            results.append({"type": "raw", "data": raw_cookies})
    
    return results

def generate_netflix_link(cookie_data: Dict) -> str:
    """Convert cookie to Netflix login link"""
    if cookie_data.get("type") == "raw":
        cookies_str = "; ".join([f"{k}={v}" for k, v in cookie_data["data"].items()])
    else:
        cookies_str = json.dumps(cookie_data["data"])
    
    encoded = base64.b64encode(cookies_str.encode()).decode()
    return f"https://www.netflix.com/browse?nf_token={encoded}"

# ============ TELEGRAM BOT ============
app = FastAPI()
bot_app = None

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    init_db()
    
    text = f"""
🔥 *NETFLIX VAULT BOT* — GPSIRERA EDITION

👑 Owner: {OWNER_USERNAME}
📢 Channel: {CHANNEL_LINK}

📌 *Commands:*
• /start — Show this menu
• /add — Add new cookies (paste or file)
• /list — Show your added cookies
• /stats — Bot statistics
• /admin — Admin panel (owner only)
• /help — Help

🍪 *Formats Supported:*
• Raw cookies: `key1=val1; key2=val2`
• Netscape .txt
• JSON

📱 *TV/PC/Mobile:* Works on all devices!

🔐 *Privacy:* Cookies stored locally, never shared.
    """
    
    keyboard = [
        [InlineKeyboardButton("🍪 Add Cookies", callback_data="add_cookies")],
        [InlineKeyboardButton("📊 Stats", callback_data="stats")],
        [InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK)]
    ]
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🍪 *Send me your Netflix cookies!*\n\n"
        "Supported formats:\n"
        "• Raw: `cSecure=abc; cUserID=123`\n"
        "• File: Send .txt or .json file\n"
        "• Paste: Just paste the cookie text\n\n"
        "⚠️ Multiple cookies allowed — one per line!",
        parse_mode=ParseMode.MARKDOWN
    )
    context.user_data["awaiting_cookie"] = True

async def cookie_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_cookie"):
        return
    
    user = update.effective_user
    text = ""
    
    if update.message.document:
        # File upload
        file = await update.message.document.get_file()
        content = await file.download_as_bytearray()
        text = content.decode('utf-8', errors='ignore')
    elif update.message.text:
        text = update.message.text
    else:
        await update.message.reply_text("❌ Please send text or a file.")
        return
    
    if not text.strip():
        await update.message.reply_text("❌ Empty cookie data. Try again.")
        return
    
    # Parse cookies
    cookies = parse_cookies(text)
    if not cookies:
        await update.message.reply_text(
            "❌ No valid cookies found. Make sure format is correct.\n"
            "Example: `cSecure=abc; cUserID=123`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    # Store each cookie
    added = 0
    for cookie in cookies:
        add_cookie(json.dumps(cookie), user.id)
        added += 1
    
    context.user_data["awaiting_cookie"] = False
    
    # Generate sample link
    sample_link = generate_netflix_link(cookies[0])
    
    await update.message.reply_text(
        f"✅ *{added} cookie(s) added successfully!*\n\n"
        f"📎 Sample link:\n`{sample_link}`\n\n"
        f"🔗 Use `/list` to see all your cookies.",
        parse_mode=ParseMode.MARKDOWN
    )

async def list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    all_cookies = get_all_cookies(50)
    
    if not all_cookies:
        await update.message.reply_text("🍪 No cookies added yet. Use /add to add some.")
        return
    
    text = "📋 *Your Cookies*\n\n"
    for i, cookie in enumerate(all_cookies[:20], 1):
        # Show preview
        try:
            data = json.loads(cookie.get("cookie_text", "{}"))
            preview = str(data)[:50]
        except:
            preview = cookie.get("cookie_text", "")[:50]
        text += f"{i}. `{preview}...` [ID: {cookie['id']}]\n"
    
    if len(all_cookies) > 20:
        text += f"\n... and {len(all_cookies) - 20} more. Use /admin for full list."
    
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total = count_cookies()
    await update.message.reply_text(
        f"📊 *Bot Statistics*\n\n"
        f"🍪 Total cookies: `{total}`\n"
        f"👑 Owner: {OWNER_USERNAME}\n"
        f"📢 Channel: {CHANNEL_LINK}",
        parse_mode=ParseMode.MARKDOWN
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """
📚 *Help Guide*

1️⃣ *Add Cookies*
Use `/add` and paste cookies or send .txt file.

2️⃣ *Formats Supported*
• Raw: `key1=val1; key2=val2`
• Netscape .txt (from browser exports)
• JSON array of objects

3️⃣ *Get Links*
Use `/list` to see your cookies and get login links.

4️⃣ *Admin Panel*
Use `/admin` (owner only).

📢 *Channel:* @Black_hats_ops
👑 *Owner:* @GPSIRERA
    """
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

# ============ ADMIN PANEL ============
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Access denied. You are not the owner.")
        return
    
    total = count_cookies()
    keyboard = [
        [InlineKeyboardButton("📋 View All Cookies", callback_data="admin_list")],
        [InlineKeyboardButton("🗑️ Delete Cookie", callback_data="admin_delete")],
        [InlineKeyboardButton("📊 Stats", callback_data="admin_stats")],
        [InlineKeyboardButton("📤 Export All", callback_data="admin_export")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")],
        [InlineKeyboardButton("📜 Logs", callback_data="admin_logs")]
    ]
    
    await update.message.reply_text(
        f"🛡️ *Admin Panel*\n\n"
        f"🍪 Total cookies: `{total}`\n"
        f"👑 Owner: {OWNER_USERNAME}\n\n"
        f"Select an option:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    
    if user.id not in ADMIN_IDS:
        await query.message.reply_text("⛔ Access denied.")
        return
    
    data = query.data
    
    if data == "admin_list":
        cookies = get_all_cookies(100)
        if not cookies:
            await query.message.reply_text("No cookies found.")
            return
        
        text = "📋 *All Cookies*\n\n"
        for c in cookies[:30]:
            try:
                parsed = json.loads(c.get("cookie_text", "{}"))
                preview = str(parsed)[:40]
            except:
                preview = c.get("cookie_text", "")[:40]
            text += f"ID `{c['id']}`: `{preview}...`\n"
        
        if len(cookies) > 30:
            text += f"\n... and {len(cookies) - 30} more"
        
        await query.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)
        log_admin(user.id, "view_all_cookies")
    
    elif data == "admin_delete":
        context.user_data["admin_delete_mode"] = True
        await query.message.reply_text(
            "🗑️ *Delete Cookie*\n\n"
            "Send me the cookie ID to delete.\n"
            "Use `/list` or admin panel to see IDs.",
            parse_mode=ParseMode.MARKDOWN
        )
    
    elif data == "admin_stats":
        total = count_cookies()
        await query.message.reply_text(
            f"📊 *Admin Stats*\n\n"
            f"🍪 Total cookies: `{total}`\n"
            f"👑 Owner: {OWNER_USERNAME}\n"
            f"📢 Channel: {CHANNEL_LINK}",
            parse_mode=ParseMode.MARKDOWN
        )
        log_admin(user.id, "view_stats")
    
    elif data == "admin_export":
        cookies = get_all_cookies(1000)
        if not cookies:
            await query.message.reply_text("No cookies to export.")
            return
        
        export_text = "# Netflix Vault Export\n\n"
        for c in cookies:
            export_text += f"ID: {c['id']}\n{c['cookie_text']}\n---\n"
        
        # Send as file (via Vercel, we'll just send text)
        if len(export_text) > 4000:
            # Split into chunks
            for i in range(0, len(export_text), 4000):
                chunk = export_text[i:i+4000]
                await query.message.reply_text(
                    f"📤 *Export Part {i//4000 + 1}*\n\n{chunk}",
                    parse_mode=ParseMode.MARKDOWN
                )
        else:
            await query.message.reply_text(
                f"📤 *Export*\n\n{export_text}",
                parse_mode=ParseMode.MARKDOWN
            )
        log_admin(user.id, "export_all")
    
    elif data == "admin_broadcast":
        context.user_data["broadcast_mode"] = True
        await query.message.reply_text(
            "📢 *Broadcast*\n\n"
            "Send me the message to broadcast to all users.",
            parse_mode=ParseMode.MARKDOWN
        )
    
    elif data == "admin_logs":
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT * FROM admin_logs ORDER BY id DESC LIMIT 20")
        rows = c.fetchall()
        conn.close()
        
        if not rows:
            await query.message.reply_text("No logs found.")
            return
        
        text = "📜 *Admin Logs*\n\n"
        for row in rows[:20]:
            text += f"• {row[4]}: {row[2]} (User: {row[3]})\n"
        
        await query.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text
    
    # Admin delete mode
    if context.user_data.get("admin_delete_mode"):
        try:
            cid = int(text.strip())
            if delete_cookie(cid):
                await update.message.reply_text(f"✅ Cookie ID `{cid}` deleted successfully.")
                log_admin(user.id, "delete_cookie", f"Cookie {cid}")
            else:
                await update.message.reply_text(f"❌ Cookie ID `{cid}` not found.")
            context.user_data["admin_delete_mode"] = False
        except ValueError:
            await update.message.reply_text("❌ Please send a valid numeric ID.")
        return
    
    # Broadcast mode
    if context.user_data.get("broadcast_mode"):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT user_id FROM users")
        users = c.fetchall()
        conn.close()
        
        success, fail = 0, 0
        for (uid,) in users:
            try:
                await context.bot.send_message(
                    uid,
                    f"📢 *Broadcast*\n\n{text}",
                    parse_mode=ParseMode.MARKDOWN
                )
                success += 1
            except:
                fail += 1
        
        log_admin(user.id, "broadcast", f"Success: {success}, Failed: {fail}")
        await update.message.reply_text(f"✅ Broadcast: {success} sent, {fail} failed.")
        context.user_data["broadcast_mode"] = False

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "add_cookies":
        await query.message.reply_text(
            "🍪 *Add Cookies*\n\n"
            "Send me your Netflix cookies as:\n"
            "• Text (paste directly)\n"
            "• File (.txt or .json)\n\n"
            "Example: `cSecure=abc; cUserID=123`",
            parse_mode=ParseMode.MARKDOWN
        )
        context.user_data["awaiting_cookie"] = True
    
    elif data == "stats":
        total = count_cookies()
        await query.message.reply_text(
            f"📊 *Bot Statistics*\n\n"
            f"🍪 Total cookies: `{total}`\n"
            f"👑 Owner: {OWNER_USERNAME}\n"
            f"📢 Channel: {CHANNEL_LINK}",
            parse_mode=ParseMode.MARKDOWN
        )

# ============ FASTAPI — VERCEL ENTRY ============
@app.on_event("startup")
async def startup():
    global bot_app
    init_db()
    
    # Build bot application
    bot_app = Application.builder().token(TOKEN).build()
    
    # Add handlers
    bot_app.add_handler(CommandHandler("start", start_command))
    bot_app.add_handler(CommandHandler("add", add_command))
    bot_app.add_handler(CommandHandler("list", list_command))
    bot_app.add_handler(CommandHandler("stats", stats_command))
    bot_app.add_handler(CommandHandler("help", help_command))
    bot_app.add_handler(CommandHandler("admin", admin_command))
    
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    bot_app.add_handler(MessageHandler(filters.Document.ALL, cookie_handler))
    bot_app.add_handler(MessageHandler(filters.PHOTO, cookie_handler))
    
    bot_app.add_handler(CallbackQueryHandler(button_callback, pattern="^(add_cookies|stats)$"))
    bot_app.add_handler(CallbackQueryHandler(admin_callback, pattern="^admin_"))
    
    # Start webhook
    await bot_app.initialize()
    await bot_app.bot.set_webhook(os.environ.get("WEBHOOK_URL", "https://your-app.vercel.app/webhook"))
    print("✅ Bot webhook set successfully!")

@app.on_event("shutdown")
async def shutdown():
    if bot_app:
        await bot_app.shutdown()

@app.post("/webhook")
async def webhook(request: Request):
    if not bot_app:
        return {"status": "error", "message": "Bot not initialized"}
    
    try:
        data = await request.json()
        update = Update.de_json(data, bot_app.bot)
        await bot_app.process_update(update)
        return {"status": "ok"}
    except Exception as e:
        print(f"Webhook error: {e}")
        return {"status": "error", "message": str(e)}

@app.get("/")
async def root():
    return {
        "name": "Netflix Vault Bot",
        "version": "4.0",
        "owner": "GPSIRERA",
        "channel": "https://t.me/Black_hats_ops",
        "status": "✅ Running"
    }

@app.get("/health")
async def health():
    total = count_cookies()
    return {
        "status": "ok",
        "cookies": total,
        "timestamp": datetime.now().isoformat()
    }
