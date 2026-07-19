# Skrip Video 3rd Submission — Tim 418 (P0668)

Panduan menetapkan **maksimal 180 detik**, terbagi jadi *one-minute pitch*
(0–60) dan *two-minutes demo* (60–180). Blok waktu di bawah mengikuti tabel
rekomendasi panduan hlm. 8 dan hlm. 12 persis.

Total narasi ±290 kata. Angka itu **diukur, bukan diperkirakan**: satu blok
79 kata digenerate dengan suara yang dipakai dan berdurasi 46,2 detik, jadi
lajunya **1,71 kata/detik**. Draf pertama skrip ini 412 kata — dengan laju
sebenarnya itu jadi 241 detik, 61 detik melewati batas.

Sisa ±10 detik sengaja dibiarkan kosong untuk jeda, terutama saat kursor
bergerak di bagian demo. Kalau terasa buru-buru, potong kalimat, jangan
percepat bicara.

## Timeline terukur

Seluruh blok sudah digenerate dan diukur. **Total 176,8 detik**, sisa 3,2 detik
di bawah batas. Judul blok di bawah tetap memakai penamaan rekomendasi panduan;
angka di tabel ini yang dipakai saat menyusun komposisi.

| Blok | Mulai | Selesai | Durasi |
|---|---|---|---|
| 01 hook | 0,0 | 4,8 | 4,8 |
| 02 masalah | 5,3 | 18,2 | 12,9 |
| 03 use case | 19,0 | 35,3 | 16,3 |
| 04 logika | 36,3 | 45,8 | 9,5 |
| 05 nilai | 46,8 | 55,5 | 8,7 |
| 06 status | 56,5 | 60,8 | 4,3 |
| 07 pengantar demo | 61,8 | 67,3 | 5,5 |
| **08 walkthrough** | **68,3** | **115,1** | **46,8** |
| 09 cara kerja | 117,1 | 142,9 | 25,8 |
| 10 validasi | 144,9 | 163,0 | 18,1 |
| 11 penutup | 164,0 | 174,5 | 10,5 |

Pitch berakhir di 60,8 detik, jadi pembagian 60/120 panduan terpenuhi tanpa
dipaksakan. Rekaman Puppeteer untuk blok 08 harus **tepat 46,8 detik** — itu
kendala keras untuk skrip rekamannya, bukan target perkiraan.

---

## Bagian 1 — One-Minute Pitch (0–60 detik)

### 0–5 dtk · Nama tim, judul, hook

**Visual:** Logo SHARK-Fin di layar hitam. Teks: `Tim 418 · SHARK-Fin`.

> Tim 418. SHARK-Fin. Bank tahu datanya bocor dari orang lain.

---

### 5–15 dtk · Pengguna utama, pain point, dampak

**Visual:** Tiga potongan berita berurutan (BRI Life 2021, BPJS Kesehatan 2021,
paspor RI 2023), lalu angka besar: `168 hari` bersebelahan dengan `24 jam`.

> BRI Life. BPJS. Paspor RI. Semuanya terungkap orang luar. SEOJK memberi 24
> jam. Rata-rata kebocoran ketahuan setelah 168 hari.

---

### 15–35 dtk · Use case utama + cuplikan demo

**Visual:** Screen recording dashboard. Feed ancaman bergulir, kursor menyaring
severity `KRITIS`, membuka satu temuan, menekan tombol draft OJK. Cepat saja,
detailnya nanti di bagian demo.

> SHARK-Fin memantau Telegram, paste site, GitHub, dan Google untuk data
> keuangan Indonesia yang bocor. Analis membuka dashboard, temuan sudah terurut
> skor risiko, lalu satu tombol menyiapkan draft notifikasi OJK.

---

### 35–45 dtk · Logika inti, data, teknologi

**Visual:** Diagram empat kotak: `Kumpulkan → Kenali → Nilai → Tindak`
(pakai slide 7 dari pitch deck).

> Skornya deterministik. Kartu divalidasi Luhn, NIK dicek tanggal dan provinsi,
> NPWP pakai checksum. Tidak lolos, tidak dilaporkan.

---

### 45–55 dtk · Nilai utama, dampak, pihak yang mengadopsi

**Visual:** Animasi sederhana: titik awal jam kepatuhan bergeser dari "orang
luar memberi tahu" ke "konten muncul". Lalu logo segmen: KBMI 3–4, BPR, fintech.

> Nilainya satu: jam kepatuhan mulai saat konten muncul, bukan saat orang luar
> memberi tahu. Untuk bank, BPR, dan fintech.

---

### 55–60 dtk · Status, kesiapan, collaboration ask

**Visual:** Teks: `Prototipe fungsional · Demo publik · 317 tes`.

> Prototipenya jalan dan bisa dicoba. Kami mencari mitra pilot.

---

## Bagian 2 — Two-Minutes Demo (60–180 detik)

### 60–70 dtk · Pengantar deep dive

**Visual:** Dashboard penuh, kursor diam. Jangan ulangi penjelasan masalah.

> Satu kasus utuh: dari temuan muncul sampai draft laporan OJK jadi.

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
> dan diurutkan. Saya saring yang kritis saja. Yang teratas kena skor penuh.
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

> Di belakangnya: konten di-hash, dicek duplikat, delapan tipe entitas
> divalidasi algoritmik. Semua yang keluar lewat satu fungsi redaksi.
>
> LLM kami pakai untuk menilai bentuk blok yang regex tak bisa pegang. Modelnya
> tidak pernah melihat data mentah, dan tidak bisa mengubah skor.
>
> Keputusan melapor tetap di tangan manusia.

---

### 150–170 dtk · Bukti validasi dan hasil awal

**Visual:** Terminal, `pytest` selesai dengan `317 passed`. Lalu `FIXES.md`
digulir cepat. Lalu satu baris git diff yang menunjukkan perbaikan kebocoran PII.

> Validasi terkuat kami: menguji diri sendiri. Kami jalankan data demo lewat
> pipeline sendiri dan menemukan tujuh bug nyata. Salah satunya endpoint publik
> yang menerbitkan ulang password. Dari 103 tes jadi 317.

---

### 170–180 dtk · Status pengembangan dan closing ask

**Visual:** Layar penutup. Logo, `github.com/0xNoramiya/shark-fin`, URL demo.

> Yang belum ada: pilot berjalan, pengguna berbayar, uji dengan pengguna nyata.
> Kami mencari bank atau BPR untuk pilot pertama.
>
> SHARK-Fin. Tahu lebih dulu, lapor tepat waktu.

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
