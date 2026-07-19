# 3rd Submission — Team 418 (P0668)

Jawaban siap-tempel untuk formulir Tahap-3. Jumlah kata dicantumkan per bagian
dan semuanya sudah di dalam batas.

Aturan dokumen ini sama seperti Tahap-2. Tidak ada klaim yang tidak bisa diperiksa
terhadap kode. Setiap angka bisnis dan pasar ditandai **(estimasi)**. Setiap angka
teknis bisa diverifikasi dengan menjalankan repositorinya.

> **Catatan penempatan.** Sub-Problem Tahap-3 adalah **Manajemen Risiko**, sedangkan
> di Tahap-2 sub-problem primer kami Cyber Security & Data Protection. Seluruh
> jawaban di bawah kami bingkai ulang sebagai instrumen manajemen risiko: menyempitkan
> jarak antara ±168 hari waktu identifikasi breach dan kewajiban notifikasi 24 jam
> SEOJK 29/2022. Risk scorer dan jembatan ke kewajiban regulasi jadi inti produknya,
> sementara collector adalah pipa yang memberinya makan.

---

## Final Solution Title

**SHARK-Fin — Deteksi Dini dan Manajemen Risiko Kebocoran Data Keuangan
Indonesia dari Sumber Publik**

*(Nama file lampiran mengikuti aturan formulir "ID Team - Judul Proposal":
`P0668 - SHARK-Fin (Deteksi Dini dan Manajemen Risiko Kebocoran Data Keuangan Indonesia).pdf`)*

---

## Final Team Composition — *87 kata*

Tim 418 beranggotakan satu orang: **Muhammad Rifqi Haikal** (Ketua, pengembang
tunggal). Ia memegang seluruh siklus: arsitektur, backend (Python/FastAPI),
classifier dan risk scorer, frontend (React), pengujian, CI/CD, deployment,
riset regulasi, sampai dokumentasi proposal. Latar belakangnya 1–3 tahun di
keamanan siber dan blockchain serta aktif CTF (analisis pola ancaman, reverse
engineering), yang langsung nyambung dengan threat-intelligence dan OSINT.

Sejak 2nd submission tidak ada anggota baru. Bus-factor kami tangani secara
teknis: kodebase modular, 317 tes otomatis, CI GitHub Actions. Rekrutmen 1
engineer dan 1 advisor kepatuhan masih kebutuhan, bukan klaim.

---

## Final Solution Summary — *125 kata*

SHARK-Fin memantau sumber publik Indonesia (Telegram, paste site, GitHub,
Google Custom Search) untuk kebocoran data keuangan, lalu mengubah temuan
menjadi keputusan risiko yang dapat ditindaklanjuti.

Pipeline: collector → dedup SHA-256 → classifier deterministik (8 tipe entitas
dengan validasi algoritmik: Luhn untuk kartu, tanggal+provinsi untuk NIK,
checksum mod-10 untuk NPWP, tabel BIN 10 bank) → risk scorer 0–100 → redaksi →
dashboard analis, webhook ber-tanda-tangan HMAC ke SOC, dan **draft notifikasi
SEOJK 29/SEOJK.03/2022 Bab IX siap-tinjau**.

Yang kami perpendek adalah **jarak antara kebocoran terjadi dan kewajiban lapor
terpenuhi**. Setiap skor datang bersama faktor pembentuknya (tipe entitas,
volume, kebaruan, kredibilitas sumber), jadi analis dan regulator bisa memeriksa
alasannya sendiri tanpa harus percaya pada kotak hitam.

Deteksinya deterministik. Tidak ada ML, tidak ada GPU, tidak ada biaya inferensi.
Semua sumbernya legal dan publik.

---

## Progress and Change Log — *136 kata*

Perubahan terbesar sejak 2nd submission berasal dari satu tindakan: **kami
menjalankan data demo kami sendiri melalui pipeline kami sendiri**, dan
menemukan tujuh bug nyata.

Seeder ternyata **tidak pernah memanggil classifier maupun scorer**. Skornya
ditulis tangan, dan 13 dari 20 baris membawa severity yang dibantah scorer.
Classifier kami juga **melewatkan combolist**, format bocoran Indonesia yang
paling umum: 12.450 akun internet banking cuma diberi skor 14 LOW. Dan sebuah
endpoint publik tanpa autentikasi menerbitkan ulang password serta OTP mentah.

Pola yang sama terulang saat kami menambahkan lapisan LLM penasihat: menulis
tesnya membongkar tiga cacat lama. Dua pada `redact()`: `pass=` tidak dikenali,
dan kartu berspasi lolos utuh padahal scanner mengenalinya. Satu tes bahkan
tidak pernah berjalan karena namanya kembar.

