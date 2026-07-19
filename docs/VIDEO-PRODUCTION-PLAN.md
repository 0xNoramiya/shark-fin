# Rencana Produksi Video 3rd Submission — Tim 418 (P0668)

Skrip naratifnya ada di [`VIDEO-SCRIPT.md`](VIDEO-SCRIPT.md). Dokumen ini soal
**bagaimana membuatnya**: alat mana menghasilkan aset mana, urutannya, dan di
mana risikonya.

Target keras: **180 detik, 1920×1080, 16:9, publik di YouTube, bersubtitle.**

---

## 1. Realitas perkakas

Dicek langsung di sesi ini, bukan diasumsikan.

| Kebutuhan | Status | Jalur |
|---|---|---|
| Narasi TTS Indonesia | ✅ | Higgsfield `generate_audio` → `text2speech_v2`, `variant: elevenlabs` |
| Timing subtitle | ✅ | `npx hyperframes transcribe` (Whisper, lokal) |
| Rekaman demo | ✅ | Puppeteer + CDP screencast → ffmpeg |
| Gambar abstrak | ✅ | Higgsfield `generate_image` |
| Klip bergaya | ✅ | Higgsfield `generate_video` (`seedance_2_0`) |
| Komposisi & render | ✅ | HyperFrames (Node 22.11 ✓, ffmpeg 6.1.1 ✓) |
| **Musik** | ❌ | `sonilo_music` dikunci "game pipeline only" |
| **SFX** | ❌ | `mirelo_text_to_audio` dikunci "game pipeline only" |

### Musik

Tidak bisa digenerate dari sesi ini. Dua jalan keluar:

1. **Anda generate sendiri** di akun ElevenLabs, kirim filenya. Saya tangani
   mixing, ducking di bagian demo, dan leveling relatif narasi.
2. **YouTube Audio Library / Pixabay** — berlisensi, memenuhi syarat panduan
   soal aset yang dimiliki atau berizin.

Apa pun sumbernya: musik **senyap total di detik 70–150**. Panduan menegaskan
musik tidak boleh menutupi narasi, dan bagian itu adalah bukti utama.

### Suara narasi — perlu keputusan

`text2speech_v2` menuntut `voice_id` berupa **UUID preset Higgsfield** atau
**id reference element di workspace Higgsfield**. Voice id dari akun ElevenLabs
Anda tidak portabel ke sini.

Seluruh preset yang tersedia bernama Barat (Roxie, Arthur, Cillian, Brooks,
Sterling, Harrison, …). Model multilingual bisa membaca teks Indonesia, tetapi
suara yang dilatih pada penutur Inggris umumnya terdengar seperti orang asing
membaca Bahasa Indonesia.

| Opsi | Konsekuensi |
|---|---|
| **Kloning suara Anda → element** *(disarankan)* | Aksen Indonesia benar, tetap bisa diregenerasi kalau skrip berubah. Butuh rekaman bersih 30 detik. |
| Preset Higgsfield | Paling cepat. Wajib dengarkan sampel 10 detik dari 3 kandidat sebelum berkomitmen. |
| Rekam manual penuh | Paling autentik untuk investor, paling repot kalau skrip direvisi. |

---

## 2. Prinsip yang tidak dinegosiasikan

**Yang jadi bukti harus nyata. Yang dekoratif boleh dibuat.**

Kekuatan submission ini adalah ia tidak melebih-lebihkan — setiap dokumen
menandai "estimasi", "belum terukur", "belum dimulai". Kalau videonya memakai
footage AI yang menyerupai kenyataan, keunggulan itu hilang, dan panduan sendiri
melarang menampilkan hal yang tidak dapat diverifikasi.

**Boleh digenerate:** tekstur abstrak, gradien, aliran partikel, latar
tipografi, transisi bergaya yang jelas-jelas bukan rekaman nyata.

**Dilarang digenerate:** apa pun yang menyerupai liputan berita, kantor bank,
orang sungguhan, tangkapan layar sistem lain, atau dokumen resmi. Kutipan
insiden BRI Life / BPJS / paspor RI tampil sebagai **teks bersumber**, bukan
rekonstruksi visual.

Konsekuensi praktisnya: Seedance dipakai sekitar **8–12 detik dari 180**.

---

## 3. Peta aset per blok

| Waktu | Isi | Sumber aset |
|---|---|---|
| 0–5 | Hook, nama tim | Seedance abstrak gelap + judul HyperFrames |
| 5–15 | Tiga insiden, 168 hari vs 24 jam | HyperFrames tipografi, sumber dikutip sebagai teks |
| 15–35 | Sekilas use case | Potongan cepat rekaman Puppeteer |
| 35–45 | Logika inti | HyperFrames, pakai ulang diagram slide 7 deck |
| 45–55 | Pergeseran titik awal jam kepatuhan | HyperFrames motion |
| 55–60 | Status + ask | Kartu HyperFrames |
| 60–70 | Pengantar demo | Puppeteer, dashboard diam |
| **70–120** | **Walkthrough utama** | **Puppeteer, satu take** |
| 120–150 | Cara kerja, `ShapeReport` | HyperFrames + potongan kode |
| 150–170 | Bukti validasi | Output `pytest` asli + `FIXES.md` |
| 170–180 | Penutup | Kartu HyperFrames |

