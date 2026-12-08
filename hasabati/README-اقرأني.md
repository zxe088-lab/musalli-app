# حاسباتي — الرفع على TestFlight من GitHub (بدون ماك)

1. **الأسرار:** من github.com ‏← المستودع ← Settings ← Secrets and variables ← Actions، أضف:
   `APPLE_TEAM_ID` و`ASC_KEY_ID` و`ASC_ISSUER_ID` و`ASC_KEY_P8` (نفس اللي في مستودع musalli-app).
2. **المعرّف:** من developer.apple.com ‏← Identifiers ← +، سجّل `com.zxe088.hasabati`.
3. **صفحة التطبيق:** من appstoreconnect.apple.com ‏← Apps ← + ← New App، واختر المعرّف، واكتب الاسم «حاسباتي - حاسبة التاجر».
4. **البناء:** Actions ← Hasabati TestFlight ← Run workflow. أي تعديل في `hasabati/www/` يبني ويرفع تلقائياً.
5. **المراجعة:** عبّئ صفحة التطبيق من `store/listing.md`، وارفع الصور من `store/screenshots`، ثم Submit for Review.
