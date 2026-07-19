# Instrumen Validasi Primer (E1–E3)

Tahap-2 menyatakan terus terang: *"belum ada wawancara/survei selesai dengan
hasil yang dapat dikutip, dan belum ada LoI yang ditandatangani."* Itu masih
benar. Pertanyaan Tahap-3 **"Validated User Problem and Evidence"** meminta bukti
bahwa masalahnya nyata — dan statistik otoritas membuktikan masalahnya ada, bukan
bahwa **pengguna** menginginkan solusi ini.

Dokumen ini adalah instrumennya, bukan hasilnya. Hasil hanya muncul bila
wawancaranya benar-benar dijalankan.

---

## Aturan main

1. **Jangan menjual.** Sekali responden merasa sedang dijual, jawabannya menjadi
   sopan dan tidak berguna. Sebut sebagai riset, bukan demo.
2. **Tanyakan perilaku masa lalu, bukan niat masa depan.** "Apa yang Anda lakukan
   saat insiden terakhir?" bernilai; "Apakah Anda akan memakai ini?" tidak —
   orang bilang ya lalu tidak membeli.
3. **Jangan sebutkan harga lebih dulu.** Biarkan responden yang menyebut angka.
   Menyebut "Rp 8 juta/bulan" duluan hanya akan divalidasi, bukan diuji.
4. **Rekam kutipan verbatim.** Yang bisa dikutip di proposal adalah kalimat
   mereka, bukan ringkasan Anda.
5. **Catat jawaban yang membantah tesis.** Wawancara yang hanya membenarkan
   asumsi adalah wawancara yang gagal, dan juri tahu itu.

---

## E1 — Bank KBMI 3–4 & bank digital (target 5–8)

**Responden:** CISO / Head of IT Security / Head of Fraud Risk.
**Durasi:** 30 menit. **Metrik sukses:** ≥60% menyatakan tidak punya kanal
pemantauan OSINT proaktif.

**Pembuka (30 detik).** "Saya sedang meneliti bagaimana lembaga keuangan
Indonesia mengetahui datanya bocor di kanal publik. Saya tidak sedang menjual —
saya butuh memahami prosesnya. Boleh saya rekam untuk catatan?"

**Konteks**
1. Bisa ceritakan bagaimana tim Anda mengetahui ada data institusi beredar di
   luar? Siapa yang biasanya memberi tahu lebih dulu?
2. Kapan terakhir hal itu terjadi? Apa yang terjadi di 24 jam pertama?
3. Siapa yang secara formal bertanggung jawab memutuskan "ini insiden yang wajib
   dilaporkan"?

**Proses saat ini**
4. Adakah yang secara rutin memantau Telegram, paste site, atau GitHub untuk
   nama institusi Anda? *(inti E1 — dengarkan "tidak ada" vs "ada tapi manual")*
5. Kalau ada: manual atau ada tools? Berapa orang, berapa jam per minggu?
6. Kalau vendor: siapa, dan apa yang membuatnya cukup / tidak cukup?

**SEOJK 29/2022 — jam 24 jam**
7. Bagaimana proses menyusun notifikasi awal 24 jam itu berjalan hari ini?
8. Berapa lama menyiapkan draftnya, dan siapa yang harus menyetujui?
9. Apa bagian tersulitnya — mendeteksi, memverifikasi, atau menyusun laporannya?
   *(jawaban di sini menentukan apakah produk ini bernilai)*

**Risiko & prioritas**
10. Dalam daftar risiko siber Anda tahun ini, di mana posisi kebocoran data di
    kanal publik? Apa yang di atasnya?
11. Apa yang harus terjadi supaya ini naik prioritas?

**Penutup**
12. Kalau ada sistem yang memberi tahu dalam hitungan jam, apa yang akan Anda
    lakukan dengan informasi itu? *(uji apakah deteksi dini benar-benar dapat
    ditindaklanjuti — kalau tidak, seluruh tesis produk goyah)*
13. Apa alasan paling mungkin institusi Anda **tidak** memakai sistem semacam
    ini? *(pertanyaan terpenting — pertanyaan keberatan)*
14. Siapa lagi yang sebaiknya saya ajak bicara?

---

## E2 — BPR & fintech P2P/LPBBTI (target 3–5)

**Responden:** IT Manager / Direktur Kepatuhan.
**Metrik sukses:** ≥40% menyebut WTP dalam rentang Tier-3.