Semuanya diperbaiki dan dikunci tes: **103 → 317 tes**. Demo sekarang
dihasilkan pipeline produksi. Rinciannya di `FIXES.md`.

---

## Validated User Problem and Evidence — *235 kata*

**Masalahnya:** lembaga keuangan Indonesia tahu datanya bocor **dari pihak
luar**, dan jam kepatuhan baru mulai jalan pada saat itu.

**Bukti bahwa masalahnya nyata (terverifikasi):**

Indonesia peringkat ke-8 dunia dalam jumlah akun bocor 2020–2024 (Surfshark via
Databoks). Per September 2024 BSSN memverifikasi 7 juta akun beredar di dark web
dari 450+ instansi, ±3% sektor keuangan (OJK via CNBC Indonesia, 26 Nov 2024).
Sepanjang 2024 tercatat 56,1 juta indikator paparan dari 461 instansi, 3,58%
sektor keuangan (BSSN via Bisnis.com, 9 Okt 2025). Kedua angka BSSN memakai
basis hitung berbeda dan tidak kami jumlahkan.

**Yang penting siapa yang menemukan:** BRI Life (±2 juta nasabah, 2021)
terungkap lewat akun eksternal @UnderTheBreach, BPJS Kesehatan (279 juta, 2021)
lewat pengguna forum, dan paspor RI (34,9 juta, 2023) lewat peneliti independen.
Pada ketiganya, institusi baru tahu setelah diberi tahu orang lain.

**Benturan waktunya:** SEOJK 29/SEOJK.03/2022 mewajibkan notifikasi awal **24
jam**; UU PDP 27/2022 mewajibkan **3×24 jam**. Rata-rata waktu identifikasi
breach sektor keuangan global **±168 hari** (IBM 2024). Selisih itulah yang
kami targetkan. OJK juga menerima 2.688 pengaduan *external fraud* sepanjang
2024 (Infobank, 5 Feb 2025).

**Yang belum kami punya, kami sebut terus terang:** belum ada wawancara, survei,
atau LoI yang selesai. Klaim permintaan kami masih bertumpu pada permintaan
struktural, statistik otoritas, dan keberadaan kompetitor (CSIRTradar, PT
Prosperita, Okt 2025). Itu **bukan riset primer**. Instrumen wawancara dan
surveinya sudah kami susun (`docs/VALIDATION-INSTRUMENTS.md`), tapi hasilnya
belum ada dan kami tidak melaporkannya seolah sudah ada.

---

## End-to-End Use Case and Feature-to-Pain Mapping — *247 kata*

**Aktor:** analis SOC bank KBMI 3–4 / IT manager BPR. **Pemicu:** seseorang
memposting dump berisi data nasabah di kanal publik.

**Alur:**

1. **Koleksi.** Collector menarik konten terjadwal (Telegram 5 menit, paste 15
   menit, GitHub 30 menit, Google dork 1 jam).
   → *Pain:* tidak ada yang memantau kanal publik; kabar datang dari luar.
2. **Dedup.** Hash SHA-256, fast-path Redis, Postgres otoritatif.
   → *Pain:* repost membanjiri analis dengan duplikat.
3. **Klasifikasi.** 8 tipe entitas dengan validasi algoritmik. Nilai dimasker
   pada saat deteksi.
   → *Pain:* tools generik false-positive pada angka Indonesia. NIK 16 digit
   dan kartu 16 digit hanya bisa dibedakan lewat urutan validasi Luhn.
4. **Skor risiko 0–100** + severity, dengan faktor pembentuk yang ditampilkan.
   → *Pain:* analis menerima daftar panjang tanpa urutan prioritas.
5. **Alert.** Webhook ke SOC, difilter `min_severity`, payload termasker,
   ditandatangani HMAC-SHA256.
   → *Pain:* temuan mengendap di dashboard yang tidak dibuka.
6. **Triase.** Analis mengubah status NEW → VERIFIED / FALSE_POSITIVE; tiap
   perubahan tercatat di audit log.
   → *Pain:* tidak ada jejak siapa memutuskan apa, dan itu jadi masalah saat
   diperiksa.
7. **Draft notifikasi SEOJK 29/2022 Bab IX** dihasilkan, ditandai
   `[BELUM RESMI]` dengan placeholder `[ISI ...]`.
   → *Pain terbesar:* jam 24 jam berjalan sementara draft disusun manual.
8. **Ekspor tercatat** di audit trail.
   → *Pain:* bukti kepatuhan harus dapat ditelusuri.

