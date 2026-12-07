# BakiBot: flow Telegram (hasil test sebenar)


## 0. User baru belum /start

**User:** ⌨️ hai

```
Hai! Taip /start dulu untuk set plan 🙂
```


## 1. /start: set plan (dengan nombor salah macam dalam screenshot)

**User:** ⌨️ /start

```
Hai Aina! 👋 Saya BakiBot.
Saya bantu you tahu berapa baki duit makan & minyak setiap hari, dan simpan apa yang tak dibelanja.

Nak mula macam mana?
🧪 Cuba demo: tengok semua feature guna data contoh. Tak perlu isi apa-apa.
📝 Set plan sebenar: jawab 5 soalan pasal duit you (1 minit).
[🧪 Cuba demo dulu]
[📝 Set plan sebenar]
```

**User:** ⌨️ 1200

```
Pilih satu dulu 👇
[🧪 Cuba demo dulu]
[📝 Set plan sebenar]
```

**User:** 👆 [📝 Set plan sebenar]

```
✏️ (mesej dikemas kini)
Pilih satu dulu 👇
```

```
📝 Okay, jom set plan sebenar you. Isi nombor betul ya. (/batal untuk berhenti)

1/5 Berapa duit you ada sekarang untuk guna sampai duit masuk seterusnya?
Kira duit dalam akaun & tangan (elaun/gaji yang dah masuk, semua sekali).
Contoh: 600
```

**User:** ⌨️ empat ratus

```
Hmm, taip nombor je ya. Contoh: 300
```

**User:** ⌨️ 400.70

```
✅ Duit ada sekarang: RM400.70

2/5 Duit masuk seterusnya hari bulan berapa? (1–31)
Saya bahagi duit you ikut hari yang betul-betul tinggal sampai tarikh tu.
Contoh: 25
```

**User:** ⌨️ 40

```
Taip hari bulan, 1 hingga 31. Contoh: 25
```

**User:** ⌨️ 22

```
✅ Duit masuk seterusnya: 22 Dec, 15 hari lagi

3/5 Ada komitmen yang masih kena bayar sebelum 22 Dec? Tekan satu-satu, lepas tu tekan Siap.
Duit ada: RM400.70. Saya tunjuk baki lepas setiap komitmen.
Dah bayar semua / tiada? Tekan Siap terus.
[🏠 Sewa]  [📱 Bil phone]
[📶 Internet]  [🎵 Langganan]
[👨‍👩‍👧 Kirim family]  [🚌 Transport]
[💳 Ansuran]  [➕ Lain-lain]
[✅ Siap]  [⌨️ Taip total je]
```

**User:** 👆 [🚌 Transport]

```
🚌 Transport: berapa lagi kena bayar sebelum duit masuk? (baki boleh guna RM400.70)
```

**User:** ⌨️ 109

```
✅ 🚌 Transport RM109.00
Duit ada RM400.70 − komitmen RM109.00 = baki RM291.70
Ada lagi? Kalau dah habis, tekan ✅ Siap.
[🏠 Sewa]  [📱 Bil phone]
[📶 Internet]  [🎵 Langganan]
[👨‍👩‍👧 Kirim family]  [✓ 🚌 Transport RM109]
[💳 Ansuran]  [➕ Lain-lain]
[✅ Siap]  [⌨️ Taip total je]
```

**User:** 👆 [💳 Ansuran]

```
💳 Ansuran: berapa lagi kena bayar sebelum duit masuk? (baki boleh guna RM291.70)
```

**User:** ⌨️ 10400

```
❌ 💳 Ansuran RM10,400.00 terlalu tinggi.
Total komitmen jadi RM10,509.00, lebih dari duit you ada RM400.70.
Baki yang tinggal untuk ni: RM291.70 je, dan kena tinggal sikit untuk makan.

Taip semula jumlah yang betul (0 untuk buang).
Salah taip duit yang ada? Taip /plan untuk mula semula.
```

**User:** ⌨️ 100

```
✅ 💳 Ansuran RM100.00
Duit ada RM400.70 − komitmen RM209.00 = baki RM191.70
Ada lagi? Kalau dah habis, tekan ✅ Siap.
[🏠 Sewa]  [📱 Bil phone]
[📶 Internet]  [🎵 Langganan]
[👨‍👩‍👧 Kirim family]  [✓ 🚌 Transport RM109]
[✓ 💳 Ansuran RM100]  [➕ Lain-lain]
[✅ Siap]  [⌨️ Taip total je]
```

**User:** 👆 [✅ Siap]

```
✏️ (mesej dikemas kini)
✅ 💳 Ansuran RM100.00
Duit ada RM400.70 − komitmen RM209.00 = baki RM191.70
Ada lagi? Kalau dah habis, tekan ✅ Siap.
```

