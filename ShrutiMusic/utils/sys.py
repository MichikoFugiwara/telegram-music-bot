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


import time

import psutil

from ShrutiMusic.misc import _boot_
from ShrutiMusic.utils.formatters import get_readable_time


async def bot_sys_stats():
    bot_uptime = int(time.time() - _boot_)
    UP = f"{get_readable_time(bot_uptime)}"
    CPU = f"{psutil.cpu_percent(interval=0.5)}%"
    RAM = f"{psutil.virtual_memory().percent}%"
    DISK = f"{psutil.disk_usage('/').percent}%"
    return UP, CPU, RAM, DISK


# ©️ Copyright Reserved - @MichikoFugiwara  

# ===========================================
# ©️ 2025  (aka @MichikoFugiwara)
# 🔗 GitHub : https://github.com/MichikoFugiwara/telegram-music-bot
# 📢 Telegram Channel : https://t.me/Nina_Music_bot
# ===========================================


# ❤️ Love From Nina_Music_bot 
