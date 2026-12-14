# Copyright (c) 2025  <MichikoFugiwara>
# Location: Supaul, Bihar

# All rights reserved.

# This code is the intellectual property of .
# You are not allowed to copy, modify, redistribute, or use this
# code for commercial or personal projects without explicit permission.

# Allowed:
# - Forking for personal learning
# - Submitting improvements via pull requests

# Not Allowed:
# - Claiming this code as your own
# - Re-uploading without credit or permission
# - Selling or using commercially

# Contact for permissions:
# Email: badboy809075@gmail.com


from motor.motor_asyncio import AsyncIOMotorClient

from config import MONGO_DB_URI

from ..logging import LOGGER

LOGGER(__name__).info("Connecting to your Mongo Database...")
try:
    _mongo_async_ = AsyncIOMotorClient(MONGO_DB_URI, serverSelectionTimeoutMS=5000)
    mongodb = _mongo_async_.Yukki
    LOGGER(__name__).info("Connected to your Mongo Database.")
except:
    LOGGER(__name__).error("Failed to connect to your Mongo Database.")
    exit()


# ©️ Copyright Reserved - @MichikoFugiwara  

# ===========================================
# ©️ 2025  (aka @MichikoFugiwara)
# 🔗 GitHub : https://github.com/MichikoFugiwara/telegram-music-bot
# 📢 Telegram Channel : https://t.me/Nina_Music_bot
# ===========================================


# ❤️ Love From Nina_Music_bot 