**Manfaat terukurnya:** titik awal jam kepatuhan pindah dari *saat orang luar
memberi tahu* ke *saat kontennya muncul*, dan tim kepatuhan mulai dari draf yang
tinggal ditinjau, bukan dari halaman kosong.

**Yang tidak dilakukan:** tidak mengirim laporan ke portal OJK secara otomatis.
Keputusan melapor tetap milik manusia; sistem menyiapkan bahannya.

---

## Operational Context, Solution Boundary, and Adoption — *172 kata*

**Konteks pakai:** dijalankan berkelanjutan sebagai lapisan *pra-insiden* di
sisi hulu. Penggunanya analis SOC/CSIRT, tim kepatuhan, dan (pada visi Tahun-2)
pengawas regulator. Onboarding Docker Compose satu perintah; integrasi via
webhook + REST.

**Batas cakupannya, eksplisit:**

- **Hanya sumber publik/legal.** Tidak ada akses dark web berbayar, tidak ada
  peretasan, tidak ada akses ilegal.
- **Kami mendeteksi data bocorannya, bukan laporan tentang bocoran.** Ringkasan
  insiden seperti "Records: 67.000 accounts" tidak memuat PII, jadi pipeline
  membuangnya. Itu memang perilaku yang benar.
- **Bukan alat deteksi infrastruktur serangan.** Phishing kit tidak memuat PII;
  di luar cakupan.
- **Kami bukan pengganti CIRT/BSSN.** Peraturan BSSN 1 & 2/2024 mengatur respons
  pasca-insiden; SHARK-Fin melengkapi dari sisi hulu.
- **Tidak melapor otomatis ke OJK.** Menghasilkan draft siap-tinjau.
- **Combolist username bebas** (`rudi_h:pass123`) belum terdeteksi karena tidak
  ada anchor yang membedakannya dari prosa biasa.
- **Deteksi <24 jam adalah target rancangan**, bukan angka terukur produksi.

**Adopsi:** hambatan terbesarnya pengadaan, bukan teknologi. Siklus LJK kami
asumsikan **6–12 bulan (estimasi)**. Karena itu jalur Tier-3 (BPR dan fintech
kecil) lewat asosiasi kami dahulukan. Jalur regulator tetap dikejar paralel,
tapi pendapatan Tahun-1 tidak bergantung padanya.

---

## Innovation Level — *48 kata* (batas 50)

**Level 3 — Prototype, Validasi, atau Implementasi Awal.**

Bukti: repositori publik, demo live, 317 tes otomatis hijau di CI, rule engine
yang dapat dijalankan, 4 migrasi Alembic, dan harness evaluasi classifier. Belum
ada pilot berjalan, pengguna berbayar, maupun collector yang pernah jalan dengan
kredensial produksi. Usability testing belum dilakukan.

> **Kenapa Level 3, bukan 4.** Rubrik panduan (hlm. 19) menempatkan *functional
> prototype, MVP, source code repository, working dashboard, rule engine yang
> dapat dijalankan* dan *test case, model evaluation, security test awal* di
> Level 3. Semua itu ada. Level 4 (hlm. 19–20) menuntut pengguna aktif, MoU,
> pilot berjalan, atau revenue. Tidak satu pun kita punya. **Jangan naikkan.**

---

## Current Technical Reality, Data, and Integration — *298 kata*

**Yang sudah berjalan dan teruji (dapat diperiksa dengan menjalankan repo):**

Backend Python 3.11/FastAPI async, SQLAlchemy 2.0 + asyncpg, PostgreSQL 16,
Redis 7 (cache dedup opsional), APScheduler. Frontend React 18/Vite. **317 tes
lulus**; CI menjalankan tes + `alembic check` + regenerasi data demo.

**10 rute OpenAPI**, auth `X-API-Key` di endpoint tulis, ekspor, dan audit.
Skema dipegang **Alembic** (4 migrasi), menggantikan `create_all` yang tidak
bisa `ALTER` sehingga perubahan model gagal tanpa suara.

**Klasifikasi:** 8 tipe entitas dengan validasi algoritmik (Luhn, tanggal dan
provinsi NIK, checksum NPWP, 10 tabel BIN). Deterministik. `pipeline.classify()`
jadi satu-satunya jalur, dipakai bersama collector dan seeder, jadi demonya
tidak bisa menyimpang dari produksi.

**Perlindungan data:** satu fungsi `redact()` menangani combolist, URI koneksi,
API key, OTP, email, nomor HP, kartu, dan NIK. `STORE_RAW_CONTENT=false` jadi
default; `raw_content` tidak pernah diekspos. Secret webhook dienkripsi Fernet
dan payload ditandatangani HMAC-SHA256, jadi secret tidak pernah melintasi
jaringan.