Perhatikan proporsinya: **110 dari 180 detik adalah tangkapan produk sungguhan.**
Itu memang yang dinilai.

---

## 4. Tahapan eksekusi

### Tahap A — Narasi *(blocker untuk semuanya)*

Durasi setiap blok ditentukan oleh panjang narasinya, jadi ini dikerjakan lebih
dulu. Narasi dipotong per blok, bukan satu file panjang, supaya satu blok bisa
diregenerasi tanpa menyentuh yang lain.

1. Tentukan `voice_id` (lihat §1).
2. `get_cost: true` dulu untuk preflight kredit.
3. Generate 11 potongan sesuai blok di `VIDEO-SCRIPT.md`.
4. `npx hyperframes transcribe` tiap potongan → timestamp per kata.
5. **Ukur total.** Kalau melebihi 180 detik, potong kalimat — jangan percepat
   bicara.

### Tahap B — Rekaman demo

Skrip Puppeteer di `scripts/record_demo.cjs`, dengan syarat:

- Viewport 1920×1080, `deviceScaleFactor: 2`, lalu turunkan ke 1080p saat render
  supaya teks tetap tajam.
- **Overlay kursor disuntik.** Puppeteer tidak menggambar kursor; sebuah div
  mengikuti koordinat mouse programatik, dengan gerak ter-easing supaya tidak
  terlihat seperti teleportasi.
- Gerakan dijeda eksplisit, bukan `waitForTimeout` sembarangan, supaya hasilnya
  identik tiap kali dijalankan.
- Berjalan di atas demo mode (`VITE_DEMO_MODE=true`) dengan 16 baris seed.

Nilai sebenarnya bukan kerapian: rekaman ini **deterministik dan bisa diulang**.
Kalau UI berubah atau skrip direvisi, jalankan ulang — tidak perlu rekaman
manual baru.

Ambil juga: halaman GitHub Actions yang hijau (repo publik, jadi bisa
di-capture), dan output `pytest` asli.

### Tahap C — Aset generatif

- 2–3 still abstrak (`generate_image`) untuk latar kartu judul.
- 1–2 klip Seedance 5 detik, abstrak, gelap, seirama palet deck.
- Preflight biaya sebelum generate. Simpan `job_id`-nya.

### Tahap D — Komposisi

`npx hyperframes init` lalu susun komposisinya. Sistem desainnya **diambil dari
deck yang sudah ada** — DM Sans + JetBrains Mono, palet yang sama — supaya video
dan lampiran PDF terlihat satu keluarga. Font `.woff2`-nya sudah ada tertanam di
`docs/pitch-deck.html`.

Yang dikerjakan di sini: kartu judul, callout yang menunjuk elemen tertentu di
rekaman demo, transisi, dan subtitle terbakar dari hasil Whisper.

### Tahap E — Render dan verifikasi

`npx hyperframes render`, lalu periksa:

- [ ] Durasi ≤ 180,0 detik **termasuk** bumper dan credit
- [ ] 1920×1080, 16:9
- [ ] Subtitle sama persis dengan narasi
- [ ] Musik senyap di 70–150; narasi jelas sepanjang video
- [ ] Tidak ada data tak-teredaksi di frame mana pun
- [ ] Blok 150–180 tetap menyebut yang belum ada

---

## 5. Risiko

| Risiko | Penanganan |
|---|---|
| Narasi TTS terdengar asing | Dengarkan sampel sebelum generate penuh; kloning suara kalau meleset |
| Total melebihi 180 detik | Ukur audio di Tahap A, sebelum ada visual dibuat |
| Teks dashboard tak terbaca | Rekam pada zoom 110–125%, render dari sumber 2× |
| Klip Seedance terbaca "AI slop" | Batasi ke abstrak, total di bawah 12 detik |
| Kredit Higgsfield habis | `get_cost: true` sebelum tiap generate |
| Data sensitif terekam | Demo mode saja; jangan pernah merekam hasil collector sungguhan |

---

## 6. Yang perlu dari Anda sebelum mulai

1. **Keputusan suara** — kloning atau preset (lihat §1).
2. **File musik**, kalau mau ada. Kalau tidak, video jalan tanpa musik dan itu
   pilihan yang sah.
3. **Konfirmasi repo sudah publik**, supaya halaman CI bisa di-capture.
