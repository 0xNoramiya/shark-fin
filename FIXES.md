# FIXES — Catatan Perbaikan Terverifikasi

Proposal Tahap-2 merujuk dokumen ini sebagai lampiran, padahal filenya tidak
pernah ada di repositori. Ini versi sebenarnya, ditulis ulang dari riwayat commit
dan diverifikasi terhadap kodenya.

Aturannya: setiap baris menyebut file dan perilaku yang spesifik, dan hanya
memuat hal yang benar-benar sudah jalan. Yang belum dikerjakan tidak kami buang,
tapi kami taruh di bagian *Belum diperbaiki* di bawah.

---

## Tahap 1 → Tahap 2 (commit `beca14d`, Mei 2026)

Enam isu kritis/tinggi yang diperbaiki:

| # | Isu | Perbaikan | Bukti |
|---|-----|-----------|-------|
| 1 | Webhook dispatch hanya placeholder | `dispatch_webhooks()` dipanggil di dalam `_process_intel`, difilter `min_severity`, dibungkus try/except agar kegagalan webhook tidak menghentikan koleksi | `app/scheduler.py`, `app/services/webhook.py` |
| 2 | Tidak ada jejak audit | Model `AuditLog` + `record_audit()`; actor = sidik jari SHA-256 dari API key, bukan key-nya | `app/models/audit.py`, `app/services/audit.py` |
| 3 | Redis diklaim antrian | Diposisikan ulang sebagai cache dedup (set `sharkfin:seen_hashes`, TTL 7 hari) dengan *graceful degradation*; Postgres tetap otoritatif | `app/cache.py` |
| 4 | `raw_content` tersimpan default | `STORE_RAW_CONTENT` default `False` — hanya preview termasker yang dipersistensi (UU PDP Pasal 16) | `app/config.py` |
| 5 | Settings gagal boot pada `.env` kosong | `env_ignore_empty=True` | `app/config.py` |
| 6 | Bundle JS 695 KB | Manual chunk splitting → terbesar 382 KB | `frontend/vite.config.js` |

Klaim Tahap-1 yang **ditarik** setelah verifikasi ulang terhadap kode:

- **"NLP classifier"** → sebenarnya regex + validasi algoritmik (Luhn, tanggal
  NIK, checksum NPWP mod-10, tabel BIN). Diposisikan ulang sebagai *deteksi
  deterministik tervalidasi*.
- **"Redis queue"** → cache dedup, bukan antrian.

---

## Tahap 2 → Tahap 3 (Juli 2026)

Perbaikan tahap ini berangkat dari satu tindakan: **menjalankan data demo kami
sendiri lewat pipeline kami sendiri.** Hasilnya tujuh bug nyata.

### A. Data demo tidak pernah menyentuh kode

`scripts/seed_demo.py` menuliskan tangan setiap `risk_score`, `severity`, dan
daftar entitas — tanpa pernah memanggil `PatternScanner` atau `RiskScorer`.
Akibatnya dashboard menampilkan kondisi ancaman yang **dibantah oleh kodenya
sendiri**: 13 dari 20 baris membawa severity yang tidak disetujui scorer (satu
meleset 81 poin), dan 4 baris lain tidak memuat apa pun yang terdeteksi, artinya
pipeline sungguhan akan membuangnya.

`frontend/src/api/demo.js` menyimpan salinan kedua yang ditulis tangan terpisah,
dan **itulah yang disajikan Vercel serta GitHub Pages**, alias build yang
benar-benar diklik juri.

**Perbaikan:** `app/pipeline.py::classify()` menjadi satu-satunya jalur
klasifikasi, dipakai bersama oleh collector dan seeder. `demo-data.json`
di-*generate* oleh `scripts/export_demo_data.py`, dengan pemeriksaan drift di CI.
Konten yang tidak menghasilkan entitas dilewati, tidak dikarang.

### B. Bug klasifikasi & skor yang ditemukan

