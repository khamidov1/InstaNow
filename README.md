# Instagram yuklovchi Telegram bot

Instagram post, reel va story havolasini qayta ishlaydigan ixcham Python bot. Telegram Business shaxsiy chatlari va bot alohida qo'shilgan guruhlarni qo'llaydi. Faqat havolaning o'zidan iborat xabarlar qayta ishlanadi. Media muvaffaqiyatli yuborilgandan keyin link o'chiriladi; o'chirishga ruxsat bo'lmasa, link saqlanadi. Rasmlar sifatni saqlash uchun fayl sifatida jo'natiladi.

## Cheklovlar

- Telegram Business faqat tanlangan shaxsiy chatlarda ishlaydi; guruh uchun botni guruhga alohida qo'shing. Business nomidan javob uchun so'nggi 24 soatda suhbatdoshdan xabar kelgan bo'lishi va tegishli ruxsatlar kerak. Yuborilgan xabarlarni o'chirish huquqi ham talab qilinadi. Telegram ayrim holatlarda egasining xabarini o'chirishga ruxsat bermasligi mumkin: bunda fayl yuborilgan bo'lsa ham link qoladi.
- Guruhda faqat OWNER_ID egasining xabari qayta ishlanadi. Bot administrator bo'lishi va xabarlarni o'chirish huquqiga ega bo'lishi kerak. @BotFather orqali Group Privacy o'chirilmasa, oddiy xabarlarni ko'rmaydi.
- Instagram himoyasi va cheklovlari o'zgarib turadi: ba'zi postlar, storylar, yopiq profillar va rasmlar yuklanmasligi mumkin. Story uchun ko'pincha Instagram cookies kerak, cookies ham ishlashni kafolatlamaydi. Faqat ko'rishga va yuklashga huquqingiz bo'lgan materiallardan foydalaning. Mavjud videoning sifatini oladi; videoga allaqachon qo'shilgan watermarkni olib tashlamaydi.
- 45 MiB dan katta har bir fayl rad etiladi, maksimal 10 ta media. Hozirgi kod videolarni qayta kodlamaydi. Yuklash diska yoziladi va tugagandan so'ng o'chiriladi. So'rovlar band bo'lganda navbatga qo'yilmaydi: qayta yuborish kerak. Foto-story va aralash karusellarning qo'llanishi kafolatlanmaydi.
- Bot oddiy shaxsiy chatida faqat OWNER_ID dan foydalanadi. Havola boshqa matn bilan birga yuborilsa ishlanmaydi. Telegram linkni o'chira olmasa yoki media yuborilishi yarim yo'lda to'xtasa, asl xabar qoladi; oldin yuborilgan media takrorlanishi mumkin.

## Ishga tushirish

1. Docker va Docker Compose o'rnating. @BotFather dan bot oching, token oling va Bot Settings ichida Business/Secretary Mode ni yoqing. Guruh uchun Group Privacy ni o'chiring.
2. `.env.example` fayldan `.env` yarating. `BOT_TOKEN` va `OWNER_ID` ni to'ldiring (username emas, raqamli user ID). Tokenni hech kimga yubormang. Avval ishlatilgan bot tokeni oshkor bo‘lgan bo‘lsa, @BotFather orqali `/revoke` bilan bekor qiling va yangi token oling. `secrets` nomli papka yarating.
3. Terminalda loyiha papkasida:

```bash
docker compose up -d --build
docker compose logs -f
```

4. Telegram Settings → Telegram Business → Chatbots / Chatlarni avtomatlashtirish orqali botni ulang. Kerakli shaxsiy chatlarni tanlang va javob berish hamda xabarlarni o'chirish ruxsatlarini yoqing. Nomlar Telegram versiyasida farq qilishi mumkin.
5. Guruh uchun botni guruhga qo'shing, admin qilib xabarlarni o'chirish ruxsatini bering. So'ng OWNER_ID hisobidan Instagram linkini alohida xabarda yuboring.
6. To'xtatish: `docker compose down`. Yangilash: `docker compose build --pull --no-cache` va `docker compose up -d`.

## Render deploy

1. Render Dashboard'da `New` → `Blueprint` orqali loyiha ildizidagi `render.yaml` faylini tanlang.
2. `BOT_TOKEN` va `OWNER_ID` Render Environment Variables bo'limida kiriting.
3. Deploy qiling. Render `https://<service-name>.onrender.com/health` manzilini health check sifatida ishlatadi.
4. Instance o'chib qolishini oldini olish uchun tashqi cron/monitoring xizmatidan bu manzilni har 5 minutda `GET` qilishini yoqing. Masalan UptimeRobot yoki cron-job.org buni qiladi.

Bu ping faqat HTTP service'ni uyg'oq tutadi; Telegram xabarlarni alohida polling orqali qabul qiladi.

## Instagram cookies (ixtiyoriy)

Instagramga brauzer orqali kiring va Netscape formatidagi cookies faylini xavfsiz usulda eksport qiling. `secrets/cookies.txt` ga joylang, fayl faqat o'zingizga ochiq bo'lsin. Cookies akkauntga kirish huquqini beradi: uni yubormang va Git'ga kiritmang. Bot faylni vaqtinchalik nusxa qilib yt-dlp ga uzatadi; Instaloader rasm fallback bu cookies faylidan foydalanmaydi. Yangi cookies kerak bo'lishi mumkin.

## Diagnostika

`docker compose logs -f` orqali holatni ko'ring. Business ulanishida foydalanuvchi ID Telegram API dan olinadi, qayta ishga tushganda qayta so'raladi. Xatoda avval bot huquqlari, chat tanlovi, 24 soat cheklovi, Instagram kirish huquqi va fayl hajmini tekshiring. Bot tokeni yoki cookies'ni loglarga kiritmang. Telegram va Instagram ulanishisiz yakuniy sinov amalga oshmaydi.
