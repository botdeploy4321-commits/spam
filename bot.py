# bot.py
import os
import asyncio
import time
import random
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError, FloodWaitError
from config import *

# ════════════════════════════════════════════
#  ⚠️ APNE .raid MESSAGES YAHAN ADD KAREIN
# ════════════════════════════════════════════
RAID_MESSAGES = [
,
]

# ════════════════════════════════════════════
#  OWNER
# ════════════════════════════════════════════
OWNER_ID = 7790607144

# ════════════════════════════════════════════
#  CONTROLLERS
# ════════════════════════════════════════════
class SpamController:
    def __init__(self):
        self.loops = []
        self.running = False
        self.stop_flag = False
        self.speed = 1.0
        self.total_sent = 0
        self.start_time = None

    def add_loop(self, chat_id, target, message):
        self.loops.append({'chat_id': chat_id, 'target': target, 'message': message, 'count': 0})
        return len(self.loops)

    def clear(self):
        self.loops = []

    def stop(self):
        self.stop_flag = True
        self.running = False


class RaidController:
    def __init__(self):
        self.running = False
        self.stop_flag = False
        self.total_sent = 0
        self.speed = 1.0

    def stop(self):
        self.stop_flag = True
        self.running = False


spam = SpamController()
raid = RaidController()
user_states = {}

# ════════════════════════════════════════════
#  BOT MANAGER (login entry)
# ════════════════════════════════════════════
if not os.path.exists(SESSION_DIR):
    os.makedirs(SESSION_DIR)

bot_session_path = os.path.join(SESSION_DIR, "bot_manager_session")
bot = TelegramClient(bot_session_path, API_ID, API_HASH, timeout=30)


@bot.on(events.NewMessage(pattern=r"^\/start$"))
async def start_login(event):
    if not event.is_private:
        return
    user_states[event.sender_id] = {"step": "awaiting_phone"}
    await event.respond(
        "👋 **Welcome!**\n\n"
        "Apna **phone number** country code ke saath bhejein (jaise `+919876543210`)."
    )


@bot.on(events.NewMessage)
async def login_sequence(event):
    if not event.is_private or event.text.startswith("/start"):
        return

    user_id = event.sender_id
    state = user_states.get(user_id)
    if not state:
        return

    step = state["step"]

    if step == "awaiting_phone":
        phone = event.text.strip()
        if not phone.startswith("+") or len(phone) < 8:
            await event.respond("❌ `+` ke saath valid number bhejein (country code ke saath).")
            return
        state["phone"] = phone
        await event.respond("⏳ Code request kar rahe hain...")
        try:
            session_path = os.path.join(SESSION_DIR, f"user_{user_id}.session")
            client = TelegramClient(session_path, API_ID, API_HASH)
            await client.connect()
            if await client.is_user_authorized():
                await event.respond("✅ Pehle se logged in. Bot start ho raha hai...")
                asyncio.create_task(run_userbot(client, user_id))
                del user_states[user_id]
                return
            sent = await client.send_code_request(phone)
            state["client"] = client
            state["phone_code_hash"] = sent.phone_code_hash
            state["step"] = "awaiting_code"
            await event.respond("📨 Code bhej diya. Enter karein (spaces jaise `1 2 3 4 5` bhi chalega).")
        except Exception as e:
            await event.respond(f"❌ Fail: `{e}`\n/start dobara.")
            user_states.pop(user_id, None)

    elif step == "awaiting_code":
        code = event.text.strip().replace(" ", "").replace("-", "")
        if not code.isdigit():
            await event.respond("❌ Sirf digits (spaces allowed). Dobara try karein.")
            return
        client = state["client"]
        await event.respond("⏳ Verify kar rahe hain...")
        try:
            await client.sign_in(phone=state["phone"], code=code, phone_code_hash=state["phone_code_hash"])
            await event.respond("🎉 Login successful! Bot start ho raha hai.")
            asyncio.create_task(run_userbot(client, user_id))
            del user_states[user_id]
        except SessionPasswordNeededError:
            state["step"] = "awaiting_password"
            await event.respond("🔐 Two-step password chahiye. Apna password bhejein.")
        except Exception as e:
            await event.respond(f"❌ Verify fail: `{e}`\n/start dobara.")
            user_states.pop(user_id, None)

    elif step == "awaiting_password":
        password = event.text.strip()
        client = state["client"]
        await event.respond("⏳ Password verify kar rahe hain...")
        try:
            await client.sign_in(password=password)
            await event.respond("🎉 Login successful! Bot start ho raha hai.")
            asyncio.create_task(run_userbot(client, user_id))
            del user_states[user_id]
        except Exception as e:
            await event.respond(f"❌ Password galat: `{e}`\n/start dobara.")
            user_states.pop(user_id, None)