| # | Bug | Dampak | Perbaikan |
|---|-----|--------|-----------|
| 1 | `CREDENTIAL` hanya mengenali pasangan **berlabel** (`user: x password: y`) | Combolist — format bocoran finansial Indonesia paling umum — **nol terdeteksi**. Combolist 12.450 akun internet banking terverifikasi diberi skor **14 LOW** | `RE_COMBO_RECORD`: `email\|password` dan `08xx\|password` (nomor HP adalah user-ID m-banking) |
| 2 | `CVV` hanya mengenali CVV di sebelah token `cvv` | Dump kartu posisional (`kartu\|exp\|cvv`) tidak terdeteksi | `RE_CARD_DUMP_RECORD`, mensyaratkan field kartu lolos Luhn |
| 3 | `record_count = len(entities)` | Dump beriklan "240.000 kartu kredit" diberi `record_count=6` → pengali volume ×1.0. **Bocoran terbesar diskor seperti yang terkecil** | `extract_claimed_volume()` membaca volume dari teks (format angka Indonesia: `.` ribuan, `,` desimal, `juta`/`ribu`) |
| 4 | Tier volume datar `≥1000 → ×2.0` | Bocoran 3.000 record dan dump 240.000 record diskor identik | Tier dipotong ulang melintasi 4 orde besaran (100/1k/10k/100k) |
| 5 | `BANK_NAME` cocok telanjang | `"MEGA DUMP"` → Bank Mega; `"dana nasabah"` (uang nasabah) → e-wallet DANA | `AMBIGUOUS_BANK_NAMES` mensyaratkan cue perbankan berdampingan |
| 6 | Luhn dianggap uji kewajaran | `0000000000000000` lolos Luhn (jumlah 0, 0 mod 10 = 0) → terdeteksi sebagai kartu kredit | `is_degenerate_number()` |
| 7 | Nomor rekening lolos Luhn direbut detektor kartu | ±1 dari 10 rekening lolos Luhn secara kebetulan → tabungan nasabah dilaporkan sebagai kartu kredit, dengan bobot risiko lebih tinggi | Detektor kartu mengalah bila ada label rekening di depan; regex rekening kini menerima nama bank di antara label dan angka (`Rek BSI: 700...`) |

### C. Kebocoran PII lewat endpoint publik ⚠️

`GET /api/v1/threats` **tanpa autentikasi** menerbitkan ulang bocoran yang
dilaporkannya. Tiga lubang terpisah:

1. `mask_sensitive()` hanya paham rahasia **berlabel**, sehingga baris combolist
   tanpa label (`user1@gmail.com|BcaKu2026!`) lolos utuh; email tidak pernah
   dimasker sama sekali.
2. Setiap entitas mengirim `context_window` — 50 karakter teks sumber **mentah**
   — tepat di sebelah nilai yang sudah susah payah dimasker.
3. `CREDENTIAL` memasker password tetapi menyimpan email **mentah** — dengan
   sebuah tes yang justru **menegaskan** perilaku itu (`test_patterns.py:297`).

Password nyata, API key aktif, password URI Postgres, kode OTP, dan nomor HP
korban semuanya terjangkau. Yang lebih buruk, dengan `STORE_RAW_CONTENT=false`,
`stored_raw = preview`. Jadi mode hash-only yang menjadi inti argumen UU PDP
Pasal 16 itu **tetap menyimpan password tersebut**.

**Perbaikannya:** satu fungsi `redact()` yang mencakup combolist, URI koneksi,
API key, OTP, email, nomor HP, kartu, dan NIK. Context window kami snap ke batas
baris dulu sebelum diredaksi, karena slice yang memotong tengah baris merusak
anchor `^` dan membuat rahasianya lolos. Sekitar 30 tes mengunci perilaku ini,
termasuk audit end-to-end ke API, bundle demo publik, dan tabel Postgres.

### D. Collector

| Bug | Dampak | Perbaikan |
|-----|--------|-----------|
| Query GitHub memakai sintaks Google (`filetype:`, boolean `OR`) | API menolak keduanya — collector **tidak pernah bisa bekerja** | `extension:`, tanpa `OR`, setiap query punya search term |
| 6 query @2 detik vs limit 10/menit | Rate limit terlampaui | Jeda 8 detik |
| Pastebin: penolakan datang sebagai **HTTP 200** + body teks | `raise_for_status()` lolos, hanya decode JSON gagal → ditelan `except` → daftar kosong. Gagal diam-diam, selamanya, sambil tampak beroperasi | Deteksi eksplisit + log error yang menyebut penyebabnya |
| `posted_at = datetime.now()` pada GitHub & Google-dork | Setiap temuan dapat pengali **×1.3 "freshness_critical (<1h)"** dan menampilkan justifikasi yang **tidak benar** kepada analis | `posted_at: datetime \| None`; GitHub mengambil tanggal commit asli, Google CSE `None` |
| Channel Telegram default adalah nama karangan | Tidak pernah resolve; menghasilkan nol | Dikosongkan + peringatan eksplisit |