**Lapisan LLM opsional (`app/enrichment/`), penasihat saja.** Kami jauhkan dari
jalur keputusan: skor tetap deterministik, karena skor dari model probabilistik
tidak bisa dipertanggungjawabkan ke regulator. Model juga tidak pernah menerima
konten mentah — pembuat query hanya melihat query lama dan hasilnya lewat
allowlist operator, adjudikator combolist hanya melihat profil struktural tanpa
satu nilai pun, ringkasan analis hanya melihat pratinjau teredaksi. Temuan yang
lolos hanya karena penilaian model ditandai `needs_human_review` dan tidak
memicu webhook. Kunci kosong berarti lapisan ini mati.

**Integrasi:** REST + webhook, siap dikonsumsi SIEM/SOAR.

**Kesenjangan yang kami akui:**

- **Collector belum pernah jalan dengan kredensial produksi.** Efektivitas
  deteksi di dunia nyata **belum terukur**.
- **MTTD belum terukur.** Instrumentasinya ada, tapi baris seed tidak punya
  waktu terbit sungguhan sehingga dilaporkan **`unmeasurable`**, bukan nol.
- **Lapisan LLM belum diuji terhadap data nyata.** Yang terbukti lewat tes
  adalah batas privasi dan perilaku gagalnya, bukan mutu penilaiannya.
- Pastebin butuh akun PRO. Belum ada: enkripsi at-rest, RBAC, rotasi key,
  rate limiting, multi-worker, multi-tenant.

---

## MVP Execution and Deployment Plan — *198 kata*

**Fase 1, koleksi langsung (2–4 minggu).** Menjalankan collector dengan
kredensial sungguhan (GitHub token, Google CSE, Telegram API, semuanya gratis).
Targetnya **angka pertama yang terukur**: MTTD sungguhan, tingkat true-positive
sungguhan, dan format bocoran yang belum kami pikirkan. Instrumentasinya sudah
siap dan yang kurang hanya jam operasional. Fase ini menutup kesenjangan
terbesar kami hari ini.

**Fase 2, validasi primer (paralel, 4–6 minggu).** Menjalankan E1–E3
(`docs/VALIDATION-INSTRUMENTS.md`): 5–8 wawancara CISO bank KBMI 3–4, 3–5
wawancara BPR/fintech, survei via PERBARINDO/AFPI/ASPI. Target: ≥2 LoI.
Ini pekerjaan yang tidak dapat digantikan kode.

**Fase 3, uji kegunaan dan iterasi (2 minggu).** Protokol 5 peserta sudah
tersusun (`docs/USABILITY-PROTOCOL.md`). Tugas kuncinya menguji apakah analis
bisa menjelaskan skor risikonya. Kalau tidak bisa, klaim transparansi kami gagal
di titik penggunaan.

**Fase 4, pilot (3 bulan, estimasi).** 2–3 lembaga, prioritas Tier-3 via
asosiasi. Kriteria sukses: MTTD terukur <24 jam pada ≥1 insiden nyata, presisi
>90% pada entitas ber-checksum yang diverifikasi analis, dan ≥1 draft SEOJK
benar-benar dipakai tim kepatuhan.

**Pengerasan teknis pra-pilot:** enkripsi at-rest, RBAC + rotasi key, rate
limiting, multi-worker, kebijakan retensi, monitoring.

**Risiko terbesarnya:** kapasitas satu orang. Fase 1 dan 3 bisa kami jalankan
sendiri, tapi Fase 2 dan 4 butuh akses dan endorsement. Itulah yang kami minta
dari PIDI.

---

## Problem and System Complexity — *187 kata*

Masalah ini tidak selesai dengan pencarian kata kunci, dan bukti terkuatnya
datang dari kegagalan kami sendiri.

**Angka Indonesia punya aturan sendiri.** NIK dan nomor kartu sama-sama 16
digit, dan yang memisahkan cuma urutan validasinya: Luhn dulu, baru decode
tanggal dan kode provinsi. Nomor rekening pun bisa lolos Luhn secara kebetulan
(sekitar 1 dari 10), jadi tanpa disambiguasi berbasis label, tabungan nasabah
akan dilaporkan sebagai kartu kredit. Lalu titik di sini berfungsi sebagai
pemisah ribuan, sehingga `float("240.000")` menghasilkan 240,0 dan dump 240 ribu
kartu diskor seperti dump 240 kartu.

**Bahasa dan formatnya juga lokal.** "MEGA DUMP" bukan Bank Mega, dan "dana
nasabah" bukan e-wallet DANA. Banyak nama bank Indonesia yang juga kata
sehari-hari, jadi pencocokan telanjang menghasilkan kebisingan sampai analis
berhenti percaya pada sistemnya.

