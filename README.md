# Firefox Black — نسخهٔ ۶

[راهنمای نسخهٔ ۶ با نام firefox، مرتب‌سازی میانبرها و تغییرات تنظیمات](BLACK-6.md)

نام نمایشی نسخهٔ شخصی جدید `firefox` است. این خروجی آزمایشی به‌صورت جدا از نسخهٔ ۵ نصب می‌شود. برای حفظ اطلاعات تا پیش از اطمینان از انتقال، نسخهٔ قبلی را نگه دارید.

[نسخهٔ پنجم، رفع کرش صفحهٔ خانه و دانلود تا هشت بخش](BLACK-5.md)

[راهنمای نسخهٔ چهارم، پروفایل‌های داخل یک برنامه و پشتیبان میانبرهای گوشی](BLACK-4.md)

[نسخهٔ سوم، امکانات، تست‌ها و تفاوت امضا](BLACK-3.md)

[نسخهٔ آزمایشی دوم، تنظیمات جدید و نصب پروفایل دوم](BLACK-2.md)

این مخزن لایهٔ ساخت مستقل Fenix است. نسخهٔ ۵ در یک بستهٔ آزمایشی برای ARM64 ساخته می‌شود. هیچ APK عمومی یا ادعای تأیید موزیلا وجود ندارد.

## مبنا

- [نسخهٔ پایدار موبایل موزیلا](https://product-details.mozilla.org/1.0/mobile_versions.json) در ۲۰۲۶-۱۲-۱۶ برابر 162.0.1 بود.
- [FIREFOX_162_0_1_RELEASE](https://github.com/mozilla-firefox/firefox/tree/ce6adfe35a9021167733ceda961c17a59df8928b/mobile/android) و [آرشیو رسمی](https://archive.mozilla.org/pub/firefox/releases/162.0.1/source/) با نسخهٔ اندروید یکسان بررسی شدند. شناسهٔ Git و شناسهٔ Mercurial آرشیو در upstream.json جدا هستند. بررسی همهٔ فایل‌ها برای یکسانی بایت‌به‌بایت انجام نشده است.
- برای جلوگیری از تکرار تاریخچهٔ بزرگ Mozilla، سورس در زمان ساخت از آرشیو تأییدشده استخراج می‌شود. تغییرات آینده در patches به تفکیک قابلیت و به ترتیب ثابت نگهداری شوند. هنگام ارتقا، ابتدا مراجع و هش ابزارها را در یک شاخهٔ جدا به‌روزرسانی کنید، نسخهٔ تمیز را بسازید، سپس هر وصله را با git apply --check ارزیابی کنید و در اولین تعارض متوقف شوید. پیش از ادغام، تست‌های رگرسیون و تغییرات امنیتی نسخه را بررسی کنید.
- مجوزها و اعلان‌های سورس اصلی از جمله MPL 2.0 باید حفظ شوند. پیش از توزیع، نام و نشان بررسی و سورس دقیق متناظر با نسخهٔ خروجی ارائه شود.

## ساخت آزمایشی

در Linux x86-64 از Python 3.12، git، curl، tar، zstd، Node 24 و پیش‌نیازهای [ساخت Android موزیلا](https://firefox-source-docs.mozilla.org/mobile/android/index.html) استفاده کنید. نسخه‌ها از python/mozboot/mozboot/android.py، android-packages.txt و Gradle wrapper گرفته شده‌اند.

- Temurin 25.0.5+8 در مسیر ~/.mozbuild/jdk/jdk-25.0.5+8 و متغیر JAVA_HOME
- ANDROID_HOME شامل platforms/android-37.2، build-tools/37.0.0، cmdline-tools/23.0، emulator و platform-tools
- Bundletool 1.18.3 در ~/.mozbuild/bundletool.jar و Gradle 9.9.1 از wrapper
- این مسیر از کتابخانه‌های ARM64 آمادهٔ موزیلا استفاده می‌کند. برای تغییر موتور باید حالت artifact را حذف و bootstrap کامل را روی ماشین پرظرفیت اجرا کرد. NDK در سورس r30 و حداقل Rust در Cargo.toml برابر 1.95.0 است.

از ریشهٔ مخزن، در فضای کار تازه اجرا کنید.

```sh
python3 -m unittest -v
bash toolchain.sh
```

برای بررسی سورس به‌تنهایی در پوشه‌ای تازه از python3 baseline.py --prepare-only استفاده کنید. اسکریپت پوشهٔ موجود mozilla را بازنویسی نمی‌کند. منابع Taskcluster ممکن است منقضی شوند. فقط پس از تطبیق هش از نسخهٔ ذخیره‌شده استفاده کنید.

گردش‌کار Verify P0 برای آزمون‌های پایتون است. ساخت اندروید با گزینهٔ baseline روی runner یک‌بارمصرف با برچسب fenix-p0 اجرا می‌شود. از runner مشترک دارای داده یا کلید خصوصی استفاده نکنید. فقط گزارش آزمون و lint برای بارگذاری تعریف شده است. APK محلی در mozilla/obj-android/gradle/build/mobile/android/fenix/app/outputs/apk/debug بررسی می‌شود.

[طرح جداسازی پروفایل](docs/ARCHITECTURE.md)

## نسخهٔ آزمایشی Black

برای ساخت در پوشهٔ تازه از `bash toolchain.sh --black` استفاده کنید. این گزینه همهٔ وصله‌های مرتب در patches را پس از بررسی با git apply اعمال می‌کند. برای بررسی فایل ساخته‌شده از `python3 verify_black6.py path/to/app.apk` با ANDROID_HOME تنظیم‌شده استفاده کنید. ABI مجاز برای APK فقط arm64-v8a است.

[نتایج واقعی P0 و P1 و محدودیت‌ها](HANDOFF.md)