```
Komitmen you: RM209.00 sebelum duit masuk
🚌 Transport RM109 · 💳 Ansuran RM100
Baki lepas komitmen: RM191.70
```

```
4/5 Nak simpan berapa sebelum duit masuk seterusnya (15 hari)?
Baki sekarang: RM191.70, simpanan kena kurang dari ni supaya ada duit untuk makan.
💡 Supaya makan cukup (RM10.00/hari), simpanan + minyak elok tak lebih RM41.70.
Contoh: 100 (0 kalau tak pasti)
```

**User:** ⌨️ 20000

```
❌ Simpanan RM20,000.00 terlalu tinggi.
Baki lepas komitmen cuma RM191.70, dan kena tinggal sikit untuk makan & minyak.

Taip semula jumlah simpanan, kurang dari RM191.70. (0 kalau tak pasti)
```

**User:** ⌨️ 50

```
✅ Simpan RM50.00
Baki untuk makan & minyak: RM141.70 untuk 15 hari

5/5 Bajet minyak seminggu?
Kena bawah RM66.12 seminggu supaya ada duit makan.
💡 Makan paling kurang RM10.00/hari × 15 hari = RM150.00, dan baki dah kurang dari tu: jadi minyak sikit yang boleh je.
Contoh: 40 (0 kalau tiada kenderaan)
```

**User:** ⌨️ 70

```
❌ Minyak RM70.00/minggu × 15 hari = RM150.00, habis semua baki RM141.70 dan tak tinggal duit makan.

Taip semula bajet minyak seminggu, kurang dari RM66.12.
```

**User:** ⌨️ 10

```
📋 Plan you
Duit ada sekarang: RM400.70
− Komitmen: RM209.00
− Simpanan: RM50.00
− Minyak (RM10.00/minggu × 15 hari): RM21.43
= Untuk makan: RM120.27

➗ 15 hari sampai duit masuk = cadangan RM8.01/hari

⚠️ RM8.01/hari tak cukup untuk makan. Makan kena didahulukan, simpanan & minyak boleh dikurangkan dulu.

Cadangan saya (makan dulu):
• Simpanan RM50.00 → RM20.27
= Makan jadi RM10.00/hari

Atau kekal plan asal: pilih atau taip bajet sehari (maksimum RM8.01).
[✅ Guna cadangan: makan RM10/hari]
[✏️ Ubah simpanan & minyak sendiri]
[RM8.01]  [RM8]  [RM6]
```

**User:** ⌨️ 50

```
❌ RM50.00/hari × 15 hari = RM750.00, lebih dari duit makan you RM120.27.

Taip semula, maksimum RM8.01/hari.
```

**User:** 👆 [✅ Guna cadangan: makan RM10/hari]

```
✏️ (mesej dikemas kini)
📋 Plan you
Duit ada sekarang: RM400.70
− Komitmen: RM209.00
− Simpanan: RM50.00
− Minyak (RM10.00/minggu × 15 hari): RM21.43
= Untuk makan: RM120.27

➗ 15 hari sampai duit masuk = cadangan RM8.01/hari

⚠️ RM8.01/hari tak cukup untuk makan. Makan kena didahulukan, simpanan & minyak boleh dikurangkan dulu.

Cadangan saya (makan dulu):
• Simpanan RM50.00 → RM20.27
= Makan jadi RM10.00/hari

Atau kekal plan asal: pilih atau taip bajet sehari (maksimum RM8.01).
```

```
📋 Plan you
Duit ada sekarang: RM400.70
− Komitmen: RM209.00
− Simpanan: RM20.27
− Minyak (RM10.00/minggu × 15 hari): RM21.43
= Untuk makan: RM150.00

➗ 15 hari sampai duit masuk = cadangan RM10.00/hari

Nak guna berapa sehari? Pilih atau taip sendiri (tak boleh lebih dari cadangan).
[RM10]  [RM8]  [RM5]
```

**User:** ⌨️ 3

```
✅ Siap! Bajet makan RM3.00/hari, minyak RM10.00/minggu.
💡 Bawah cadangan, jadi lebih kurang RM105.00 extra boleh masuk tabung sebelum duit masuk.

Lepas bayar, tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah, pilih jumlah. Siap! 👇

Hari ni saya akan tanya makan malam (20:00), lepas tu hantar ringkasan pukul 22:00.
Feature lain semua dalam ☰ Menu kat bawah.
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```