# ════════════════════════════════════════════
#  COMMANDS (7 ab — .logout add hua)
# ════════════════════════════════════════════
def add_commands(user_client, owner_id):

    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.help$"))
    async def cmd_help(event):
        await event.edit(
            "📖 **Commands**\n"
            "`.spam @user msg` / `.spam msg` — current chat mein spam\n"
            "`.raid <count>` — kisi message ko **reply** karein, bot usi message ka reply karke random msg <count> baar bhejega\n"
            "`.speed <sec>` — `.spam` aur `.raid` dono ke liye interval (0.01 se 10)\n"
            "`.stop` — sab kuch band\n"
            "`.ping` — latency\n"
            "`.logout` — is account se bot logout kar dega\n"
            "`.help` — yeh menu\n"
            f"⚡ speed: {spam.speed}s\n"
            f"👑 Owner ID: `{OWNER_ID}`"
        )

    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.ping$"))
    async def cmd_ping(event):
        s = time.time()
        msg = await event.edit("🏓 ...")
        ms = round((time.time() - s) * 1000)
        await msg.edit(
            f"🏓 **Pong** `{ms}ms`\n"
            f"⚡ speed `{spam.speed}s`\n"
            f"📊 spam: {spam.total_sent} | raid: {raid.total_sent}"
        )

    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.stop$"))
    async def cmd_stop(event):
        spam.stop()
        spam.clear()
        raid.stop()
        await event.edit("🛑 **Sab band.**")

    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.speed(?: |$)"))
    async def cmd_speed(event):
        parts = event.text.split()
        if len(parts) < 2:
            await event.edit(f"⚠️ `.speed 0.5` (abhi {spam.speed}s, min 0.01, max 10)")
            return
        try:
            v = float(parts[1])
            if v < 0.01 or v > 10:
                await event.edit("⚠️ 0.01 – 10 seconds ke beech.")
                return
            spam.speed = v
            raid.speed = v
            await event.edit(f"⚡ Speed = `{v}s`")
        except ValueError:
            await event.edit("❌ Number sahi nahi.")

    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.spam(?: |$)"))
    async def cmd_spam(event):
        try:
            chat = await event.get_chat()
            parts = event.text.split(maxsplit=1)
            if len(parts) < 2:
                await event.edit("⚠️ `.spam @user msg` ya `.spam msg`")
                return
            full = parts[1].strip()
            w = full.split()
            if w and w[0].startswith("@"):
                target, msg = w[0], " ".join(w[1:])
                if not msg:
                    await event.edit("⚠️ @ ke baad message likhein.")
                    return
            else:
                target, msg = None, full
            n = spam.add_loop(chat.id, target, msg)
            await event.edit(f"♾️ **Spam #{n} add hua**\n📢 {target or '(none)'}\n📝 `{msg[:50]}`")
            if not spam.running:
                asyncio.create_task(spam_engine(user_client))
        except Exception as e:
            await event.edit(f"❌ {e}")

    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.raid(?: |$)"))
    async def cmd_raid(event):
        try:
            parts = event.text.split()
            if len(parts) < 2:
                await event.edit("⚠️ Kisi message ko **reply** karke `.raid 100` bhejein.")
                return
            count = int(parts[1])
            if count < 1:
                await event.edit("⚠️ Count kam se kam 1.")
                return

            if not event.is_reply:
                await event.edit("⚠️ Pehle kisi message ko **reply** karein, phir `.raid 100` bhejein.")
                return

            reply_msg = await event.get_reply_message()
            target = await user_client.get_entity(reply_msg.sender_id)

            if not RAID_MESSAGES:
                await event.edit("⚠️ `RAID_MESSAGES` list khaali hai.")
                return

            await event.edit(
                f"🔴 **Raid shuru**\n"
                f"🎯 {target.first_name or target.id} ke message ka reply\n"
                f"🔢 {count} messages\n"
                f"⚡ {raid.speed}s"
            )

            asyncio.create_task(
                raid_engine(user_client, event.chat_id, target, reply_msg.id, count)
            )
        except ValueError:
            await event.edit("❌ Number sahi nahi.")
        except Exception as e:
            await event.edit(f"❌ {e}")

    # ✅ NAYA: .logout command
    @user_client.on(events.NewMessage(outgoing=True, pattern=r"^\.logout$"))
    async def cmd_logout(event):
        try:
            await event.edit("🔓 **Logout ho raha hai...**")
            session_file = f"{SESSION_DIR}/user_{owner_id}.session"

            # Pehle running processes band karo
            spam.stop()
            spam.clear()
            raid.stop()

            # Telegram se logout
            try:
                await user_client.log_out()
            except Exception:
                pass

            # Session file delete karo
            try:
                if os.path.exists(session_file):
                    os.remove(session_file)
                journal = session_file + "-journal"
                if os.path.exists(journal):
                    os.remove(journal)
            except Exception as e:
                print(f"⚠️ Session delete error: {e}")

            await event.edit(
                "✅ **Logout successful!**\n\n"
                "Aapka session terminate ho gaya hai.\n"
                "Dobara login karne ke liye control bot ko `/start` bhejein."
            )
        except Exception as e:
            await event.edit(f"❌ Logout error: {e}")


