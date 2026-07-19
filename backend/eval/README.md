# Evaluasi Classifier — Set Berlabel

Mengukur presisi & recall `PatternScanner` terhadap korpus berlabel.

```bash
docker compose exec backend python -m scripts.eval_classifier
docker compose exec backend python -m scripts.eval_classifier --errors   # tampilkan tiap FP/FN
```

## Batas kejujuran korpus ini

Baca ini sebelum mengutip angka mana pun.

- **Skor 100% di sini bukan bukti mutu deteksi.** Korpus ini ditulis oleh orang
  yang sama yang menulis detektornya, dan beberapa kasus ditambahkan justru
  setelah bug ditemukan. Angka sempurna berarti korpus dan kode saling setuju —
  itu mengukur konsistensi diri, bukan performa lapangan. **Jangan kutip "presisi
  100%" sebagai klaim kemampuan.**
- **Nilai sebenarnya dari set ini ada pada bug yang ditemukannya**, bukan pada
  skornya. Sejauh ini: `0000000000000000` lolos Luhn (semua digit sama →
  jumlah 0, 0 mod 10 = 0) dan terdeteksi sebagai kartu kredit; dan nomor
  rekening yang kebetulan lolos Luhn (±1 dari 10) direbut detektor kartu
  sehingga rekening tabungan nasabah dilaporkan sebagai kartu kredit — dengan
  bobot risiko lebih tinggi. Keduanya kini menjadi kasus uji.
- Fungsi jangka panjangnya adalah **jaring regresi**: setiap bug detektor baru
  harus masuk ke sini agar tidak kembali diam-diam.

- **Korpus bersifat sintetis, bukan sampel bocoran nyata.** Setiap kasus ditulis
  tangan untuk meniru format yang benar-benar beredar (combolist, dump kartu,
  `.env` ter-commit, log OTP), tetapi tidak ada satupun data nyata di dalamnya.
  Angka di bawah mengukur perilaku detektor terhadap format yang **sudah kami
  ketahui** — bukan terhadap distribusi sesungguhnya di lapangan.
- **Konsekuensinya, recall di sini adalah batas atas.** Format yang belum kami
  pikirkan tidak ada di korpus, sehingga tidak bisa menurunkan skor. Recall
  nyata hanya terukur lewat koleksi langsung.
- **Ini bukan 200 sampel bocoran tersanitasi** yang dijanjikan pada Tahap-2.
  Janji itu belum dipenuhi; korpus saat ini lebih kecil dan sintetis.
- Nomor kartu adalah nomor sintetis yang valid-Luhn pada BIN Indonesia asli.
  Nomor NIK sengaja **tidak** valid-Luhn — 16 digit yang lolos Luhn
  diperlakukan sebagai kartu kredit, dan justru itu disambiguasi yang diuji.

## Format korpus (`corpus.jsonl`)

Satu kasus per baris:

```json
{"id": "cc-01", "text": "...", "expect": {"CREDIT_CARD": 1, "BANK_NAME": 1}, "note": "..."}
```

`expect` adalah jumlah entitas per tipe yang seharusnya terdeteksi. Tipe yang
tidak disebut harus berjumlah nol — sehingga kasus negatif ditulis dengan
`"expect": {}`.

## Menambah kasus

Kasus negatif sama pentingnya dengan positif: false positive pada `BANK_NAME`
("MEGA DUMP" → Bank Mega) dan kredensial palsu dari URL/tanggal adalah sumber
kebisingan utama bagi analis. Setiap bug detektor yang ditemukan sebaiknya
ditambahkan sebagai kasus di sini.
