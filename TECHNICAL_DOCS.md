# 📐 التوثيق التقني — CINE BOX v6.0

---

## 🏗️ البنية الداخلية

```
telegram_anime_bot/
├── main.py                    ← نقطة الدخول — Polling loop
├── config.py                  ← جميع الإعدادات
├── README.md
├── TECHNICAL_DOCS.md
├── ROADMAP.md
│
├── core/
│   ├── bot_core.py            ← بناء Application + تسجيل Handlers
│   ├── utils.py               ← HTTP helpers + search helpers + text utils
│   ├── cache.py               ← In-memory TTL cache
│   ├── database.py            ← DB interface (اختياري)
│   └── logger.py              ← إعداد السجل
│
└── modules/
    ├── shared/
    │   ├── constants.py       ← ثوابت CB + texts + keyboard builders
    │   ├── inline_handler.py  ← dispatcher للـ Inline queries
    │   ├── mappings.py        ← ترجمات + تحذيرات المحتوى
    │   └── subscription.py    ← بوابة الاشتراك الإلزامي
    │
    ├── anime/                 ← قسم الأنمي (Jikan v4)
    │   ├── models.py          ← AnimeModel dataclass
    │   ├── parser.py          ← تحويل raw dict → AnimeModel
    │   ├── fetcher.py         ← Jikan API calls + cache
    │   ├── formatter.py       ← format_anime_caption() + render_final_template()
    │   ├── handler.py         ← Telegram handlers (section/search/detail/top10)
    │   └── inline_handler.py  ← search_anime_inline()
    │
    ├── manga/                 ← قسم المانجا (Jikan v4 + MangaUpdates)
    │   ├── models.py
    │   ├── parser.py
    │   ├── fetcher.py
    │   ├── formatter.py       ← render_final_template()
    │   ├── handler.py         ← + زر Instant View
    │   ├── inline_handler.py
    │   ├── mu_fetcher.py      ← [v5.0 جديد] MangaUpdates API client
    │   ├── mu_web_generator.py← [v5.0 جديد] HTML generator للـ IV
    │   └── mu_engine.py       ← [v5.0 جديد] URL coordinator
    │
    ├── manhwa/                ← قسم المانهوا الكورية (AniList)
    │   └── (نفس هيكل manga + mu_*)
    │
    ├── manhua/                ← قسم المانها الصينية (AniList)
    │   └── (نفس هيكل manga + mu_*)
    │
    └── cinema/                ← [v6.0 جديد] قسم الأفلام والمسلسلات (TMDB)
        ├── models.py
        ├── fetcher.py
        ├── parser.py
        ├── formatter.py
        ├── handler.py
        └── inline_handler.py
```

---

## 🔄 تدفق معالجة البحث العادي

```
المستخدم يكتب "naruto 2010" في قسم الأنمي
    ↓
_dispatch_text_search() → يقرأ current_section="anime"
    ↓
handle_anime_search(update, context)
    ↓
parse_name_year_query("naruto 2010") → ("naruto", 2010)
    ↓
fetch_anime_search("naruto", limit=15)
    ├── Cache hit? → يُعيد فوراً
    └── Cache miss → Jikan GET /anime?q=naruto&order_by=score&sort=desc
         ↓
    filter_by_year(results, year=2010) → تُفلتَر النتائج
         ↓
    smart_filter_results() → ترتيب 3-tier (exact→partial→popular)
         ↓
    Cache.set(key, filtered)
    ↓
parse_anime_list(raw_list) → List[AnimeModel]
    ↓
build_search_results_keyboard(buttons) → قائمة أزرار
    ↓
reply_text(MSG_RESULTS_HEADER, reply_markup=keyboard)
```

---

## 🔄 تدفق معالجة Detail Callback

```
المستخدم يضغط على "detail_anime:21"
    ↓
handle_anime_detail(update, context)
    ↓
fetch_anime_by_id(mal_id=21)
    ├── Cache hit? → يُعيد فوراً
    └── Cache miss → Jikan GET /anime/21
    ↓
parse_anime(raw) → AnimeModel
    ↓
render_final_template(model) → caption HTML (≤1024 chars)
    ↓
build_result_keyboard(url, trailer, instant_view_url=None)
    ↓
if model.image_url:
    reply_photo(photo=url, caption=caption) ← Try 1
    else fallback:
reply_text(caption)                         ← Try 2
```