Pertanyaan 1–9 sama seperti E1, lalu:

10. Apakah **POJK 12/2024** (strategi anti-fraud untuk seluruh LJK) mengubah apa
    yang harus Anda lakukan? *(uji apakah pendorong regulasi terasa nyata di
    segmen ini, atau hanya di atas kertas)*
11. Berapa anggaran keamanan siber tahunan institusi Anda, kira-kira?
12. Untuk kapabilitas semacam ini, angka bulanan berapa yang terasa wajar bagi
    institusi seukuran Anda? *(biarkan mereka menyebut duluan — jangan pancing)*
13. Siapa yang menandatangani pengeluaran sebesar itu, dan berapa lama siklusnya
    dari tertarik sampai kontrak?
14. Kalau harganya Rp 5 juta/bulan, apa yang tetap menghalangi?

---

## E3 — Survei kuantitatif via asosiasi

**Kanal:** PERBARINDO (BPR), AFPI (fintech P2P), ASPI (sistem pembayaran).
**Target:** 30–50 respons. **Panjang:** maksimal 8 pertanyaan — lebih dari itu
tingkat penyelesaian jatuh.

1. Jenis institusi Anda? *(BPR / fintech P2P / bank umum / e-wallet / lainnya)*
2. Apakah institusi Anda memantau kanal publik (Telegram, paste site, GitHub)
   untuk kebocoran data nasabah? *(Ya, otomatis / Ya, manual / Tidak / Tidak tahu)*
3. Dalam 24 bulan terakhir, pernahkah mengetahui data institusi beredar di luar?
   *(Ya / Tidak / Tidak dapat menjawab)*
4. Jika ya — dari mana kabar itu pertama kali datang? *(tim internal / peneliti
   eksternal / regulator / nasabah / media / vendor)*
5. Seberapa yakin institusi Anda dapat memenuhi notifikasi awal 24 jam SEOJK
   29/2022 hari ini? *(skala 1–5)*
6. Apa hambatan terbesarnya? *(deteksi / verifikasi / penyusunan laporan /
   persetujuan internal / tidak ada hambatan)*
7. Berapa anggaran bulanan yang wajar untuk pemantauan kebocoran + draft
   kepatuhan otomatis? *(<5 jt / 5–15 jt / 15–50 jt / >50 jt / tidak akan beli)*
8. Bersediakah dihubungi untuk pilot? *(ya + kontak / tidak)*

> Pertanyaan 4 adalah inti: bila mayoritas menjawab **bukan tim internal**, itu
> memvalidasi tesis "lembaga kalah cepat dari orang luar" dengan bukti primer,
> bukan lagi dengan anekdot BRI Life/BPJS.

---

## E4 — Letter of Intent (target ≥2)

Hanya diajukan setelah wawancara, dan hanya kepada yang menyebut masalah ini
nyata tanpa dipancing. LoI **tidak mengikat**; mintalah seperti apa adanya.

Isi minimum: nama institusi, PIC, pernyataan masalah relevan, kesediaan ikut
pilot terbatas, jangka waktu. Satu halaman. Jangan minta komitmen anggaran —
itu memperlambat tanda tangan dan tidak dibutuhkan untuk Tahap-3.

---

## Template pesan LinkedIn

> Selamat siang Pak/Bu [Nama]. Saya Rifqi, sedang meneliti bagaimana lembaga
> keuangan Indonesia mengetahui data mereka bocor di kanal publik — khususnya
> jarak antara kewajiban notifikasi 24 jam SEOJK 29/2022 dan kenyataan bahwa
> kebocoran sering diketahui dari pihak luar lebih dulu.
>
> Saya tidak sedang menjual apa pun. Saya butuh 30 menit untuk memahami
> prosesnya dari orang yang menjalaninya. Apakah ada waktu minggu ini atau
> depan?

---

## Pencatatan hasil

Buat `docs/VALIDATION-RESULTS.md` berisi, per wawancara: tanggal, jenis
institusi (anonim bila diminta), peran, **kutipan verbatim**, dan yang paling
penting — **hal yang membantah asumsi kami**. Ringkas E3 sebagai distribusi,
bukan rata-rata.

Bila hanya 3 dari 8 wawancara terlaksana, laporkan 3. Angka kecil yang jujur
mengalahkan klaim besar yang tidak dapat diperiksa — dan konsisten dengan
posisi proyek ini sejak Tahap-2.