**Bocoran asli ditulis posisional.** Combolist ditulis `email|password` tanpa
label apa pun, dump kartu ditulis `kartu|exp|cvv`. Detektor yang menunggu kata
"password" tidak akan menemukan apa-apa. Itu persis yang terjadi pada kami, dan
akibatnya bocoran 12.450 akun cuma dapat skor 14 LOW.

**Kepatuhan menambah satu lapisan lagi.** Deteksinya harus bisa dijelaskan, bisa
diaudit, dan tidak boleh menerbitkan ulang data yang seharusnya dilindungi.

---

## Processing Pipeline and Engineering Depth — *212 kata*

```
collector → dedup → classify → score → redact → persist → alert → report
```

**Collector** (`app/collectors/`): subclass `BaseCollector`, async-yield
`RawIntel`, dijadwalkan APScheduler. Ada backoff eksponensial, dedup per-sumber,
dan penghormatan rate limit (code search GitHub 10 req/menit). `posted_at`
bertipe `datetime | None` dan **tidak pernah** di-default ke waktu koleksi,
karena itu memalsukan sinyal kebaruan dan MTTD sekali jalan.

**Dedup:** SHA-256 konten. Fast-path Redis (`sharkfin:seen_hashes`, TTL 7 hari,
no-op bila Redis mati); Postgres otoritatif lewat unique index.

**Klasifikasi** (`app/pipeline.py::classify`): satu jalur, dipakai collector dan
seeder. Regex + validasi algoritmik. Nilai dimasker saat deteksi.

**Skor:** `clamp(Σ(bobot_dasar × confidence) × volume × kebaruan × kredibilitas,
0, 100)`. Volume kami baca dari **klaim di dalam teksnya**
(`extract_claimed_volume`, paham `240.000`, `1,3 juta`, `500rb`), bukan dari
jumlah entitas, karena dump biasanya menampilkan 3 sampel sambil mengklaim
240.000. Tier volumenya melintasi 4 orde besaran. Sebelumnya plafon datar
`≥1000 → ×2.0` menyamakan bocoran 3.000 record dengan dump 240.000.

**Redaksi:** satu fungsi `redact()` untuk semua teks yang keluar dari proses,
yaitu preview, context window, payload webhook, dan respons API.

**Persistensi:** Postgres, JSONB entitas, migrasi Alembic, drift dijaga
`alembic check` di CI.

**Alert:** webhook difilter severity, ditandatangani HMAC-SHA256, dan bersifat
best-effort. Webhook yang gagal tidak boleh menghilangkan temuan, dan ada tesnya.

**Kedalaman yang diuji:** 317 tes, termasuk cakupan pertama untuk
`_process_intel` dan keempat collector (fixture HTTP, tanpa jaringan). Keduanya
inti sistem yang sebelumnya nol tes.

---

## Algorithm or Rule Quality and Decision Transparency — *282 kata*

**Kami memilih determinisme.** Tidak ada ML sama sekali. Konsekuensinya dua:
setiap keputusan bisa dijelaskan baris per baris ke regulator, dan biaya
inferensinya nol karena tanpa GPU atau training. Yang kedua itulah yang membuat
harga Tier-3 masuk akal.

**Cara sistem memutuskan:**

1. **Deteksi**, tervalidasi algoritmik: Luhn (kartu), tanggal DDMMYY + kode
   provinsi 1–92 dengan konvensi +40 untuk perempuan (NIK), checksum mod-10
   berbobot (NPWP), tabel BIN 10 bank.
2. **Confidence per entitas**, ditetapkan per cabang aturan (misalnya 0,95 untuk
   BIN yang dikenal, 0,70 untuk yang tidak). Angka itu bukan hasil pelatihan, dan
   kami menyebutnya apa adanya.
3. **Skor** = jumlah berbobot × pengali volume/kebaruan/kredibilitas, clamp
   0–100 → severity (CRITICAL ≥86, HIGH ≥61, MEDIUM ≥31).

**Cara sistem menjelaskannya:** setiap skor membawa daftar faktor pembentuknya,
seperti `CREDIT_CARDx3`, `volume_massive (240247 records)`, `freshness_recent
(<24h)`, dan `source_telegram (x1.2)`. Analis bisa menelusuri angkanya sampai ke
sebabnya. Di lapisan inilah kami justru menemukan bug serius: collector GitHub
dan Google-dork memalsukan `posted_at = now()`, jadi setiap temuan dapat pengali
×1,3 sambil menampilkan justifikasi `freshness_critical (<1h)` yang **tidak
benar**. Skor yang menipu lebih berbahaya daripada skor yang salah, karena
tampak beralasan.

