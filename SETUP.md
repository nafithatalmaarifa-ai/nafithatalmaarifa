# دليل الإعداد — قناة «نافذة المعرفة» على Claude Code

الإعداد مرة واحدة فقط، وكل خطوة تتم من الهاتف.

---

## الخطوة 1: ملفات المستودع ✅
تمّت: `CLAUDE.md` و`SETUP.md` ومجلد `assets` (الشعار والخطوط) مرفوعة إلى المستودع.

> المستودع عام (Public)، فلا تضع أي مفتاح API داخل ملفاته أبداً.

---

## الخطوة 2: احصل على مفاتيح الصور (مجاناً)
- **Pexels:** افتح pexels.com/api، وسجّل حساباً، ثم اطلب مفتاح API، فيظهر لك فوراً. انسخه.
- **Pixabay:** افتح pixabay.com/api/docs وسجّل الدخول. مفتاحك يظهر في قسم **Parameters** بجانب كلمة `key`. انسخه.
- **Unsplash** (اختياري): من unsplash.com/developers، وأنشئ تطبيقاً، وانسخ **Access Key**.

> لا تضع هذه المفاتيح في أي ملف داخل المستودع.

---

## الخطوة 3: جهّز بيئة Claude Code
1. افتح **claude.ai/code** في متصفح الهاتف.
2. تحت خانة الرسالة اضغط على أول زر في الصف، وهو اختيار البيئة، ثم اختر **New environment**.
3. سمّها: `نافذة المعرفة`.

### أ) Network access (الوصول للإنترنت)
اختر **Limited**، واترك **Allow package managers** مفعلاً، والصق هذه القائمة في **Allowed domains**:
```
*.pexels.com
pixabay.com
*.pixabay.com
everyayah.com
*.everyayah.com
api.alquran.cloud
*.islamic.network
mp3quran.net
*.mp3quran.net
*.unsplash.com
```
> إذا قال لك Claude إن موقعاً ما مرفوض، فأضف اسمه إلى القائمة. والحل الأسهل إذا تكررت المشكلة: اختر **Full**، فيفتح كل المواقع.

### ب) Environment variables (المتغيرات)
الصق هذه الأسطر، وضع مفاتيحك مكان الكلام العربي:
```
PEXELS_API_KEY=ضع_مفتاح_Pexels_هنا
PIXABAY_API_KEY=ضع_مفتاح_Pixabay_هنا
UNSPLASH_ACCESS_KEY=ضع_مفتاح_Unsplash_هنا_إن_وجد
BASH_DEFAULT_TIMEOUT_MS=600000
```
> السطر الأخير يعطي Claude عشر دقائق لكل أمر، لأن بناء الفيديو يأخذ وقتاً.
>
> خيار أكثر أماناً لمفتاح Pexels: من **Network secrets** ثم **Add secret**. في **Allowed websites** اكتب `api.pexels.com`، وفي **Custom headers** اترك الاسم `Authorization`، وامسح كلمة `Bearer` من **Prefix**، والصق المفتاح في **Value**. إذا فعلت ذلك فاحذف سطر `PEXELS_API_KEY` من المتغيرات.

### ج) Setup script (سكربت الإعداد)
الصق هذا كما هو:
```bash
#!/bin/bash
apt-get update -y || true
apt-get install -y ffmpeg libraqm0 libfribidi0 fonts-noto-color-emoji || true
pip install -q pillow numpy requests hijridate playwright \
  || pip install -q --break-system-packages pillow numpy requests hijridate playwright \
  || true
exit 0
```

4. اضغط **Add environment** للحفظ.

---

## الخطوة 4: أول جلسة
1. افتح تطبيق Claude ← **Code**.
2. اختر مستودع القناة، واختر البيئة `نافذة المعرفة`.
3. اكتب: **جهّز المستودع**
4. انتظر التقرير. Claude سيرتب الملفات، ويبني أدوات الفيديو، ويصنع فيديو تجريبياً، ويحفظ كل شيء في GitHub.

---

## الاستعمال اليومي
أمثلة على ما تكتبه في Claude Code:
- `صباحي`
- `مسائي: الرضا`
- `حلقة: فن الصمت والتجاهل 4: متى يكون الصمت ضعفاً؟`
- `نفحات: أدعية نبوية`
- `حلول من القرآن: الخصام بين الأهل`
- `فيديو من نص:` ثم الصق أي معلومة أو كلام عادي
- `صور: شروق فوق البحر`
- `تلاوة: 49:6 الدوسري`

**إذا أردت إضافة صوتك أو مقطع عندك:**
افتح المستودع على GitHub، وادخل إلى المجلد `inbox/voice` للصوت، أو `inbox/footage` للمقاطع، أو `inbox/music` للموسيقى المرخصة. اضغط **Add file** ثم **Upload files**، ثم اكتب لـClaude: `صوتي جاهز`.

**لتنزيل الفيديو:**
افتح المستودع، ثم المجلد `videos`، ثم مجلد السلسلة، ثم الملف، واضغط زر التنزيل.

---

## ملاحظات مهمة
- **الأغاني والأناشيد:** Claude لا ينزّلها من الإنترنت لأن حقوقها محفوظة. أضفها من مكتبة التطبيق عند النشر، أو ارفع ملفاً مرخصاً إلى `inbox/music`.
- **التلاوات على يوتيوب:** قد تجلب مطالبة حقوق.
- **Claude Code** يحتاج اشتراكاً مدفوعاً (Pro أو أعلى)، ويُحسب من نفس رصيد الاستخدام.
