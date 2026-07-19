# Dokumentasi

| Dokumen | Isi |
|---|---|
| **[SYSTEM-ARCHITECTURE.md](SYSTEM-ARCHITECTURE.md)** | Arsitektur sistem: komponen, pipeline koleksi end-to-end, model data, endpoint, lapisan enrichment LLM yang bersifat penasihat, postur keamanan dan kepatuhan, keterbatasan yang diakui |
| [../FIXES.md](../FIXES.md) | Catatan perbaikan terverifikasi — apa yang rusak, apa yang sudah diperbaiki, dan **apa yang belum** |
| [../CLAUDE.md](../CLAUDE.md) | Panduan kerja di kodebase ini: perintah, jebakan yang mudah dilanggar, aturan lapisan enrichment |

Jalur tercepat memahami cara kerjanya: bagian *pipeline koleksi* di
`SYSTEM-ARCHITECTURE.md` → `backend/app/pipeline.py` → jalankan
`docker compose exec backend pytest -q`.

- **Demo video:** https://youtu.be/7RoV3yaRrlw
- **Demo live:** https://shark-fin-zeta.vercel.app/

## Prinsip dokumen di sini

**Tidak ada klaim yang tidak bisa diperiksa terhadap kode.** Setiap angka teknis
dapat diverifikasi dengan menjalankan repositorinya. Keterbatasan ditulis
eksplisit — bagian "Belum diperbaiki" di `FIXES.md` sengaja dipelihara sebagai
bagian tetap dari dokumentasi, bukan catatan sementara.
