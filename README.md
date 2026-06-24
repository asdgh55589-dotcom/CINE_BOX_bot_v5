# 🎬 CINE BOX BOT — v6.0

<div align="center">

**بوتك الشامل لاستكشاف عالم الأنمي، المانجا، المانهوا والمانها**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python)](https://python.org)
[![PTB](https://img.shields.io/badge/python--telegram--bot-v20-blue)](https://github.com/python-telegram-bot/python-telegram-bot)
[![Koyeb](https://img.shields.io/badge/Hosted%20on-Koyeb-00C7B7)](https://koyeb.com)

</div>

---

## 🤖 معلومات البوت

| الحقل | القيمة |
|---|---|
| **الاسم** | CINEBOX BOT |
| **اليوزر** | @CINE_BOXBOT |
| **المطور** | Momen Hani |
| **الإصدار** | 6.0 |
| **اللغة** | Python 3 |
| **المكتبة** | python-telegram-bot v20 |
| **الاستضافة** | Koyeb |

---

## ✨ الميزات

### 🔍 أنواع البحث المتاحة

| القسم | الاختصار | مصدر البيانات |
|---|---|---|
| 🎬 أنمي | `AN` | MyAnimeList (Jikan v4) |
| 📖 مانجا يابانية | `MG` | MyAnimeList (Jikan v4) |
| 🇰🇷 مانهوا كورية | `MW` | AniList (GraphQL) |
| 🇨🇳 مانها صينية | `MH` | AniList (GraphQL) |
| 🎥 سينما | `CI` | TMDB API |

### 📲 طرق الاستخدام

#### 1️⃣ البحث العادي (داخل البوت)
```
1. ابدأ بـ /start
2. اختر القسم (أنمي/مانجا/مانهوا/مانها/سينما)
3. اكتب اسم العمل
4. اضغط على النتيجة للحصول على التفاصيل الكاملة
```

#### 2️⃣ البحث السريع (Inline Mode)
```
@CINE_BOXBOT AN naruto           ← بحث في الأنمي
@CINE_BOXBOT MG one piece        ← بحث في المانجا
@CINE_BOXBOT MW solo leveling    ← بحث في المانهوا
@CINE_BOXBOT MH martial peak     ← بحث في المانها
@CINE_BOXBOT CI interstellar     ← بحث في السينما
```

#### 3️⃣ البحث بالاسم + السنة (جديد في v5.0)
```
@CINE_BOXBOT AN naruto 2010      ← أنمي + فلترة بسنة 2010
@CINE_BOXBOT MG one piece 2000   ← مانجا + فلترة بسنة 2000
```

#### 4️⃣ عرض التفاصيل الكاملة (Instant View — جديد في v5.0)
- اضغط على زر **🔍 عرض التفاصيل الكاملة** تحت أي بطاقة مانجا/مانهوا/مانها
- يفتح Telegram صفحة بيضاء شاملة بكل التفاصيل من MangaUpdates

---

## ⚙️ متغيرات البيئة

```env
# إلزامي
BOT_TOKEN=<token من BotFather>
TMDB_API_KEY=<key من themoviedb.org>

# اختياري — تفعيل الاشتراك الإلزامي
REQUIRED_CHANNEL=@your_channel

# اختياري — Cloudflare Instant View
CLOUDFLARE_BASE_URL=https://cinebox.pages.dev

# اختياري — مستوى السجل
LOG_LEVEL=INFO
```

---

## 🚀 تشغيل البوت

```bash
# 1. تثبيت الاعتماديات
pip install python-telegram-bot[job-queue] httpx

# 2. ضبط المتغيرات
export BOT_TOKEN="your_token_here"

# 3. تشغيل البوت
python main.py
```

---

## 📂 الأوامر المتاحة

| الأمر | الوصف |
|---|---|
| `/start` | 🏠 القائمة الرئيسية |
| `/help` | 🛠️ مساعدة وطريقة الاستخدام |
| `/about` | ℹ️ عن البوت |
| `/faq` | ❓ الأسئلة الشائعة |
| `/information` | 🤖 معلومات تقنية عن البوت |

---

## 🔥 قوائم أفضل 10

- 🎬 أفضل 10 أنميات (حسب التقييم — Jikan)
- 📖 أفضل 10 مانجا (حسب التقييم — Jikan)
- 🇰🇷 أفضل 10 مانهوا (حسب الشهرة — AniList)
- 🇨🇳 أفضل 10 مانها (حسب الشهرة — AniList)

---

## 📡 مصادر البيانات

- **Jikan v4 API** — واجهة غير رسمية لـ MyAnimeList
- **AniList GraphQL API** — للمانهوا الكورية والمانها الصينية
- **TMDB API** — للأفلام والمسلسلات الواقعية
- **MangaUpdates API v1** — للتفاصيل الشاملة في Instant View

---

## 🛡️ الأمان والاستقرار

- `drop_pending_updates=True` — يمنع تراكم التحديثات بعد إعادة التشغيل
- `timeout=60s` — يمنع قطع الاتصال على الشبكات البطيئة
- Cache ذكي — TTL=1h للبحث، TTL=2h لقوائم Top-10
- Error handling شامل — لا crash في الـ Production