```
📊 Satu lagi: you ada dashboard sendiri!

Telegram untuk rekod cepat. Dashboard untuk tengok gambaran penuh:
• 🏠 Baki hari ni & berapa hari lagi sampai duit masuk
• 📈 Graf belanja: makan, minyak, lain, ikut hari & minggu
• 📜 Sejarah semua belanja (boleh edit / padam)
• 🐷 Tabung & 👥 Geng Jimat
• ⏰ Setting: tukar bajet makan, minyak & masa peringatan

Buka bila-bila: butang Dashboard tepi kotak taip, ☰ Menu, atau taip /web.
Link browser tu peribadi, jangan kongsi ya. Ia kekal aktif selagi you guna BakiBot; tamat kalau tak guna langsung 30 hari.
[📊 Buka dashboard]
[🌐 Buka di browser / laptop]
```


## 2. Log belanja dengan butang 🍛 Makan / ⛽ Minyak / 📦 Lain

**User:** ⌨️ 🍛 Makan

```
➕ 🍛 Makan, berapa?
[RM5]  [RM8]  [RM12]
[✍️ Jumlah lain]
```

**User:** 👆 [RM5]

```
✏️ (mesej dikemas kini)
➕ 🍛 Makan RM5
```

```
✅ RM5.00
🍛 Makan

Makan hari ni: terlebih RM2.00 (bajet RM3.00)
Baki minyak minggu ni: RM10.00
🐷 Tabung: RM0.00

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM2.86/hari supaya cukup sampai 22 Dec.
[Tukar ⛽ Minyak]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```

**User:** 👆 [Tukar ⛽ Minyak]

*(notifikasi kecil: Ditukar ✅)*

```
✏️ (mesej dikemas kini)
✅ RM5.00
⛽ Minyak

Baki makan hari ni: RM3.00 (bajet RM3.00)
Baki minyak minggu ni: RM5.00
🐷 Tabung: RM0.00
[Tukar 🍛 Makan]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```

**User:** 👆 [➕ Tambah lagi]

```
➕ Nak tambah apa?
[🍛 Makan]  [⛽ Minyak]  [📦 Lain]
[✖️ Batal]
```

**User:** 👆 [📦 Lain]

```
✏️ (mesej dikemas kini)
➕ 📦 Lain, berapa?
[RM10]  [RM20]  [RM30]
[✍️ Jumlah lain]  [↩️ Balik]
```

**User:** 👆 [✍️ Jumlah lain]

```
✏️ (mesej dikemas kini)
➕ 📦 Lain
```

```
📦 Lain: taip jumlah.
(/batal untuk batal)
(kotak taip: "cth: 8.50")
```

**User:** ⌨️ 15

```
✅ RM15.00
📦 Lain

Baki makan hari ni: RM3.00 (bajet RM3.00)
Baki minyak minggu ni: RM5.00
🐷 Tabung: RM0.00
[Tukar 🍛 Makan]  [Tukar ⛽ Minyak]
[➕ Tambah lagi]  [↩️ Undo]
```

**User:** 👆 [↩️ Undo]

*(notifikasi kecil: Dipadam 🗑)*

```
✏️ (mesej dikemas kini)
🗑 RM15.00 📦 Lain dipadam

Baki makan hari ni: RM3.00 (bajet RM3.00)
Baki minyak minggu ni: RM5.00
🐷 Tabung: RM0.00
```

**User:** ⌨️ ⛽ Minyak

```
➕ ⛽ Minyak, berapa?
[RM5]  [RM10]  [RM20]
[✍️ Jumlah lain]
```

**User:** 👆 [RM10]

```
✏️ (mesej dikemas kini)
➕ ⛽ Minyak RM10
```

```
✅ RM10.00
⛽ Minyak

Baki makan hari ni: RM3.00 (bajet RM3.00)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM0.00
⛽ Bajet minyak minggu ni dah lebih.
[Tukar 🍛 Makan]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```


## 3. Taip terus tanpa butang

**User:** ⌨️ makan 12 nasi lemak

```
✅ RM12.00 · nasi lemak
🍛 Makan

Makan hari ni: terlebih RM9.00 (bajet RM3.00)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM0.00

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM2.36/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
[Tukar ⛽ Minyak]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```

**User:** ⌨️ m 20

```
✅ RM20.00
⛽ Minyak

Makan hari ni: terlebih RM9.00 (bajet RM3.00)
Minyak minggu ni: terlebih RM25.00
🐷 Tabung: RM0.00

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM2.36/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
[Tukar 🍛 Makan]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```

**User:** ⌨️ abc

```
Tak faham 😅 Lepas bayar, tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah, pilih jumlah. Siap! 👇
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```


## 4. Butang bawah chat: 📊 Baki, 🐷 Tabung

**User:** ⌨️ 📊 Baki

