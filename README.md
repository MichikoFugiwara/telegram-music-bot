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
Bot top 5 results mein se ek-ek karke try karta hai — pehla block/fail
ho toh agla, aur naam ke variations (`official audio`, `song`) bhi
try hote hain, isliye zyadaatar song mil jaate hain. YouTube link
bhejo toh seedha wahi song aayega; link fail ho toh bot uske naam
se search karke doosra version laane ki koshish karega.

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
   | `YOUTUBE_COOKIES_B64` | YouTube cookies base64 mein (optional, neeche dekho) |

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


## YouTube cookies (optional — jab song block ho)

Bina cookies ke bhi zyadaatar song chal jaate hain. Lekin Render
jaise server IPs se YouTube kabhi-kabhi *"Sign in to confirm you're
not a bot"* bol kar download block kar deta hai. Aisa baar-baar ho
toh cookies daalne se madad milti hai.

> ⚠️ **HAMESHA dummy/secondary Google account ki cookies use karo.**
> Bot ke through use hone se account restrict/ban ho sakta hai —
> apna main account kabhi mat lagao.

Cookies banane ke steps:

1. Browser mein ek **dummy Google account** se YouTube login karo
2. Ek cookies-export extension (jaise "Get cookies.txt LOCALLY")
   se youtube.com ki cookies **Netscape format** mein export karo —
   `cookies.txt` file milegi
3. Us file ko **base64** mein badlo — ye sabse safe tareeka hai,
   kyunki Render env mein multiline paste kabhi-kabhi toot jaata
   hai, base64 ek hi line mein rehta hai. Online "file to base64"
   converter use kar sakte ho, ya computer par ye command:
   ```
   base64 -w0 cookies.txt
   ```
4. Render Dashboard → tumhari service → **Environment** mein naya
   variable banao:
   - Key:
     ```
     YOUTUBE_COOKIES_B64
     ```
   - Value: base64 wali ek-line string paste karo
5. Save karo, service restart/deploy hogi aur cookies lag jaayengi

Agar base64 nahi karna, toh cookies.txt ka poora content seedha is
key mein bhi daal sakte ho:

```
YOUTUBE_COOKIES
```

Teeno tareekon mein se **ek hi** kaafi hai. Bot pehle
`YOUTUBE_COOKIES_FILE`, phir `YOUTUBE_COOKIES_B64`, phir
`YOUTUBE_COOKIES` dekhta hai.

> 💡 Cookies expire/galat ho jaayein toh bhi bot rukega nahi —
> cookies ke saath sab fail ho toh bot ek baar **bina cookies** ke
> bhi try karta hai. Phir bhi block ho toh nayi cookies export
> karke value badal do.

> 🔒 Cookies password jaise hain — sirf Render ke environment mein
> daalo. Kabhi code, GitHub ya chat mein mat daalo. Cookies kuch
> hafton mein expire ho sakti hain; phir se block hone lage toh
> nayi export karke value badal do.

Agar host par cookies file rakh sakte ho toh `YOUTUBE_COOKIES_FILE`
mein us file ka path bhi de sakte ho (dono mein se ek hi kaafi hai).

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
  sakta hai ("Sign in to confirm you're not a bot" type error). Bot
  pehle doosre results/variations try karta hai; phir bhi sab fail
  hon toh upar wala cookies wala tareeka dekho, ya kuch der baad
  dobara try karo. Kuch song age/region restriction ki wajah se
  bina login ke mil hi nahi sakte.
- Ek chat mein ek time par ek hi song banta hai (spam aur RAM
  bachane ke liye). Doosra `/play` turant bhejoge toh bot rukne ko kahega.
- ffmpeg `imageio-ffmpeg` package ke saath aata hai, alag se install
  karne ki zaroorat nahi.

_It's Hero Time! 💚_