### E. MTTD, skema, dan kebersihan lain

- **MTTD tidak dapat dihitung.** `posted_at` dipalsukan saat koleksi dan tidak
  pernah dipersistensi; `_process_intel` menerima `metadata` lalu membuangnya.
  Kini `source_published_at` + `source_metadata` tersimpan, dan
  `/stats/summary` melaporkan median & p95 **hanya** atas baris yang sumbernya
  memberi waktu terbit — sisanya dilaporkan `unmeasurable`, bukan dihitung nol.
  Catatan: dokumen proposal sempat mengklaim logging MTTD sudah ada padahal
  belum. Klaim itu tidak benar saat ditulis, dan sudah dikoreksi.
- **Alembic.** Skema sebelumnya dibuat `create_all`, yang tidak bisa `ALTER`
  tabel yang sudah ada — perubahan model gagal senyap. Kini migrasi dijalankan
  dari entrypoint, dengan `alembic check` di CI menangkap drift model/migrasi.
- **`total_records_exposed_estimate = total × 5`** — tebakan keras yang
  disajikan sebagai estimasi paparan. Diganti `total_entities_detected`, jumlah
  entitas yang benar-benar terdeteksi.
- **Trend dashboard dikarang** — `'↑ +3 dalam 24 jam terakhir'`, `'↓ 3 insiden
  diselesaikan'`, dan `'dari 18 sumber aktif'` (sistem punya 4 collector) adalah
  string keras yang tampil seolah terhitung. Kini diturunkan dari respons.
- **Secret webhook plaintext & dikirim tiap dispatch.** Key subscriber disimpan
  apa adanya dan dikirim balik di header `X-SHARK-Fin-Key` pada **setiap**
  pengiriman. Kini dienkripsi Fernet saat disimpan, dan payload ditandatangani
  HMAC-SHA256 (`X-SHARK-Fin-Signature`) — secret tidak pernah melintasi jaringan.
- **Kode mati HIBP.** `SourceType.HIBP`, `HIBP_API_KEY`, label laporan, dan label
  UI merujuk collector yang tidak pernah ada. Dihapus beserta migrasinya.
- **Tes 103 → 208**, termasuk cakupan pertama untuk `_process_intel` dan keempat
  collector — inti sistem yang sebelumnya nol tes.

---

## Putaran kedua — ditemukan saat menambahkan lapisan LLM

Menulis tes untuk lapisan baru justru membongkar tiga cacat di kode lama.

- **`redact()` tidak mengenali `pass=`.** Daftar labelnya memuat `password`,
  `passwd`, dan `pwd`, tetapi tidak `pass` — singkatan yang justru paling
  sering dipakai di dump. Jadi `pass=Mandiri_Secure1` lolos utuh sementara
  `password=Mandiri_Secure1` tersamar. Karena `redact()` adalah satu-satunya
  penjaga pratinjau, dan pratinjau itulah yang **disimpan** saat
  `STORE_RAW_CONTENT=false` sekaligus **disajikan** di endpoint tanpa
  autentikasi, kata sandi itu ikut tersimpan dan ikut terbit. Ditutup, dan
  sekarang setiap label diuji terhadap setiap pemisah — daftar seperti ini
  membusuk satu entri demi satu entri.
- **`redact()` hanya menyamarkan kartu tanpa pemisah.** `4111111111111111`
  tersamar; `4111 1111 1111 1111` dan `4111-1111-1111-1111` tidak. Ini
  asimetri yang berbahaya, bukan sekadar kelalaian: **scanner-nya mengenali
  ketiga bentuk itu**, jadi sistem mendeteksi sebuah kartu lalu menerbitkannya
  kembali apa adanya — dan bentuk berspasi justru cara manusia menulis kartu.