```
Makan hari ni: terlebih RM9.00 (bajet RM3.00)
Minyak minggu ni: terlebih RM25.00
🐷 Tabung: RM0.00
📅 Payday 22 Dec: 15 hari lagi

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM2.36/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
```

**User:** ⌨️ 🐷 Tabung

```
🐷 Tabung: RM0.00
Simpan dari bajet makan bulan ni: RM0.00

Tabung bertambah bila belanja makan bawah bajet hari tu. Duit sebenar kekal dalam akaun you, ini cuma kiraan.
```


## 5. ☰ Menu: Belanja hari ni, Padam rekod terakhir

**User:** ⌨️ ☰ Menu

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** 👆 [📋 Belanja hari ni]

```
Hari ni
⛽ 17:12 Minyak: RM5.00
⛽ 17:12 Minyak: RM10.00
🍛 17:12 nasi lemak: RM12.00
⛽ 17:12 Minyak: RM20.00
```

**User:** 👆 [↩️ Padam rekod terakhir]

```
Padam rekod terakhir: RM20.00 ⛽ Minyak?
[🗑 Ya, padam]  [Tak jadi]
```

**User:** 👆 [Tak jadi]

```
✏️ (mesej dikemas kini)
Okay 👍
```

**User:** 👆 [↩️ Padam rekod terakhir]

```
Padam rekod terakhir: RM20.00 ⛽ Minyak?
[🗑 Ya, padam]  [Tak jadi]
```

**User:** 👆 [🗑 Ya, padam]

*(notifikasi kecil: Dipadam 🗑)*

```
✏️ (mesej dikemas kini)
🗑 RM20.00 ⛽ Minyak dipadam

Makan hari ni: terlebih RM9.00 (bajet RM3.00)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM0.00
```


## 6. ☰ Menu: Ada duit masuk

**User:** 👆 [💰 Ada duit masuk]

```
💰 Duit apa yang masuk?
[Elaun / gaji]
[Hadiah / duit raya]
[Hutang dibayar balik]
[Pinjam]
```

**User:** 👆 [Hadiah / duit raya]

```
✏️ (mesej dikemas kini)
💰 Duit apa yang masuk?
```

```
Hadiah / duit raya: berapa ringgit?
(/batal untuk batal)
(kotak taip: "cth: 200")
```

**User:** ⌨️ 100

```
🎉 RM100.00 masuk! Nak guna macam mana?
[Bagi dua: RM50.00 tabung + RM50.00 makan]
[Semua tabung]  [Semua makan]
```

**User:** 👆 [Bagi dua: RM50.00 tabung + RM50.00 makan]

```
✏️ (mesej dikemas kini)
🎉 RM100.00 masuk! Nak guna macam mana?
```

```
✅ RM50.00 ke bajet makan, RM50.00 ke tabung.
Bajet makan hari ni: RM6.33 (sebelum ni RM3.00)
🐷 Tabung: RM50.00
```

**User:** ⌨️ /duitmasuk

```
💰 Duit apa yang masuk?
[Elaun / gaji]
[Hadiah / duit raya]
[Hutang dibayar balik]
[Pinjam]
```

**User:** 👆 [Pinjam]

```
✏️ (mesej dikemas kini)
💰 Duit apa yang masuk?
```

```
Pinjam: berapa ringgit?
(/batal untuk batal)
(kotak taip: "cth: 200")
```

**User:** ⌨️ 30

```
RM30.00: Dicatat sebagai hutang 📝 Bajet tak berubah. Jangan lupa bayar balik ya!
```


## 7. ☰ Menu: Geng Jimat (buat, join, keluar)

**User:** ⌨️ ☰ Menu

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** 👆 [👥 Geng Jimat]

```
👥 Geng Jimat

Berjimat lagi senang bila ada geng 💪
Join geng kawan guna kod dia, atau buat geng sendiri. Lawan streak, cari juara minggu, dan cheer kawan yang tengah struggle.

Kawan cuma nampak streak & on track hari ni, bukan jumlah duit.
[🔑 Masuk kod]  [➕ Buat geng]
```

**User:** 👆 [➕ Buat geng]

```
➕ Nak namakan geng apa?
(/batal untuk batal)
(kotak taip: "cth: Geng Kolej")
```

**User:** ⌨️ Geng Kolej

```
🎉 Geng Kolej siap!

Kongsi kod ni dengan kawan: X9JJGZ
Dorang taip /geng X9JJGZ dalam bot, atau masuk kod kat website.
```

**User:** ⌨️ /geng