**Kualitas yang terukur, berikut batasnya:**

`backend/eval/` berisi korpus berlabel 56 kasus (21 negatif) dan harness
presisi/recall. Skornya saat ini 100% di seluruh tipe. **Angka itu tidak boleh
dikutip sebagai klaim kemampuan.** Korpusnya ditulis oleh orang yang sama yang
menulis detektornya, dan sebagian kasusnya ditambahkan setelah bug-nya ketemu.
Skor sempurna cuma berarti korpus dan kodenya saling setuju, yaitu konsistensi
diri, bukan performa lapangan. Janji Tahap-2 berupa 200 sampel bocoran
tersanitasi juga **belum kami penuhi**.

**Nilai sebenarnya dari set ini ada pada bug yang ditemukannya.**
`0000000000000000` lolos Luhn karena jumlahnya 0, lalu terdeteksi sebagai kartu.
Nomor rekening yang lolos Luhn direbut detektor kartu. Keduanya sekarang jadi
kasus uji permanen.

---

## User Flow, Usability Testing, and Product Iteration — *217 kata*

**Alur pengguna:** Landing → Dashboard (stat cards, feed ancaman, distribusi
sumber) → klik temuan → panel detail (entitas termasker + confidence, faktor
risiko, rekomendasi) → ubah status → ekspor draft OJK/intel.

**Posisi jujurnya: uji kegunaan formal dengan pengguna belum kami jalankan.**
Kami tidak akan menyebutnya sudah. Yang ada baru protokol tertulis
(`docs/USABILITY-PROTOCOL.md`, 5 peserta, 6 tugas, lembar observasi) yang siap
dijalankan.

**Iterasi yang benar-benar sudah dikirim** datang dari inspeksi kode, bukan dari
pengguna, dan kami menyebutnya apa adanya:

- **Pencarian di feed tidak pernah berfungsi.** Filternya membaca `raw_content`,
  field yang sengaja tidak pernah dikembalikan API, jadi setiap kata selain nama
  institusi atau URL gagal tanpa suara. Sekarang mencari di preview, tag, sumber,
  dan tipe entitas.
- **Trend di dashboard dikarang.** `'↑ +3 dalam 24 jam terakhir'`, `'↓ 3 insiden
  diselesaikan'`, dan `'dari 18 sumber aktif'` (padahal collector-nya cuma 4)
  semuanya string keras yang tampil seolah terhitung. Sekarang diturunkan dari
  respons.
- **"Estimasi Record Bocor"** menampilkan `total × 5`, tebakan keras. Kami ganti
  dengan jumlah entitas yang benar-benar terdeteksi.
- **Label sumber HIBP** merujuk collector yang tidak pernah ada. Sudah dihapus.

**Tugas terpenting di protokol** menguji klaim inti produk: *"Sistem memberi skor
X. Dari mana angka itu, dan apakah Anda setuju?"* Kalau peserta tidak bisa
menjelaskannya, transparansi kami gagal di titik penggunaan, sebagus apa pun
kodenya. Hasilnya akan kami catat di `docs/USABILITY-RESULTS.md`, lengkap dengan
temuan yang **tidak** kami perbaiki beserta alasannya.

---

## Team Capability and Execution Ownership — *203 kata*

**Satu orang, kepemilikan penuh, tanpa ambiguitas.** Muhammad Rifqi Haikal
memegang seluruh lapisan: arsitektur, collector, classifier, scorer, API,
frontend, tes, CI/CD, migrasi, deployment, riset regulasi, sampai proposal.

**Bukti kapabilitasnya bisa diperiksa, bukan cuma diklaim:** repositori publik
dengan riwayat commit, 317 tes lulus, CI hijau (tes, `alembic check`, dan drift
data demo), 4 migrasi Alembic, 10 rute OpenAPI, dan demo yang live.

**Ada bukti yang lebih relevan daripada jumlah tes,** yaitu kemampuan menemukan
kesalahan sendiri. Siklus Tahap-3 kami mulai dengan menjalankan data demo kami
lewat pipeline kami sendiri. Dari situ ketahuan seeder tidak pernah memanggil
classifier, combolist tidak terdeteksi, dan endpoint publik menerbitkan ulang
password. Untuk sistem yang memegang data orang lain, kemampuan menemukan dan
melaporkan hal seperti itu yang paling menentukan.

**Latar belakang:** 1–3 tahun keamanan siber dan blockchain, aktif CTF (analisis
pola ancaman, reverse engineering), yang sejalan dengan inti OSINT dan
threat-intelligence.

