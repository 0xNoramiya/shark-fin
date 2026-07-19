# Protokol Uji Kegunaan

Pertanyaan Tahap-3 **"User Flow, Usability Testing, and Product Iteration"**
menanyakan bagaimana pengalaman pengguna *telah diuji dan diperbaiki*. Saat ini
jawabannya: belum pernah. Yang dinilai bukan kecantikan UI, melainkan adanya
**siklus**: uji → temuan → perbaikan → bukti.

Protokol ini dirancang untuk diselesaikan dalam satu sore.

---

## Peserta

**5 orang sudah cukup** — pengujian kegunaan mencapai titik jenuh dengan cepat;
peserta ke-6 jarang menemukan hal baru.

Idealnya analis SOC atau staf IT keuangan. **Bila tidak ada, tetap jalankan
dengan orang teknis mana pun** (developer, mahasiswa TI, rekan CTF). Sebagian
besar masalah kegunaan di dashboard ini bersifat umum: apakah orang bisa
menemukan temuan paling berisiko, memahami *mengapa* skornya demikian, dan
menghasilkan draft laporan. Catat latar belakang tiap peserta secara jujur —
menyamarkan mahasiswa sebagai "analis" persis jenis klaim yang harus dihindari
proyek ini.

## Aturan fasilitator

1. **Jangan bantu.** Diam terasa lama; biarkan. Momen peserta tersesat adalah
   datanya.
2. **Jangan jelaskan UI.** Jika harus menjelaskan, itu temuan — catat.
3. Balikkan pertanyaan: "Menurut Anda apa yang akan terjadi kalau diklik?"
4. **Minta berpikir bersuara.** "Apa yang sedang Anda cari sekarang?"
5. Catat **waktu per tugas** dan **titik macet**, bukan opini.
6. Di akhir saja, tanyakan pendapat. Pendapat di tengah tugas merusak data.

---

## Tugas

Berikan satu per satu. Jangan sebut nama fitur — sebut tujuan.

**Tugas 1 — Orientasi (target <60 detik)**
> "Anda analis keamanan di sebuah bank. Ini layar Anda pagi ini. Tanpa mengklik
> apa pun: apa yang sistem ini beri tahu, dan apa yang paling mendesak?"

Diamati: apakah severity terbaca? Apakah angka-angka stat cards dipahami?

**Tugas 2 — Triase (target <90 detik)**
> "Temukan kebocoran paling berisiko yang menyangkut BRI."

Diamati: filter atau scroll? Apakah pencarian dicoba? Apakah skor risiko
dipercaya?

**Tugas 3 — Kepercayaan pada keputusan (paling penting)**
> "Sistem memberi temuan ini skor [X]. Menurut Anda dari mana angka itu, dan
> apakah Anda setuju?"

Diamati: apakah risk factors ditemukan? Apakah dipahami? **Ini menguji klaim
inti produk — transparansi keputusan.** Jika peserta tidak dapat menjelaskan
skornya, klaim explainability gagal di titik penggunaan, apa pun isi kodenya.

**Tugas 4 — Alur kerja**
> "Anda sudah memverifikasi ini nyata. Tandai statusnya."

**Tugas 5 — Keluaran regulasi (target <2 menit)**
> "Atasan Anda meminta draft notifikasi OJK untuk temuan ini dalam 24 jam.
> Hasilkan."

Diamati: tombol ekspor ditemukan? Apakah jelas hasilnya *draft*, bukan laporan
resmi? Apakah placeholder `[ISI ...]` dipahami?

**Tugas 6 — Batas sistem**
> "Menurut Anda apa yang **tidak** bisa dilakukan sistem ini?"

Diamati: apakah muncul harapan berlebih (real-time? dark web? auto-lapor ke
OJK?). Salah paham di sini adalah risiko adopsi, bukan sekadar UI.

---

## Lembar observasi

Satu per peserta:

```
Peserta: [P1]  Latar: [developer / analis SOC / mahasiswa TI]  Tanggal:
Tugas 1  selesai: Y/T   waktu:      macet di:
Tugas 2  selesai: Y/T   waktu:      macet di:
Tugas 3  selesai: Y/T   waktu:      bisa jelaskan skor: Y/T
Tugas 4  selesai: Y/T   waktu:      macet di:
Tugas 5  selesai: Y/T   waktu:      paham ini draft: Y/T
Tugas 6  ekspektasi keliru yang muncul:
Kutipan verbatim (kebingungan/kejutan):
```

---

## Bug yang sudah diketahui — jangan hitung sebagai temuan baru

Sudah teridentifikasi dari kode; perbaiki sebelum sesi agar peserta tidak
menghabiskan waktu pada bug yang sudah kita ketahui:

- **Pencarian di feed tidak berfungsi.** `ThreatFeed.jsx:35` memfilter
  `t.raw_content`, field yang **tidak pernah dikembalikan API** (sengaja — itu
  data mentah). Jadi kotak pencarian sesungguhnya hanya mencocokkan
  `institution_tags` dan `source_url`, dan gagal senyap untuk semua kata lain.
- **Badge "LIVE"** pada feed adalah markup statis.
- **"Memindai 4 sumber"** dengan waktu keras (`2 menit lalu`, `52 menit lalu`)
  bukan kesehatan collector sungguhan.

---

## Setelah sesi

Buat `docs/USABILITY-RESULTS.md`:

1. **Temuan**, diurutkan berapa peserta mengalaminya (3 dari 5 > 1 dari 5).
2. **Perbaikan yang dikirim**, dengan commit — inilah *bukti iterasi*, bagian
   yang benar-benar dinilai.
3. **Temuan yang tidak diperbaiki**, beserta alasannya. Ini menunjukkan
   penilaian prioritas, bukan kelalaian.

Format untuk jawaban Tahap-3: *"5 sesi; N peserta gagal menjelaskan skor risiko
→ risk factors dipindah ke atas panel detail (commit abc123); M mengira laporan
otomatis terkirim ke OJK → label `[BELUM RESMI]` dinaikkan ke header."*

Konkret, kecil, dan benar-benar terjadi — jauh lebih kuat daripada klaim "UI
telah diuji secara menyeluruh".