```
👥 Geng Jimat

Geng Kolej · kod X9JJGZ
🟩⬜ 1/2 on track hari ni

▫️ Kawan ✅
▫️ Aina (you) ⚠️
💪 Hari ni terlebih sikit, takpe. Esok mula fresh, geng you ada dengan you!

Kawan cuma nampak streak & on track hari ni, bukan jumlah duit you.
[👏 Kawan]
[🔑 Masuk kod]  [➕ Buat geng]
[🚪 Keluar geng]
```

**User:** 👆 [👏 Kawan]

*(notifikasi kecil: 👏 Cheer dihantar ke Kawan!)*

```
✏️ (mesej dikemas kini)
👥 Geng Jimat

Geng Kolej · kod X9JJGZ
🟩⬜ 1/2 on track hari ni

▫️ Kawan ✅ · 👏1
▫️ Aina (you) ⚠️
💪 Hari ni terlebih sikit, takpe. Esok mula fresh, geng you ada dengan you!

Kawan cuma nampak streak & on track hari ni, bukan jumlah duit you.
[✓ Kawan]
[🔑 Masuk kod]  [➕ Buat geng]
[🚪 Keluar geng]
```

**User:** 👆 [✓ Kawan]

*(notifikasi kecil: Dah cheer dia hari ni 👍)*

**User:** ⌨️ /geng

```
👥 Geng Jimat

Geng Kolej · kod X9JJGZ
🟩⬜ 1/2 on track hari ni

▫️ Kawan ✅ · 👏1
▫️ Aina (you) ⚠️
💪 Hari ni terlebih sikit, takpe. Esok mula fresh, geng you ada dengan you!

Kawan cuma nampak streak & on track hari ni, bukan jumlah duit you.
[✓ Kawan]
[🔑 Masuk kod]  [➕ Buat geng]
[🚪 Keluar geng]
```

**User:** 👆 [🚪 Keluar geng]

```
✏️ (mesej dikemas kini)
Nak keluar geng mana?
[🚪 Geng Kolej]
[↩️ Balik]
```

**User:** 👆 [🚪 Geng Kolej]

```
✏️ (mesej dikemas kini)
👥 Geng Jimat

Berjimat lagi senang bila ada geng 💪
Join geng kawan guna kod dia, atau buat geng sendiri. Lawan streak, cari juara minggu, dan cheer kawan yang tengah struggle.

Kawan cuma nampak streak & on track hari ni, bukan jumlah duit.
[🔑 Masuk kod]  [➕ Buat geng]
```


## 8. ☰ Menu: Ubah plan, lepas tu /batal

**User:** ⌨️ ☰ Menu

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** 👆 [📝 Ubah plan]

```
📝 Ubah plan bulanan: 5 soalan. Plan lama kekal sampai you habis jawab (/batal untuk berhenti).

1/5 Berapa duit you ada sekarang untuk guna sampai duit masuk seterusnya?
Contoh: 600
```

**User:** ⌨️ /batal

```
Okay, dibatalkan. Plan lama kekal 👍
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```

**User:** ⌨️ 📊 Baki

```
Makan hari ni: terlebih RM5.67 (bajet RM6.33)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM50.00
📅 Payday 22 Dec: 15 hari lagi

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM5.93/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
```


## 9. Peringatan automatik: check-in makan & ringkasan malam

```
🍛 Dah makan tengah hari? Berapa?
[RM5]  [RM8]  [RM12]
[Belum / tak makan]  [Lain jumlah]
```

**User:** 👆 [Lain jumlah]

```
✏️ (mesej dikemas kini)
🍛 Dah makan tengah hari? Berapa?
```

```
🍛 Berapa ringgit?
(/batal untuk batal)
(kotak taip: "cth: 9.50")
```

**User:** ⌨️ 6.50

```
✅ RM6.50
🍛 Makan

Makan hari ni: terlebih RM12.17 (bajet RM6.33)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM50.00

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM5.46/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
[Tukar ⛽ Minyak]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```

```
📊 Ringkasan hari ni
⛽ 17:12 Minyak: RM5.00
⛽ 17:12 Minyak: RM10.00
🍛 17:12 nasi lemak: RM12.00
🍛 17:12 Makan: RM6.50

Makan RM18.50 / RM6.33: terlebih RM12.17

Ada yang tertinggal?
[✅ Semua betul]
[➕ Ada belanja lupa]  [💰 Ada duit masuk]
```

**User:** 👆 [➕ Ada belanja lupa]

```
Apa yang lupa?
[🍛 RM5]  [🍛 RM6.50]  [🍛 RM12]
[⛽ Minyak]  [Taip sendiri]
```

**User:** 👆 [🍛 RM5]

```
✏️ (mesej dikemas kini)
Apa yang lupa?
```