---

## 🔄 تدفق Inline Mode

```
@CINE_BOXBOT AN naruto
    ↓
handle_inline_query()
    ├── parse prefix: "AN" → PREFIX_ANIME
    └── search_term: "naruto"
    ↓
search_anime_inline("naruto")
    ↓
fetch_anime_search("naruto", limit=25)
    ↓
parse_anime_list(raw) → List[AnimeModel]
    ↓
لكل model:
    _make_result_id("anime", mal_id, title) → MD5 hex (ثابت)
    render_final_template(model) → caption
    _build_inline_title(model) → "Naruto | 2002 | TV"
    _build_inline_description(model) → "✅ منتهي • 220 حلقة • ⭐ 7.9"
    ├── if image_url: InlineQueryResultPhoto(photo_url, thumbnail_url, ...)
    └── else:         InlineQueryResultArticle(thumbnail_url=PLACEHOLDER, ...)
    ↓
query.answer(results, cache_time=300)
```

---

## 🔄 تدفق Instant View (MangaUpdates)

```
handle_manhwa_detail() يضغط المستخدم على detail_manhwa:67890
    ↓
render_final_template(model) → قالب Telegram عادي
    ↓
get_instant_view_url(title, anilist_id, section="manhwa")  [non-blocking]
    ↓
find_mu_series(title) → search_mu_series() → POST /v1/series/search
    ├── نجح: get_mu_series_by_id(mu_id) → بيانات كاملة
    └── فشل: يُعيد None (لا يوقف التنفيذ)
    ↓
إذا mu_series_id:
    URL = "{CLOUDFLARE_BASE_URL}/view/manhwa/67890"
إذا لا:
    URL = "{CLOUDFLARE_BASE_URL}/view/manhwa?q=solo+leveling"
    ↓
build_result_keyboard(official_url, trailer_url=None, instant_view_url=URL)
    ↓
الرسالة تُرسَل مع زر "🔍 عرض التفاصيل الكاملة"
    ↓
المستخدم يضغط → Telegram يفتح Cloudflare URL → Instant View HTML
```

---

## ⚙️ نظام Cache

```python
search_cache = TTLCache(maxsize=500, ttl=3600)   # 1 ساعة
top10_cache  = TTLCache(maxsize=50,  ttl=7200)   # 2 ساعة

# مفاتيح Cache:
"anime_search:{query}:{limit}"
"anime_detail:{mal_id}"
"anime_top:{limit}"
"manga_search:{query}:{limit}"
"manga_detail:{mal_id}"
"mu_search_manga:{title}"
"mu_detail_manga:{mu_id}"
# وهكذا لكل قسم...
```

---

## 🔁 نظام Retry/Backoff

```
attempt 0 → delay=1.0s
attempt 1 → delay=2.0s  (×2)
attempt 2 → delay=4.0s  (×2)
attempt 3 → delay=8.0s  (×2, capped at 30s)
404/403   → فشل فوري (لا retry)
429       → ينتظر Retry-After من الـ header
```

---

## 🏛️ ترتيب Smart Filter (3-Tier Sorting)

```
Tier 1 (أولاً):  Exact Match     — similarity == 1.0
Tier 2 (ثانياً): Partial Match   — 0.4 ≤ sim < 1.0
Tier 3 (أخيراً): Popularity      — sim < 0.4 (fallback بالشهرة)

داخل كل Tier: مُرتَّب حسب score تنازلياً
```

---

## 🔗 APIs المستخدمة

| API | الاستخدام | Rate Limit |
|---|---|---|
| Jikan v4 | الأنمي + المانجا | 3 req/sec, 60 req/min |
| AniList GraphQL | المانهوا + المانها | ~90 req/min |
| TMDB API v3 | الأفلام والمسلسلات | 40 req/10s |
| MangaUpdates v1 | بيانات IV التفصيلية | غير موثق (0.3s delay) |

---

## 🧪 فحص Syntax

```bash
python3 -c "
import ast, os
for root, _, files in os.walk('.'):
    for f in files:
        if f.endswith('.py'):
            ast.parse(open(os.path.join(root, f)).read())
print('All files clean')
"
```
