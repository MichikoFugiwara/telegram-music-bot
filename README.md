# 🎧 Telegram Music Bot (Voice Chat + AI Chat)

Ye bot Telegram **group voice chat** mein gaane aur video chalata hai.
Saath mein optional **AI chat** bhi hai (Baka naam ka dost) jo **Gemini**
aur **Grok (xAI)** — dono API se chal sakta hai.

## Commands

| Command | Kaam |
|---|---|
| `/play <gaana ya YouTube link>` | Voice chat mein audio chalao |
| `/vplay <video ya YouTube link>` | Voice chat mein video chalao (audio ke saath) |
| Audio file ko reply karke `/play` | Woh file voice chat mein chalegi |
| Video file ko reply karke `/vplay` | Woh video voice chat mein chalega |
| `/pause` / `/resume` | Roko / phir chalao |
| `/skip` | Agla track |
| `/stop` ya `/end` | Band karke voice chat chhodo |
| `/seek 60` | 60 second aage jump (bina number ke `/seek` = 10 second) |
| `/seekback 30` | 30 second peeche jump (bina number ke 10 second) |
| `/queue` | Abhi kya baj raha hai + queue |
| `/ask <sawaal>` | AI se baat karo |
| `/ai` | Abhi kaunsa AI provider hai (Gemini / Grok) |
| `/ai gemini` ya `/ai grok` | Is chat ke liye AI provider badlo |
| `/ping` | Bot zinda hai ya nahi |
| `/start`, `/help` | Help message |

- Queue har group ki alag hoti hai, audio aur video mixed chal sakte hain.
  Ek gaana khatam hote hi agla apne aap chal jata hai. Queue khaali ho to
  bot voice chat chhod deta hai.
- `/pause`, `/resume`, `/skip`, `/stop`, `/seek`, `/seekback` sirf **group
  admins** (ya `OWNER_ID` wale owner) use kar sakte hain.
- **AI chat:** private chat mein seedha message bhejo, jawab milega. Group
  mein bot ko **mention** (`@botusername`) ya uske message ko **reply** karo,
  warna bot chup rahega (spam rokne ke liye). `/ask` kahin bhi chalega.
  AI ko har chat ki last ~10 baatein yaad rehti hain (bot restart ho to bhool jayega).
- **Do AI provider:** Gemini aur Grok dono ki key daal sakte ho. Har chat
  `/ai gemini` ya `/ai grok` se apna provider chun sakti hai (`/ai` likhne se
  current provider dikhega). Ek provider fail ho jaye (free limit khatam,
  credits khatam, error) to bot **apne aap doosre provider** se jawab le
  aata hai aur neeche chhota sa note bhi likh deta hai. Default provider
  `AI_PROVIDER` se set hota hai; na set karo to Gemini (agar key hai),
  warna Grok chalega.
- Reply-file ki size limit `MAX_FILE_MB` se set hoti hai (default 200 MB).
  Playback khatam/skip/stop par download ki hui file apne aap delete ho jati hai.
  Audio, voice, video, video note, aur audio/video document — sab chalte hain.
  Video file ko `/play` se reply karoge to sirf uska audio bajega.

---

## ⚠️ Sabse pehle ye samjho (bahut zaroori)

1. **Bot account akela voice chat mein gaana nahi baja sakta.** Telegram bots ko
   voice chat mein stream karne ki permission nahi deta. Isliye ek **assistant
   account** chahiye — ek normal Telegram user account jo voice chat join karke
   gaana bajata hai. Commands bot sunta hai, gaana assistant bajata hai.
2. **Assistant ke liye alag/secondary Telegram account use karo, apna main
   account bilkul nahi.** Aise userbot chalane par account ban/restrict hone ka
   risk hota hai. Main account gaya to bahut nuksaan hoga.
3. **`SESSION_STRING`, `API_HASH` aur `BOT_TOKEN` password jaise hain.**
   Jiske paas `SESSION_STRING` hogi, woh tumhare assistant account mein login
   kar sakega. Inhe **kisi ko mat bhejo** — kisi dost ko nahi, kisi chat mein
   nahi, screenshot mein bhi nahi. Sirf apne host ke **Environment Variables**
   mein daalo. Code mein kabhi mat likho.