```
✅ RM5.00
🍛 Makan

Makan hari ni: terlebih RM17.17 (bajet RM6.33)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM50.00

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM5.11/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
[Tukar ⛽ Minyak]  [Tukar 📦 Lain]
[➕ Tambah lagi]  [↩️ Undo]
```

```
Ada lagi?
[Tak, dah semua ✅]  [Ada lagi]
```

**User:** 👆 [Tak, dah semua ✅]

```
✏️ (mesej dikemas kini)
Ada lagi?
```

```
Okay, noted! Esok cuba lagi 💪 Jumpa esok 👋
```


## 10. Command yang ditaip

**User:** ⌨️ /baki

```
Makan hari ni: terlebih RM17.17 (bajet RM6.33)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM50.00
📅 Payday 22 Dec: 15 hari lagi

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM5.11/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
```

**User:** ⌨️ /hari

```
Hari ni
⛽ 17:12 Minyak: RM5.00
⛽ 17:12 Minyak: RM10.00
🍛 17:12 nasi lemak: RM12.00
🍛 17:12 Makan: RM6.50
🍛 17:12 Makan: RM5.00
```

**User:** ⌨️ /tabung

```
🐷 Tabung: RM50.00
Simpan dari bajet makan bulan ni: RM0.00

Tabung bertambah bila belanja makan bawah bajet hari tu. Duit sebenar kekal dalam akaun you, ini cuma kiraan.
```

**User:** ⌨️ /web

```
📊 Dashboard BakiBot
• 🏠 Baki hari ni & berapa hari lagi sampai duit masuk
• 📈 Graf belanja: makan, minyak, lain, ikut hari & minggu
• 📜 Sejarah semua belanja (boleh edit / padam)
• 🐷 Tabung & 👥 Geng Jimat
• ⏰ Setting: tukar bajet makan, minyak & masa peringatan

Butang pertama buka terus dalam Telegram. Butang kedua untuk browser biasa; link tu peribadi, jangan kongsi ya. Ia kekal aktif selagi you guna BakiBot, dan tamat kalau tak guna langsung 30 hari.
[📊 Buka dashboard]
[🌐 Buka di browser / laptop]
```

**User:** ⌨️ /help

```
Lepas bayar, tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah, pilih jumlah. Siap! 👇
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** ⌨️ /menu

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** ⌨️ /batal

```
Okay, dibatalkan 👍
```

**User:** ⌨️ /undo

```
🗑 Dipadam: RM5.00 🍛 Makan

Makan hari ni: terlebih RM12.17 (bajet RM6.33)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM50.00
```


## 11. ☰ Menu: Cuba demo

**User:** ⌨️ ☰ Menu

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** 👆 [🧪 Cuba demo]

```
Mod demo akan ganti data you dengan data contoh. Teruskan?

Data sebenar you disimpan 7 hari: habis cuba, taip /padam kemudian /start untuk pulihkan.
[Ya, guna data contoh]  [Tak jadi]
```

**User:** 👆 [Ya, guna data contoh]

```
✏️ (mesej dikemas kini)
Mod demo akan ganti data you dengan data contoh. Teruskan?

Data sebenar you disimpan 7 hari: habis cuba, taip /padam kemudian /start untuk pulihkan.
```

```
🐷
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```

```
🧪 Mod demo siap!

Saya dah isi 7 minggu belanja contoh, tabung, streak, semakan hari gaji dan satu Geng demo, supaya you boleh tengok semua feature sekarang.

Biasanya mesej-mesej ni datang sendiri ikut masa (waktu makan, 10 malam, hari gaji). Tekan butang untuk cuba terus 👇

Nak tambah belanja? Tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah.
Habis cuba? /padam untuk buang data demo, kemudian /start untuk plan sendiri.

📊 Jangan lupa dashboard! Tekan Buka dashboard kat bawah untuk tengok graf, sejarah 7 minggu & tabung contoh dalam satu skrin.
[🍛 Check-in waktu makan]
[🌙 Ringkasan malam]
[📅 Semakan hari gaji]
[👥 Geng Jimat]
[📊 Buka dashboard]
```

**User:** 👆 [🍛 Check-in waktu makan]

```
🍛 Dah makan tengah hari? Berapa?
[RM6.50]  [RM8]  [RM11]
[Belum / tak makan]  [Lain jumlah]
```

**User:** 👆 [Belum / tak makan]

```
✏️ (mesej dikemas kini)
🍛 Dah makan tengah hari? Berapa?
```

```
Okay! Nanti log bila dah makan ya 👍
```

**User:** 👆 [🌙 Ringkasan malam]

```
📊 Ringkasan hari ni
🍛 08:30 Kafe Fakulti: RM6.50

