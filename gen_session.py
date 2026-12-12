"""
Assistant account ki SESSION_STRING banane ke liye script.

IMPORTANT:
- Ye script APNE computer/phone par KHUD chalao. Kisi aur ko mat chalane do.
- SESSION_STRING password jaisi hoti hai. Jiske paas ye hogi, woh tumhare
  assistant account mein login kar sakega. Kisi ko mat bhejo — chat mein bhi nahi.
- Assistant ke liye alag/secondary Telegram account use karo, main account nahi
  (ban ka risk hota hai).

Chalane se pehle: pip install kurigram
Phir:            python gen_session.py
Script API_ID aur API_HASH mangegi (my.telegram.org se milte hain),
phir assistant account ke phone number par OTP aayega.
"""

import asyncio

from pyrogram import Client


async def main() -> None:
    print("=== Assistant Session String Generator ===")
    print("Dhyaan do: ye sirf apne secondary/assistant account ke liye chalao.\n")
    api_id = input("API_ID daalo: ").strip()
    api_hash = input("API_HASH daalo: ").strip()
    if not api_id.isdigit() or not api_hash:
        print("API_ID number hona chahiye aur API_HASH khaali nahi hona chahiye.")
        return

    app = Client(
        "gen_session",
        api_id=int(api_id),
        api_hash=api_hash,
        in_memory=True,
    )
    async with app:
        me = await app.get_me()
        session_string = await app.export_session_string()
        print(f"\nLogin ho gaya: {me.first_name} (id={me.id})")
        print("\nTumhari SESSION_STRING (password jaisi hai, kisi ko mat bhejo):\n")
        print(session_string)
        print(
            "\nIse seedha apne host ke Environment Variables mein "
            "SESSION_STRING naam se daal do. Chat/file mein save mat karo."
        )


if __name__ == "__main__":
    asyncio.run(main())