# ════════════════════════════════════════════
#  ENGINES
# ════════════════════════════════════════════
async def spam_engine(user_client):
    if spam.running:
        return
    spam.running = True
    spam.stop_flag = False
    spam.start_time = time.time()
    i = 0
    while spam.running and not spam.stop_flag:
        try:
            if not spam.loops:
                await asyncio.sleep(1)
                continue
            if i >= len(spam.loops):
                i = 0
            cur = spam.loops[i]
            final = f"{cur['target']} {cur['message']}" if cur["target"] else cur["message"]
            try:
                await user_client.send_message(cur["chat_id"], final)
                spam.total_sent += 1
                cur["count"] += 1
            except FloodWaitError as e:
                await asyncio.sleep(e.seconds)
                continue
            except Exception:
                pass
            i += 1
            await asyncio.sleep(spam.speed)
        except Exception:
            await asyncio.sleep(1)
    spam.running = False


async def raid_engine(user_client, chat_id, target, reply_to_id, count):
    if raid.running:
        return
    raid.running = True
    raid.stop_flag = False
    sent = 0
    target_name = getattr(target, "first_name", None) or str(getattr(target, "id", ""))

    while sent < count and not raid.stop_flag:
        try:
            msg = random.choice(RAID_MESSAGES)
            await user_client.send_message(
                chat_id,
                f"{target_name} {msg}".strip(),
                reply_to=reply_to_id
            )
            raid.total_sent += 1
            sent += 1
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds)
        except Exception:
            pass
        await asyncio.sleep(raid.speed)
    raid.running = False


async def run_userbot(user_client, owner_id):
    try:
        me = await user_client.get_me()
        print(f"✅ Userbot online: {me.first_name} ({me.id})")
        add_commands(user_client, owner_id)
        try:
            await user_client.send_message("me", f"✅ Bot start. Owner ID: {OWNER_ID}\n`.help` dekhein.")
        except Exception:
            pass
        await user_client.run_until_disconnected()
    except Exception as e:
        print(f"❌ Userbot error: {e}")


# ════════════════════════════════════════════
#  LAUNCH
# ════════════════════════════════════════════
async def main():
    print("🚀 Bot Manager start ho raha hai...")
    await bot.start(bot_token=BOT_TOKEN)
    print(f"🤖 Online. Owner ID: {OWNER_ID}. /start bhejein.")
    await bot.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