Makan RM6.50 / RM19.48 ✅
🐷 +RM12.98 akan masuk tabung malam ni

Ada yang tertinggal?
[✅ Semua betul]
[➕ Ada belanja lupa]  [💰 Ada duit masuk]
```

**User:** 👆 [✅ Semua betul]

```
✏️ (mesej dikemas kini)
📊 Ringkasan hari ni
🍛 08:30 Kafe Fakulti: RM6.50

Makan RM6.50 / RM19.48 ✅
🐷 +RM12.98 akan masuk tabung malam ni

Ada yang tertinggal?
```

```
Mantap! 🔥 Streak 10 hari. Jumpa esok 👋
```

**User:** 👆 [📅 Semakan hari gaji]

```
📅 Bulan lepas dah tamat (23 Oct – 22 Nov)
🐷 Tabung: RM192.50
🎯 Goal Earphone baru: RM192.50 / RM900.00 (21%), belum capai

Kenapa tak capai bulan ni? Pilih satu. Takpe, ini untuk bantu you plan bulan depan 🙏
[🍛 Makan terlebih]  [🎉 Belanja tak dirancang]
[📚 Keperluan belajar]  [🚑 Kecemasan]
[💸 Duit masuk lambat / kurang]  [🎯 Goal terlalu tinggi]
[✍️ Lain-lain]
```

**User:** 👆 [📚 Keperluan belajar]

```
✏️ (mesej dikemas kini)
📅 Bulan lepas dah tamat (23 Oct – 22 Nov)
🐷 Tabung: RM192.50
🎯 Goal Earphone baru: RM192.50 / RM900.00 (21%), belum capai

Kenapa tak capai bulan ni? Pilih satu. Takpe, ini untuk bantu you plan bulan depan 🙏
```

```
Noted: 📚 Keperluan belajar 👍
```

```
Nak bawa tabung RM192.50 ke bulan depan?
[✅ Bawa ke bulan depan]
[🔄 Mula semula (RM0)]
```

**User:** 👆 [✅ Bawa ke bulan depan]

```
✏️ (mesej dikemas kini)
Nak bawa tabung RM192.50 ke bulan depan?
```

```
✅ Tabung dibawa ke bulan depan. Jom capai goal bulan ni 💪

💰 Duit baru masuk? Tekan ☰ Menu → 📝 Ubah plan, supaya bajet bulan ni ikut duit yang you ada sekarang.
Nak ubah goal? Buka /web → Tabung.
```

**User:** 👆 [👥 Geng Jimat]

```
👥 Geng Jimat

Geng Demo · kod GENG26
🟩🟩🟩⬜ 3/4 on track hari ni
🏆 Juara minggu lepas: Ravi
🐷 Tabung geng minggu ni: RM0.00

🥇 Ravi 🔥11 ⚠️
🥈 Mei Ling 🔥10 ✅
🥉 Aina (you) 🔥9 ✅
▫️ Hana 🔥9 ✅
👏 Ravi perlukan semangat hari ni. Tekan Cheer!

Kawan cuma nampak streak & on track hari ni, bukan jumlah duit you.
[👏 Ravi]  [👏 Mei Ling]
[👏 Hana]
[🔑 Masuk kod]  [➕ Buat geng]
[🚪 Keluar geng]
```


## 12. ☰ Menu: Data & akaun → Padam semua data, lepas tu pulihkan

**User:** ⌨️ ☰ Menu

```
☰ Menu: tekan apa you nak 👇
[📊 Baki hari ni]  [📋 Belanja hari ni]
[↩️ Padam rekod terakhir]  [🐷 Tabung]
[💰 Ada duit masuk]  [📝 Ubah plan]
[👥 Geng Jimat]  [🧪 Cuba demo]
[📊 Buka dashboard]
[⚙️ Data & akaun]
```

**User:** 👆 [⚙️ Data & akaun]

```
⚙️ Data & akaun

Data you disimpan untuk kira baki dan tabung je, tak dikongsi.
Nak ubah plan atau peringatan? Guna 📝 Ubah plan, atau Setting dalam dashboard.
[◀️ Kembali ke menu]
[🗑 Padam semua data]
```

**User:** 👆 [🗑 Padam semua data]

```
⚠️ Padam data demo?
[Tak jadi, simpan data]
[🗑 Ya, padam semua]
```

**User:** 👆 [Tak jadi, simpan data]

```
✏️ (mesej dikemas kini)
Okay, data kekal 👍
```

**User:** ⌨️ /padam

```
⚠️ Padam data demo?
[Tak jadi, simpan data]
[🗑 Ya, padam semua]
```

**User:** 👆 [🗑 Ya, padam semua]

```
✏️ (mesej dikemas kini)
🗑 Data demo dipadam.