4. Assistant account ko **group mein add** karna padega, aur group mein
   **voice chat pehle start** karna padega. Assistant voice chat mein **unmute**
   hona chahiye, warna awaaz nahi aayegi.
5. `GEMINI_API_KEY` aur `XAI_API_KEY` bhi password jaisi hain — kisi ko mat bhejo.

---

## Setup — step by step

### Step 1: API_ID aur API_HASH lo
1. Browser mein [my.telegram.org](https://my.telegram.org) kholo.
2. Apne **main** account ke number se login karo (OTP aayega).
3. **API development tools** par click karo, ek app banao (naam kuch bhi).
4. Wahan `api_id` (number) aur `api_hash` (lambi string) milega. Note kar lo,
   kisi ko mat bhejo.

### Step 2: Bot banao (BOT_TOKEN)
1. Telegram mein [@BotFather](https://t.me/BotFather) kholo.
2. `/newbot` bhejo, naam aur username do.
3. BotFather ek **token** dega — wahi `BOT_TOKEN` hai. Kisi ko mat bhejo.
4. Bot ko apne group mein add karo aur **admin** bana do (admin commands
   check karne ke liye zaroori hai).

### Step 3: Assistant account + SESSION_STRING
1. Ek **alag number** se dusra Telegram account banao (ye assistant hoga).
2. Assistant account ko apne group mein add karo.
3. Apne computer par (ya Termux par) ye chalao:
   ```
   pip install kurigram
   python gen_session.py
   ```
4. Script `API_ID`/`API_HASH` mangegi, phir **assistant account** ke number par
   OTP aayega. Login ke baad `SESSION_STRING` print hogi.
5. Use seedha host ke Environment Variables mein daal do. **Chat mein kisi ko
   mat bhejo, file mein save mat karo.**

### Step 4: (Optional) AI chat ke liye API key — Gemini, Grok, ya dono
Dono provider ek saath use kar sakte ho; ek ki key bhi kaafi hai.
Koi key nahi daali to AI chat band rahega, music phir bhi chalega.

**Gemini (free tier hai):**
1. [aistudio.google.com](https://aistudio.google.com) kholo, Google account se login karo.
2. **Get API key** → **Create API key** par click karo.
3. Key copy karke host ke Environment Variables mein `GEMINI_API_KEY` naam se daal do.
4. Free tier mein roz ki limit hoti hai; limit khatam ho to bot bata dega
   (aur Grok ki key ho to jawab Grok se aa jayega).

**Grok / xAI (aam taur par paid credits lagte hain):**
1. [console.x.ai](https://console.x.ai) kholo, account banao/login karo.
2. **API Keys** mein jaakar nayi key banao. Dhyaan do — Grok API ke liye
   aam taur par **paid credits** kharidne padte hain, free tier jaisa kuch
   pakka nahi hota. Credits khatam ho to Grok jawab nahi dega.
3. Key host ke Environment Variables mein `XAI_API_KEY` naam se daal do
   (`GROK_API_KEY` naam bhi chalega, ek hi daalna kaafi hai).

**Provider chunna:**
- `AI_PROVIDER=gemini` ya `AI_PROVIDER=grok` se default provider set karo.
  Na set karo to Gemini chalega (agar uski key hai), warna Grok.
- Chat ke andar kabhi bhi `/ai gemini` ya `/ai grok` likh kar us chat ka
  provider badal sakte ho. `/ai` akele likhne se current provider aur
  dono keys ki status dikhegi.
- Ek provider fail ho (limit/credits/error) aur doosre ki key set ho, to
  bot apne aap doosre se jawab le aata hai.
- Model badalna ho to `GEMINI_MODEL` (default `gemini-2.5-flash`) ya
  `GROK_MODEL` (default `grok-4.3`) set karo.
- **Dono keys password jaisi hain — kisi ko mat bhejo**, chat mein bhi nahi.

### Step 5: Environment Variables set karo
Host (Render/Railway/VPS waghera) ke settings mein ye daalo:

```
API_ID=12345678
API_HASH=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
BOT_TOKEN=123456:ABC-DEF...
SESSION_STRING=BQ...lambi string...
OWNER_ID=          (optional: tumhari Telegram user ID)
VIDEO_QUALITY=720  (optional: 360 / 480 / 720)
MAX_FILE_MB=200    (optional: reply-file size limit)
AI_PROVIDER=       (optional: gemini / grok, default Gemini agar key hai)
GEMINI_API_KEY=    (optional: AI chat ke liye, free key aistudio.google.com)
GEMINI_MODEL=gemini-2.5-flash   (optional)
XAI_API_KEY=       (optional: Grok AI chat ke liye, console.x.ai, paid credits)
GROK_MODEL=grok-4.3             (optional)
PORT=              (optional: health server port; Render khud set karta hai,
                    wahan khaali chhodo, local default 10000)
```

`.env.example` file mein yehi list khaali values ke saath di hai — asli values
us file mein **mat** likho, sirf host ke Environment Variables mein daalo.

### Step 6: Deploy / chalao
```
pip install -r requirements.txt
python bot.py
```

- **ffmpeg host par installed hona chahiye** (audio/video stream ke liye).
  VPS par: `sudo apt install ffmpeg`. Kuch hosts par buildpack/apt package
  add karna padta hai.
- Python **3.10 ya usse naya** chahiye.
- Ye ek **worker** process hai. `Procfile` mein `worker: python bot.py`
  diya hai. Saath mein bot ek chhota sa **health server** bhi chalata hai
  (`PORT` par, default 10000) jo `GET /` aur `GET /health` par
  "OK - Music Bot chal raha hai" jawab deta hai — isiliye Render jaise
  host par ise **Web Service** bana kar bhi chala sakte ho (neeche
  "Render par deploy" dekho).
- **Free hosts aksar so jate hain** (sleep) ya kuch minute baad band ho jate
  hain — bot offline ho jayega. Lagatar chalane ke liye paid worker/VPS
  behtar hai. Video (`/vplay`) audio se zyada bandwidth aur CPU khata hai,
  isliye quality **720p se zyada mat rakho**; kamzor host par
  `VIDEO_QUALITY=480` ya `360` rakho.

### Step 7: Test karo
1. Group mein **voice chat start** karo.
2. Assistant account voice chat mein join/unmute hai, check karo.
3. Group mein likho: `/play kesariya song`
4. Gaana bajna chahiye. Phir `/queue`, `/seek 30`, `/skip`, `/stop` try karo.

---

## Render par deploy (free tier + 15 minute spin-down ka solution)

Render ka free tier **Background Worker nahi deta** (worker paid hai), isliye
bot ko **Web Service** bana kar chalana padega. Isi liye bot ke andar ek
chhota health server hai jo `PORT` par "OK" jawab deta hai.

### Render par service banao
1. Code ko GitHub repo mein daalo (ya Render ka manual deploy use karo).
   **Dhyaan do:** repo mein koi secret (token, session string, API key)
   mat daalna — woh sirf Render ke Environment Variables mein jayenge.
2. [render.com](https://render.com) par login karke **New → Web Service**
   chuno, apna repo connect karo.
3. Settings aise rakho:
   - **Environment:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python bot.py`
   - **Instance Type:** Free
4. **Environment** tab mein saare variables daalo (Step 5 wali list):
   `API_ID`, `API_HASH`, `BOT_TOKEN`, `SESSION_STRING`, aur optional wale
   (`OWNER_ID`, `VIDEO_QUALITY`, `MAX_FILE_MB`, `GEMINI_API_KEY`,
   `XAI_API_KEY` waghera). `PORT` **mat daalo** — Render khud set karta hai,
   bot usi par health server chalata hai.
5. **ffmpeg:** Render ke Python environment mein ffmpeg aam taur par pehle
   se available hota hai. Agar logs mein ffmpeg missing ki error aaye, to
   **Docker deploy** ka option hai: repo mein ek `Dockerfile` banao jisme
   `apt-get install -y ffmpeg` ho, aur Render par Environment "Docker"
   chun lo. (Dockerfile banana ho to pehle local par test kar lena.)
6. Deploy ke baad tumhari service ka URL milega, jaise
   `https://tumhari-service.onrender.com/`. Browser mein kholo —
   "OK - Music Bot chal raha hai" dikhna chahiye.

### 15 minute mein so jaane (spin-down) ka solution — UptimeRobot ping
Render free Web Service **~15 minute tak koi HTTP request na mile to so
jata hai** (spin-down), aur bot offline ho jata hai. Iska jugaad hai ek
free uptime monitor jo har kuch minute mein tumhare URL ko ping kare:

**UptimeRobot (free) se:**
1. [uptimerobot.com](https://uptimerobot.com) par free account banao.
2. **Add New Monitor** par click karo.
3. **Monitor Type:** HTTP(s) chuno.
4. **Friendly Name:** kuch bhi, jaise `Music Bot`.
5. **URL:** apni Render service ka URL daalo,
   `https://tumhari-service.onrender.com/`
6. **Monitoring Interval:** 5 minutes (free plan mein 5 minute sabse kam hai).
7. **Create Monitor** kar do. Bas — ab har 5 minute mein ping jayega aur
   service jaagti rahegi.

**Ya cron-job.org (free) se:**
1. [cron-job.org](https://cron-job.org) par account banao.
2. **Create cronjob** → URL mein apna Render URL daalo.
3. Schedule **har 5 ya 10 minute** rakho aur save kar do.

### Sachai / limits (ye zaroor samjho)
- **Free hours limited hain:** Render free tier mein mahine ke **750
  instance hours** milte hain (saari free services mila kar). 24×7 ping
  karke jagaye rakhoge to mahine mein ~720-744 hours lag jayenge — matlab
  ek hi service ho to mushkil se chalega, lekin **doosri free service bhi
  ho to hours khatm ho sakte hain** aur phir service mahina khatm hone tak
  ruk sakti hai.
- **Cold start:** agar service so gayi ho, to pehla request (ya pehla
  `/play`) **~1 minute tak slow** ho sakta hai, kyunki Render ko service
  dobara jagana padta hai.
- **RAM/CPU kam hai:** free tier ki RAM (512 MB) aur CPU music streaming
  ke liye theek-thaak hai, lekin **video (`/vplay`) aur badi files par
  atak sakta hai ya restart ho sakta hai**. Render par
  `VIDEO_QUALITY=480` ya `360` rakhna behtar rahega.
- **Pakka 24×7 chahiye** to free jugaad par bharosa mat karo — Render ka
  **paid Background Worker** ya ek chhota **VPS** (jaise Hetzner/Contabo)
  zyada sahi rahega. Wahan spin-down bhi nahi hota aur ping ki zaroorat
  bhi nahi.

---

## Problem ho to?

- **"Voice chat start nahi hai"** — pehle group mein voice chat start karo.
- **"Assistant account group mein nahi hai"** — assistant ko group mein add karo.
- **Gaana baj raha hai par awaaz nahi** — assistant voice chat mein mute hoga,
  use unmute karo. Group admin assistant ko unmute kar sakta hai.
- **"Ye command sirf admins..."** — `/pause` waghera sirf group admins ke liye
  hain. Bot ko group admin banao, ya `OWNER_ID` mein apni ID daalo.
- **AI jawab nahi de raha** — `/ai` likh kar dekho kaunsa provider hai aur
  keys set hain ya nahi. Gemini ki free limit khatam ho to thodi der rukho
  ya `/ai grok` kar do; Grok ke credits khatam ho to console.x.ai par
  credits check karo ya `/ai gemini` kar do.
- **Bot start hi nahi ho raha** — host ke logs dekho. Aksar koi environment
  variable khaali hota hai ya ffmpeg missing hota hai. Log kisi ko bhejne se
  pehle token/session string hata dena.
- **Render par bot 15 minute baad offline ho jata hai** — ye free tier ka
  spin-down hai. Upar "Render par deploy" wala UptimeRobot/cron-job.org
  ping setup karo, aur check karo ki monitor ka URL sahi hai aur interval
  5-10 minute hai.

## Technical notes

- **Kurigram** use kiya hai — ye Pyrogram ka actively maintained fork hai.
  Original Pyrogram 2023 ke baad update nahi hua, isliye naya Telegram
  features/support ke liye fork behtar hai. Import naam wahi hai
  (`from pyrogram import Client`), code Pyrogram jaisa hi hai.
- Voice chat streaming **PyTgCalls** se, YouTube search/stream **yt-dlp** se.
- Seek ke liye library mein direct seek nahi hai, isliye stream ko ffmpeg
  `-ss` ke saath nayi position se restart kiya jata hai — ek-do second ka
  chhota sa gap aa sakta hai. Live streams seek nahi hote.
