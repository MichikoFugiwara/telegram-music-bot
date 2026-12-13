# Copyright (c) 2025  <MichikoFugiwara>
# Location: Supaul, Bihar
#
# All rights reserved.
#
# This code is the intellectual property of .
# You are not allowed to copy, modify, redistribute, or use this
# code for commercial or personal projects without explicit permission.
#
# Allowed:
# - Forking for personal learning
# - Submitting improvements via pull requests
#
# Not Allowed:
# - Claiming this code as your own
# - Re-uploading without credit or permission
# - Selling or using commercially
#
# Contact for permissions:
# Email: badboy809075@gmail.com


from pyrogram import filters
from pyrogram.types import Message

from ShrutiMusic import app
from ShrutiMusic.core.call import Nand
from ShrutiMusic.utils.database import set_loop
from ShrutiMusic.utils.decorators import AdminRightsCheck
from ShrutiMusic.utils.inline import close_markup
from config import BANNED_USERS


@app.on_message(
    filters.command(["end", "stop", "cend", "cstop"]) & filters.group & ~BANNED_USERS
)
@AdminRightsCheck
async def stop_music(cli, message: Message, _, chat_id):
    if not len(message.command) == 1:
        return
    await Nand.stop_stream(chat_id)
    await set_loop(chat_id, 0)
    await message.reply_text(
        _["admin_5"].format(message.from_user.mention), reply_markup=close_markup(_)
    )


# ©️ Copyright Reserved - @MichikoFugiwara  

# ===========================================
# ©️ 2025  (aka @MichikoFugiwara)
# 🔗 GitHub : https://github.com/MichikoFugiwara/telegram-music-bot
# 📢 Telegram Channel : https://t.me/Nina_Music_bot
# ===========================================


# ❤️ Love From Nina_Music_bot 