♻️ Data lama you (dipadam 7 Dec) masih boleh dipulihkan sampai 14 Dec.

Atau taip /start untuk mula baru.
[♻️ Pulihkan data saya]
```

**User:** ⌨️ 📊 Baki

```
Hai! Taip /start dulu untuk set plan 🙂
```

**User:** ⌨️ /start

```
♻️ Data lama you (dipadam 7 Dec) masih boleh dipulihkan sampai 14 Dec.
Nak guna semula data tu?
[♻️ Pulihkan data saya]
```

```
Hai Aina! 👋 Saya BakiBot.
Saya bantu you tahu berapa baki duit makan & minyak setiap hari, dan simpan apa yang tak dibelanja.

Nak mula macam mana?
🧪 Cuba demo: tengok semua feature guna data contoh. Tak perlu isi apa-apa.
📝 Set plan sebenar: jawab 5 soalan pasal duit you (1 minit).
[🧪 Cuba demo dulu]
[📝 Set plan sebenar]
```

**User:** 👆 [♻️ Pulihkan data saya]

```
✏️ (mesej dikemas kini)
♻️ Data lama you (dipadam 7 Dec) masih boleh dipulihkan sampai 14 Dec.
Nak guna semula data tu?
```

```
♻️ Data you dah dipulihkan! Plan, belanja & tabung semua kembali.

Lepas bayar, tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah, pilih jumlah. Siap! 👇

Hari ni saya akan tanya makan malam (20:00), lepas tu hantar ringkasan pukul 22:00.
Feature lain semua dalam ☰ Menu kat bawah.
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```

**User:** ⌨️ 📊 Baki

```
Makan hari ni: terlebih RM12.17 (bajet RM6.33)
Minyak minggu ni: terlebih RM5.00
🐷 Tabung: RM50.00
📅 Payday 22 Dec: 15 hari lagi

⚠️ Terlebih sikit hari ni. Jangan risau 🙏 Esok bajet jadi RM5.46/hari supaya cukup sampai 22 Dec.
⛽ Bajet minyak minggu ni dah lebih.
```


## 13. Tersilap padam data sebenar: pulihkan terus

**User:** ⌨️ /padam

```
⚠️ Padam 7 rekod belanja, tabung RM50.00, plan & geng you?

Tersilap tekan nanti? Data boleh dipulihkan dalam 7 hari.
[Tak jadi, simpan data]
[🗑 Ya, padam semua]
```

**User:** 👆 [🗑 Ya, padam semua]

```
✏️ (mesej dikemas kini)
🗑 Semua data dipadam, dan peringatan dihentikan.

Tersilap tekan? Data lama you (dipadam 7 Dec) masih boleh dipulihkan sampai 14 Dec. Lepas tu ia dipadam terus.

Taip /start kalau nak mula baru.
[♻️ Pulihkan data saya]
```

**User:** 👆 [♻️ Pulihkan data saya]

```
✏️ (mesej dikemas kini)
🗑 Semua data dipadam, dan peringatan dihentikan.

Tersilap tekan? Data lama you (dipadam 7 Dec) masih boleh dipulihkan sampai 14 Dec. Lepas tu ia dipadam terus.

Taip /start kalau nak mula baru.
```

```
♻️ Data you dah dipulihkan! Plan, belanja & tabung semua kembali.

Lepas bayar, tekan 🍛 Makan, ⛽ Minyak atau 📦 Lain kat bawah, pilih jumlah. Siap! 👇

Hari ni saya akan tanya makan malam (20:00), lepas tu hantar ringkasan pukul 22:00.
Feature lain semua dalam ☰ Menu kat bawah.
(butang bawah chat: 🍛 Makan ⛽ Minyak 📦 Lain | 📊 Baki 🐷 Tabung ☰ Menu)
```

**User:** ⌨️ /padam

```
⚠️ Padam 7 rekod belanja, tabung RM50.00, plan & geng you?

Tersilap tekan nanti? Data boleh dipulihkan dalam 7 hari.
[Tak jadi, simpan data]
[🗑 Ya, padam semua]
```

**User:** 👆 [🗑 Ya, padam semua]

```
✏️ (mesej dikemas kini)
🗑 Semua data dipadam, dan peringatan dihentikan.

Tersilap tekan? Data lama you (dipadam 7 Dec) masih boleh dipulihkan sampai 14 Dec. Lepas tu ia dipadam terus.

Taip /start kalau nak mula baru.
[♻️ Pulihkan data saya]
```

**User:** ⌨️ 📊 Baki

```
Hai! Taip /start dulu untuk set plan 🙂
```