- **Satu tes tidak pernah berjalan.** `test_severity_mapping_medium`
  terdefinisi dua kali di `test_scorer.py`; definisi kedua menimpa yang pertama
  saat impor, jadi dua asersi hilang diam-diam dari suite selama ini.

Perlu dicatat jujur: **data demo tidak menemukan satu pun dari ketiganya.**
Bundel demo tidak berubah setelah perbaikan, karena seed-nya kebetulan tidak
memuat format-format itu. Yang menemukannya adalah tes yang ditulis untuk
sesuatu yang lain.

- **Tes 208 → 317.**

---

## Lapisan LLM (`app/enrichment/`) — baru, opsional, penasihat

Deteksi dan skor tetap deterministik. Lapisan ini tidak bisa mengubah
`risk_score` maupun `severity`, dan mati sepenuhnya bila `ANTHROPIC_API_KEY`
kosong — yang juga cara CI menjalankannya.

Yang model **tidak pernah** lihat adalah konten mentah:

- **Pembuat query** hanya melihat query yang sudah ada. Hasilnya lewat
  allowlist operator deterministik (`guard.py`) sebelum dieksekusi, dan query
  yang mengarah ke permukaan autentikasi (`inurl:login`, `inurl:admin`)
  ditolak karena di luar batas cakupan yang kami dokumentasikan sendiri.
- **Adjudikator** hanya melihat profil struktural: panjang token, kelas
  karakter, jumlah baris berulang, dan kata umum di sekitarnya. Tidak ada satu
  nilai pun ikut. Ini yang menutup celah combolist username bebas
  (`rudi_h:pass123`) tanpa menyerahkan kredensial bocoran ke API pihak ketiga.
- **Ringkasan analis** hanya melihat pratinjau yang sudah diredaksi, dan
  keluarannya diredaksi ulang sebelum disimpan.

Temuan yang muncul semata-mata dari penilaian model disimpan dengan
`needs_human_review=True` pada skor provisional tetap, dan **tidak memicu
webhook**. Membangunkan SOC pukul tiga pagi atas tebakan model adalah cara
tercepat mengajari penggunanya mengabaikan alat itu.

---

## Belum diperbaiki

Jujur lebih berguna daripada lengkap:

- **Collector belum pernah jalan dengan kredensial produksi.** Data demonya seed
  sintetis. MTTD `<24 jam` masih **target rancangan**, belum angka terukur, dan
  sengaja dilaporkan `unmeasurable` daripada dikarang jadi nol.
- **Collector Pastebin memerlukan akun PRO** dengan IP di-allowlist. Tanpa itu ia
  tidak menghasilkan apa pun (kini dengan log yang jelas, bukan diam).
- **Korpus evaluasinya sintetis dan kami tulis sendiri.** Skor presisi/recall
  100% cuma mengukur konsistensi diri, bukan performa lapangan, jadi jangan
  dikutip sebagai klaim kemampuan. Janji Tahap-2 berupa 200 sampel bocoran
  tersanitasi juga **belum kami penuhi**.
- **Di luar cakupan klasifikasi:** phishing kit (infrastruktur, tanpa PII),
  ringkasan insiden ("Records: 67.000 accounts"), dan log intercept OTP (tidak
  ada tipe entitas OTP/nomor telepon). Pipeline membuangnya — benar secara
  desain, tetapi seed lama menampilkannya sebagai ancaman.
- **Combolist username bebas** (`rudi_h:pass123`) tidak terdeteksi secara
  deterministik: tidak ada anchor yang membedakannya dari prosa biasa. Kini
  ditangani lewat adjudikasi bentuk oleh LLM — tetapi hasilnya **selalu
  berstatus perlu tinjauan manusia**, bukan deteksi.
- **Lapisan LLM belum pernah diuji terhadap data nyata.** Semua tesnya memakai
  klien palsu. Yang terbukti adalah batas privasinya (tidak ada nilai yang
  bocor ke prompt) dan perilaku gagalnya, bukan kualitas penilaiannya.
- Belum ada: enkripsi at-rest, RBAC per-scope, rotasi API key, rate limiting,
  multi-worker, multi-tenant, kebijakan retensi.