**Risiko bus-factor nyata dan tidak kami tutupi.** Mitigasinya hari ini teknis:
modularitas (collector, classifier, dan API terpisah), 317 tes, CI, migrasi
berversi, plus dokumentasi yang mencatat batas dan kegagalan (`FIXES.md`).
Siapa pun bisa melanjutkan dari repositorinya.

**Ini kebutuhan, bukan klaim:** 1 backend/data engineer untuk kapasitas, dan 1
advisor kepatuhan eks-OJK/PPATK untuk kredibilitas regulasi yang tidak bisa
digantikan kode. Keduanya belum ada.

---

## Continuation Readiness — *179 kata*

**Yang mendorong solusi ini regulasi, bukan hackathon.** SEOJK 29/2022
(notifikasi 24 jam), UU PDP 27/2022 (3×24 jam, sanksi sampai 2% pendapatan
tahunan), dan POJK 12/2024 (strategi anti-fraud untuk **seluruh LJK**) tetap
berlaku tanpa bergantung pada kompetisi ini.

**Langkah 90 hari pertama setelah hackathon,** diurutkan dari kesenjangan
terbesar:

1. **Koleksi langsung** dengan kredensial sungguhan, untuk mendapat MTTD terukur
   pertama. Instrumentasinya siap dan yang kurang cuma jam operasional.
2. **Wawancara E1–E3**, untuk bukti primer pertama. Instrumennya siap.
3. **Uji kegunaan 5 peserta**, untuk siklus iterasi yang berbukti.
4. **Pengerasan pra-pilot:** enkripsi at-rest, RBAC, rate limiting, multi-worker,
   dan kebijakan retensi.

**Keberlanjutan teknisnya:** repositori publik, CI, migrasi berversi, biaya infra
**Rp 3–8 juta/bulan (estimasi)**, dan **tanpa biaya inferensi ML**. Sistemnya bisa
terus jalan dengan biaya rendah walau tanpa pendanaan.

**Keberlanjutan timnya justru keterbatasan yang sebenarnya.** Kapasitas satu orang
membatasi berapa pilot yang bisa jalan paralel. Prioritas rekrutmen kami advisor
kepatuhan dulu, karena ia membuka pintu yang tidak bisa dibuka kode, baru
engineer.

**Yang kami minta:** akses dan endorsement ke jalur asosiasi (PERBARINDO, AFPI)
dan anchor regulator, mentorship, serta dukungan perekrutan. Bukan cuma dana.

---

## Quantified Value, Business Model, and ROI — *284 kata*

**Yang kami ciptakan selisih waktu, bukan pencegahan breach.**

Menurut IBM 2024, rata-rata identifikasi breach di sektor keuangan **±168 hari**,
dan breach di atas 200 hari jauh lebih mahal daripada yang di bawah 200 hari.
**Selisih dwell-time itulah target kami, bukan keseluruhan USD 5,9 juta per
breach** (acuan IBM 2023, dan itu bukan jaminan). Kami tidak mengklaim bisa
mencegah kebocoran. Kami mempersempit jarak antara kebocoran dan respons.

**Nilai kepatuhannya konkret.** Hitungan 24 jam SEOJK 29/2022 mulai saat
institusi *mengetahui*. Kalau yang memberi tahu peneliti eksternal, jamnya sudah
jalan sebelum timnya sadar. Deteksi di hulu plus draf siap-tinjau menyerang dua
sisi sekaligus: kapan jamnya mulai, dan berapa lama drafnya disusun.

**Model bisnisnya SaaS berjenjang (semua harga estimasi):**

| Tier | Target | Harga |
|---|---|---|
| Tier-1 Regulator | OJK/BI/BSSN/PPATK | Rp 300–500 juta/tahun, negosiasi |
| Tier-2 Profesional | Bank KBMI 3–4, bank digital, fintech menengah | Rp 30–75 juta/bulan |
| Tier-3 Reguler | BPR, fintech P2P kecil | Rp 5–15 juta/bulan (acuan Rp 8 juta) |

**Pasar (estimasi, bottom-up dari denominator resmi OJK/BI):** TAM **Rp 350–550
miliar/tahun** (105 bank umum, ~1.360 BPR, 97 fintech P2P berizin, ~50 penerbit
e-wallet, 4 regulator). SAM **Rp 70–100 miliar/tahun**. SOM 12–24 bulan
pasca-pilot **Rp 0,3–2,5 miliar/tahun**.

