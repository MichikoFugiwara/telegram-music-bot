# 💚 Nina Music Bot (Telegram)

Ben 10 Omnitrix theme wala Telegram music bot. WhatsApp wale Rishu Music
Bot ka Telegram version hai — wahi style, wahi animation, bas Telegram par.

## Commands

| Command | Kya karta hai |
|---|---|
| `/start` ya `/menu` | Omnitrix animation ke saath menu |
| `/play <song name>` | 🔊 Bass boosted mp3 bhejta hai |
| `/playn <song name>` | Normal mp3 bhejta hai |
| `/alien` | Random Ben 10 alien |
| `/ping` | Speed check (XLR8 style) |
| `/alive` | Bot status + uptime |
| `/help` | Menu (bina animation) |
| `/stats` | Sirf owner ke liye: total users + total plays (MongoDB se) |

Dot commands bhi chalte hain, WhatsApp wale style mein:
`.play kesariya`, `.menu`, `.alien`, `.ping`, `.alive`

Song YouTube se search hota hai. 15 minute se bada song nahi chalega.

## Render par deploy (free Web Service)

1. [Render Dashboard](https://dashboard.render.com) → **New +** → **Web Service**
2. Apni GitHub repository connect karo (ya Public Git repository mein
   repo ka link paste karo)
3. Settings:
   - **Name:** `telegram-music-bot` (ya jo chaaho)
   - **Language:** Python 3
   - **Root Directory:** khaali chhodo
   - **Build Command:**
     ```
     pip install -r requirements.txt
     ```
   - **Start Command:**
     ```
     python bot.py
     ```
   - **Instance Type:** Free ($0/month)
4. **Environment Variables** mein ye daalo (value apni asli daalni hai):

   | Key | Value |
   |---|---|
   | `BOT_TOKEN` | @BotFather wala token (zaroori) |
   | `OWNER_ID` | Tumhari Telegram numeric ID (optional, `/stats` ke liye) |
   | `MONGO_URI` | MongoDB connection string (optional, neeche dekho) |
   | `DATABASE_NAME` | `nina_music_bot` (optional) |

   `PORT` mat daalo — Render khud deta hai.

   > ⚠️ Purane voice-chat bot wale variables ab nahi chahiye:
   > `API_ID`, `API_HASH`, `SESSION_STRING`, `GEMINI_API_KEY`,
   > `XAI_API_KEY`, `AI_PROVIDER`, `VIDEO_QUALITY` — ye Render se
   > hata sakte ho, is bot ko sirf `BOT_TOKEN` chahiye.

5. **Create Web Service** dabao. Deploy ho jaaye toh Telegram mein bot ko
   `/start` bhejo.

### Bot ko jagaye rakhna (free plan sleep)

Render free plan par service ~15 minute bina request ke so jaati hai.
Bot ke andar health server hai jo `/` aur `/health` par jawab deta hai.
[UptimeRobot](https://uptimerobot.com) (free) par ek HTTP monitor banao jo
har 5–10 minute mein tumhari service ke URL ko ping kare:

```
https://<tumhari-service>.onrender.com/
```

Dhyaan rahe: free plan ke monthly hours limited hote hain, isliye 24×7
ping karne se hours khatm ho sakte hain. Cold start par pehla reply
aane mein ~1 minute lag sakta hai.

## MongoDB (optional — user data)

Agar `MONGO_URI` set hai toh bot har user ka data save karta hai:
user ID, username, naam, language, first/last seen, kitne commands
use kiye, kitne song play kiye. Owner `/stats` se total users aur
total plays dekh sakta hai.

`MONGO_URI` na daalo toh bhi bot bilkul normal chalega, bas data
save nahi hoga.

Free MongoDB banane ke liye:

1. [MongoDB Atlas](https://www.mongodb.com/atlas) par free account banao
2. Ek **free (M0) cluster** banao
3. Database user banao (username + password yaad rakho)
4. **Network Access** mein IP whitelist mein `0.0.0.0/0` add karo
   (Render ka IP fix nahi hota, isliye ye zaroori hai)
5. **Connect → Drivers** se connection string copy karo, kuch aisi hogi:
   `mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/`
6. Ye string Render ke Environment mein `MONGO_URI` ki value mein daalo

> 🔒 Connection string mein password hota hai — ye sirf Render ke
> environment mein daalo. Kabhi code, GitHub ya chat mein mat daalo.

## Local par chalana (test ke liye)

```bash
pip install -r requirements.txt
BOT_TOKEN=<apna-token> python bot.py
```

Token shell history mein reh sakta hai, isliye behtar hai `.env` file
bana kar (jo `.gitignore` mein hai) wahan se load karo, ya host ke
env mein hi rakho.

## Notes / limitations

- YouTube download kabhi-kabhi Render jaise server IPs se block ho
  sakta hai ("Sign in to confirm you're not a bot" type error). Aisa ho
  toh kuch der baad dobara try karo; ye YouTube ki taraf se hota hai,
  code ki galti nahi.
- Ek chat mein ek time par ek hi song banta hai (spam aur RAM
  bachane ke liye). Doosra `/play` turant bhejoge toh bot rukne ko kahega.
- ffmpeg `imageio-ffmpeg` package ke saath aata hai, alag se install
  karne ki zaroorat nahi.

_It's Hero Time! 💚_
