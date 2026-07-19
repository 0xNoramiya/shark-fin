# Skrip Video 3rd Submission — Tim 418 (P0668)

Panduan menetapkan **maksimal 180 detik**, terbagi jadi *one-minute pitch*
(0–60) dan *two-minutes demo* (60–180). Blok waktu di bawah mengikuti tabel
rekomendasi panduan hlm. 8 dan hlm. 12 persis.

Total narasi ±440 kata, pas untuk tempo bicara Indonesia yang jelas
(±2,5 kata/detik). Kalau terasa buru-buru saat rekaman, potong kalimat, jangan
percepat bicara.

---

## Bagian 1 — One-Minute Pitch (0–60 detik)

### 0–5 dtk · Nama tim, judul, hook

**Visual:** Logo SHARK-Fin di layar hitam. Teks: `Tim 418 · SHARK-Fin`.

> Tim 418. SHARK-Fin. Bank tahu datanya bocor dari orang lain.

---

### 5–15 dtk · Pengguna utama, pain point, dampak

**Visual:** Tiga potongan berita berurutan (BRI Life 2021, BPJS Kesehatan 2021,
paspor RI 2023), lalu angka besar: `168 hari` bersebelahan dengan `24 jam`.

> BRI Life. BPJS Kesehatan. Paspor RI. Ketiganya terungkap oleh pihak luar.
> Padahal SEOJK 29 memberi bank cuma 24 jam untuk melapor, sementara rata-rata
> kebocoran baru ketahuan setelah 168 hari.

---

### 15–35 dtk · Use case utama + cuplikan demo

**Visual:** Screen recording dashboard. Feed ancaman bergulir, kursor menyaring
severity `KRITIS`, membuka satu temuan, menekan tombol draft OJK. Cepat saja,
detailnya nanti di bagian demo.

> SHARK-Fin memantau Telegram, paste site, GitHub, dan Google Search untuk data
> keuangan Indonesia yang bocor. Analis SOC membuka dashboard, temuannya sudah
> terurut berdasarkan skor risiko. Ia membuka yang paling parah, lalu satu
> tombol menyiapkan draft notifikasi OJK.

---

### 35–45 dtk · Logika inti, data, teknologi

**Visual:** Diagram empat kotak: `Kumpulkan → Kenali → Nilai → Tindak`
(pakai slide 7 dari pitch deck).

> Skornya deterministik. Nomor kartu divalidasi dengan Luhn, NIK dicek tanggal
> dan provinsinya, NPWP pakai checksum. Kalau angkanya tidak lolos, tidak kami
> laporkan. AI kami pakai, tapi sengaja di luar jalur keputusan.

---

### 45–55 dtk · Nilai utama, dampak, pihak yang mengadopsi

**Visual:** Animasi sederhana: titik awal jam kepatuhan bergeser dari "orang
luar memberi tahu" ke "konten muncul". Lalu logo segmen: KBMI 3–4, BPR, fintech.

> Nilainya satu. Memindahkan titik awal jam kepatuhan, dari saat orang luar
> memberi tahu, ke saat kontennya muncul. Penggunanya analis SOC di bank KBMI
> 3 dan 4, BPR, dan fintech.

---

### 55–60 dtk · Status, kesiapan, collaboration ask

**Visual:** Teks: `Prototipe fungsional · Demo publik · 317 tes`.

> Prototipenya sudah jalan dan bisa dicoba sekarang. Kami mencari mitra pilot.

---

## Bagian 2 — Two-Minutes Demo (60–180 detik)

### 60–70 dtk · Pengantar deep dive

**Visual:** Dashboard penuh, kursor diam. Jangan ulangi penjelasan masalah.

> Sekarang saya tunjukkan satu kasus utuh, dari temuan muncul sampai draft
> laporan OJK jadi. Aktornya analis keamanan di sebuah bank.

---

### 70–120 dtk · Bukti utama inovasi (walkthrough)

**Visual — urutan wajib, satu take kalau bisa:**

1. Stat cards di atas (jumlah temuan, sebaran severity)
2. Feed ancaman, tunjukkan skor di kanan tiap baris
3. Saring `Severity → Kritis`
4. Klik temuan skor tertinggi
5. Panel detail: pratinjau **yang sudah diredaksi**, daftar entitas terdeteksi
6. Sorot **faktor risiko** (ini inti klaim transparansi, jangan dilewat)
7. Ubah status `BARU → TERVERIFIKASI`
8. Klik **Siapkan Draft Notifikasi OJK**, buka file hasilnya, gulir pelan
   sampai terlihat penanda `[BELUM RESMI]` dan placeholder `[ISI ...]`

> Ini feed-nya. Setiap baris satu temuan, sudah diberi skor nol sampai seratus
> dan diurutkan. Saya saring yang kritis saja. Yang ini skornya sembilan puluh
> dua.
>
> Buka detailnya. Isi aslinya tidak pernah ditampilkan. Yang muncul cuma
> pratinjau yang sudah diredaksi, ditambah daftar entitas yang terdeteksi:
> nomor kartu, NIK, kredensial.
>
> Di bawahnya ada faktor pembentuk skornya. Jadi analis bisa memeriksa
> alasannya, bukan disuruh percaya.
>
> Saya tandai terverifikasi. Perubahannya masuk audit log.
>
> Lalu tombol ini. Siapkan draft notifikasi OJK. Dan inilah hasilnya.

