# Nina Music Bot (Telegram Voice Chat)

Telegram group voice chat mein YouTube se gaana/video play karne wala bot.
Queue, skip, pause, seek, loop, speed sab hai. User data MongoDB mein save hota hai.

> Note: andar ka package folder naam purana (`ShrutiMusic`) rakha hai taaki imports na tootein.
> User ko dikhne wala naam har jagah Nina Music Bot hai.

## Render Environment variables (exact copy-paste)

Ye keys Render > Environment mein daalo. Secret values chat ya GitHub mein kabhi mat daalo.

```
API_ID
API_HASH
BOT_TOKEN
STRING_SESSION
MONGO_DB_URI
OWNER_ID
LOG_GROUP_ID
BOT_USERNAME
```

- `API_ID` / `API_HASH` — my.telegram.org se tumhare apne
- `BOT_TOKEN` — @BotFather se Nina bot ka token
- `STRING_SESSION` — assistant (secondary) account ka session, yahi VC mein join karke bajayega
- `MONGO_DB_URI` — MongoDB Atlas connection string (dhyaan do: `MONGO_DB_URI`, purana `MONGO_URI` nahi)
- `OWNER_ID` — tumhari Telegram numeric ID
- `LOG_GROUP_ID` — private log group ki ID (`-100...`), bot aur assistant dono admin hon, group mein voice chat ON rakho
- `BOT_USERNAME` — value: `Nina_Music_bot`

Optional:
```
YOUTUBE_COOKIES_B64
SPOTIFY_CLIENT_ID
SPOTIFY_CLIENT_SECRET
SUPPORT_CHANNEL
SUPPORT_GROUP
START_IMG_URL
```
YouTube cookies sirf dummy/secondary Google account ke use karo, main account ke nahi.

## Render deploy

- Build command: `pip install -r requirements.txt`
- Start command: `python3 -m ShrutiMusic`
- Repo public Git link se juda hai toh GitHub push ke baad **Manual Deploy > Deploy latest commit** karna padega, auto-deploy nahi hoga.
- Bot health server `PORT` par chalta hai (`/` aur `/health`).

## Test steps (mobile)

1. Bot ko group mein admin karo, assistant account ko group mein add karo.
2. Group mein voice chat start karo.
3. `/play kesariya` bhejo — gaana VC mein bajna chahiye.
4. `/pause`, `/resume`, `/skip`, `/end` test karo.
5. Reply na aaye toh Render logs ki last lines dekho (token/password hata kar bhejo).