**Unit economics:** infra **Rp 3–8 juta/bulan (estimasi)**, API sumber sekitar
Rp 0 (Google CSE gratis ~100 query/hari, Telegram dan GitHub publik), serta
**tanpa biaya ML/GPU**. Itulah yang bikin marjinnya tinggi dan Tier-3 tetap
terjangkau. **Break-even di 8 klien Tier-3 atau 2 klien Tier-2.**

**Argumen ROI untuk Tier-3:** satu insiden saja sudah berisiko sanksi UU PDP
sampai 2% pendapatan tahunan, ditambah biaya notifikasi dan remediasi. Langganan
sekitar Rp 8 juta/bulan jadi proporsional terhadap eksposurnya.

**Asumsi yang belum tervalidasi: WTP riil.** Kalau ternyata di bawah Rp 5
juta/bulan, denominator SAM dan SOM kami harus dikoreksi turun. Menguji itu
tujuan E2.

---

## Adoption, Growth Strategy, and Competitive Moat — *238 kata*

**Akuisisi: land and expand lewat segmen yang diabaikan.** Pemain enterprise
(Telkomsigma, ITSEC Asia, Recorded Future, Group-IB) berorientasi integrasi
berat dan harga tinggi, jadi kami duga tidak terjangkau ~1.360 BPR dan fintech
kecil. Itu **hipotesis white space**, bukan temuan.

**Jalur distribusi:**
1. **Asosiasi.** Satu demo PERBARINDO menjangkau puluhan BPR. Jalur utama
   Tahun-1.
2. **Anchor regulator** (OJK): siklus panjang, jadi **pendapatan Tahun-1 tidak
   bergantung padanya**.
3. **Webhook-native**, onboarding di bawah 1 hari.
4. **Demo publik** sebagai top-of-funnel.

**Pertumbuhan:** Tahun-1 1 anchor pilot + 2–3 Tier-3 berbayar (**ARR Rp 0,3–0,6
miliar, estimasi**); Tahun-2 2 Tier-2 + 8 Tier-3 (**ARR Rp 2–2,5 miliar,
estimasi**), dibatasi kapasitas tim.

**Moat kami bisa diuji, dan letaknya bukan di model:**

1. **Classifier yang Indonesia-native.** Lebih dari regex: disambiguasi NIK dan
   kartu lewat urutan Luhn, rekening lolos-Luhn yang tidak boleh direbut
   detektor kartu, parsing angka Indonesia, nama bank yang beririsan kata
   sehari-hari, format posisional combolist. Setiap butirnya berasal dari bug
   nyata yang kami temukan lalu kunci dengan tes.
2. **Jembatan dari deteksi ke kewajiban regulasi.** Draf SEOJK 29/2022
   siap-tinjau plus audit trail immutable. **Kami tidak menemukan kompetitor
   yang menawarkan ini** dalam penelusuran materi publik. Mereka berhenti di
   melaporkan temuan.
3. **Determinisme yang bisa diaudit.** LLM ada di lapisan penasihat, bukan
   jalur keputusan — itu yang membuatnya bisa dipertanggungjawabkan.

**Kompetitor terdekat kami CSIRTradar** (PT Prosperita, Okt 2025): fokus dark
web, kredensial generik, tanpa keluaran kepatuhan. **Keberadaannya memvalidasi
pasarnya**, dan keduanya saling melengkapi.

**Secara struktur,** Indonesia belum punya padanan FS-ISAC. Feed lintas-lembaga
masih **visi Tahun-2**; sistem kami single-tenant.

---

## Lampiran

Panduan memberi empat slot lampiran, dan **link attachment hanya boleh satu**.

| Slot | Isi |
|---|---|
| **Video Submission** | Link YouTube, **publik** (bukan unlisted), maks 180 detik. Skrip: `docs/VIDEO-SCRIPT.md` |
| **File Attachment** | `docs/P0668 - SHARK-Fin (Deteksi Dini dan Manajemen Risiko Kebocoran Data Keuangan Indonesia).pdf` |
| **Link Attachment** *(satu saja)* | `https://github.com/0xNoramiya/shark-fin` |
| **CV Attachment** | LinkedIn atau CV ketua di Google Drive, akses publik |

Repo dipilih sebagai satu-satunya link karena dari sana semua bukti lain
terjangkau tanpa minta akses tambahan: `README.md` menuju demo live, `FIXES.md`
memuat catatan perbaikan terverifikasi, `backend/eval/` berisi korpus berlabel
dan harness evaluasi, dan `docs/` memuat arsitektur, validasi pasar, instrumen
wawancara, serta protokol uji kegunaan.

**Sebelum submit, pastikan:** repo berstatus publik, demo Vercel hidup, dan
video sudah publik. Panduan menekankan setiap tautan harus terbuka tanpa
permintaan akses.