---

### 120–150 dtk · Cara kerja dan kedalaman solusi

**Visual:** Beralih dari UI ke diagram pipeline, lalu potongan kode singkat:
`scorer.score()` dengan daftar faktornya, dan `redact()`. Jangan tampilkan kode
lebih dari 4 detik per potongan.

> Yang terjadi di belakangnya begini. Konten masuk, di-hash, dicek duplikat.
> Classifier mencari delapan tipe entitas dan memvalidasi setiap angkanya
> secara algoritmik. Scorer mengalikan bobot tipe entitas dengan volume,
> kebaruan, dan kredibilitas sumber.
>
> Sebelum apa pun keluar dari proses, semuanya lewat satu fungsi redaksi. Data
> mentahnya bahkan tidak disimpan ke database.
>
> Kami memang memakai LLM, tapi hanya sebagai penasihat: menyusun query
> pencarian, dan menilai blok yang regex tidak bisa pegang. Modelnya tidak
> pernah melihat data mentah, dan tidak bisa mengubah skor. Yang dinilainya
> cuma bentuk, bukan isi.
>
> Keputusan melapor tetap di tangan manusia. Sistem cuma menyiapkan bahannya.

---

### 150–170 dtk · Bukti validasi dan hasil awal

**Visual:** Terminal, `pytest` selesai dengan `317 passed`. Lalu `FIXES.md`
digulir cepat. Lalu satu baris git diff yang menunjukkan perbaikan kebocoran PII.

> Validasi terkuat kami sejauh ini datang dari menguji diri sendiri. Kami
> jalankan data demo kami melalui pipeline kami sendiri, dan menemukan tujuh
> bug nyata. Salah satunya endpoint publik yang menerbitkan ulang password
> mentah. Semuanya sudah diperbaiki dan dikunci tes. Dari 103 tes menjadi 317.

---

### 170–180 dtk · Status pengembangan dan closing ask

**Visual:** Layar penutup. Logo, `github.com/0xNoramiya/shark-fin`, URL demo.

> Yang belum ada: pilot berjalan, pengguna berbayar, dan pengujian dengan
> pengguna nyata. Itu milestone kami berikutnya. Kami mencari bank atau BPR
> yang mau jadi pilot pertama.

---

## Catatan produksi

**Wajib menurut panduan (hlm. 21):**

- Durasi maksimal **180 detik**. Bumper, logo pembuka, dan credit **ikut
  dihitung**. Kalau lewat sedetik pun, itu pelanggaran format.
- Minimal **1920 × 1080**, rasio **16:9 horizontal**.
- Diunggah ke YouTube dan **berstatus publik**, bukan unlisted.
- Narasi harus jelas. Musik latar tidak boleh menutupi suara. Volume antarbagian
  konsisten.
- **Subtitle sangat direkomendasikan** dan harus sama persis dengan narasi.
  Screen recording dashboard akan mengecil di layar panelis, jadi subtitle
  menutupi risiko itu.

**Yang perlu dijaga:**

- Rekam layar pada zoom browser 110–125%. Teks feed berukuran 13–15px, terlalu
  kecil kalau direkam pada 100% lalu diperkecil lagi oleh player.
- Data demo yang tampil adalah data sintetis dan sudah diredaksi. Aman
  ditayangkan, dan panduan melarang menampilkan informasi sensitif tanpa
  perlindungan memadai. Jangan sekali-kali merekam hasil collector sungguhan.
- Panduan melarang klaim tanpa bukti dan melebih-lebihkan status. Bagian
  150–180 detik sengaja menyebut yang belum ada. Jangan dipotong saat
  penyuntingan, justru itu yang membedakan dari peserta lain.
- **Jangan bilang "kami tidak pakai AI".** Sejak lapisan enrichment ada, itu
  tidak benar lagi, dan pernyataan yang bisa dibantah dengan membuka repo
  adalah hal terburuk yang bisa masuk video. Yang benar dan justru lebih kuat:
  AI dipakai, tapi sengaja di luar jalur keputusan. Panduan menyatakan solusi
  tidak wajib memakai AI dan melarang AI jadi jargon tanpa penjelasan fungsi —
  menjelaskan *mengapa* AI dijauhkan dari skor persis menjawab keduanya.
- Narasi 120–150 detik menyebut model "menilai bentuk, bukan isi". Kalau ada
  waktu satu detik lebih, tampilkan `ShapeReport` di layar. Itu bukti visual
  paling ringkas bahwa datanya memang tidak ikut terkirim.

**Urutan pengerjaan yang paling hemat waktu:**

1. Rekam screen recording dashboard dulu tanpa suara, ambil beberapa take.
2. Rekam narasi terpisah sambil membaca skrip ini.
3. Sunting visual mengikuti narasi, bukan sebaliknya.
4. Tambahkan subtitle terakhir, salin dari skrip ini supaya persis sama.
