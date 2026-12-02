# PoC v2 - Pilihan B (commit JSON ke repo)

Disiapkan 2026-12-02 09:15 WIB, BELUM di-push ke repo. Butuh persetujuan Fatih.

## Kenapa v2

Run #1 v1 sukses (13 detik, artifact 21,7 KB), yang berarti parser
mencapai VERIFIED, tetapi isi artifact belum bisa dibaca Heno karena
unduh artifact butuh login GitHub. V2 menyelesaikan jalur konsumsi
itu: setelah parse sukses, workflow menyalin JSON ke
`data/greencloud-latest.json` dan meng-commit-nya ke branch main.
Heno lalu bisa membaca file itu tiap jam lewat koneksi GitHub yang
sudah terverifikasi (get_file_contents, commit 91d2c6c), tanpa
artifact dan tanpa token tambahan.

## Yang berubah dari v1 (hanya file workflow)

- `permissions.contents` dari `read` menjadi `write`, supaya langkah
  commit bisa push dengan GITHUB_TOKEN bawaan runner.
- Checkout memakai `fetch-depth: 0`, supaya push dari runner tidak
  bermasalah dengan shallow clone.
- Langkah baru terakhir: "Commit JSON to repo (Pilihan B)".
  Logikanya: salin `greencloud-latest.json` ke
  `data/greencloud-latest.json`, `git add`, lalu commit dan push
  hanya kalau isinya berubah. Kalau sama, tidak ada commit.
- Trigger tetap `workflow_dispatch` saja. TIDAK ada `schedule`.
- Langkah artifact tetap ada, supaya run lama tetap bisa diaudit.
- Parser tidak berubah, dan parser tetap exit 1 kalau bukan
  VERIFIED, jadi langkah commit tidak jalan kalau datanya challenge
  atau tanpa harga. Tidak ada data buruk yang ter-commit.

## Yang sudah diuji di sini (lokal, 2026-12-02 09:15 WIB)

- YAML workflow valid (PyYAML). Kunci `on` terbaca sebagai `True`
  oleh PyYAML, itu quirk parser lama yang sama seperti v1, dan v1
  sudah terbukti jalan di GitHub, jadi bukan masalah.
- Logika commit disimulasikan di repo git lokal: run pertama dengan
  JSON uji (42 produk, 42 harga, 18 qualifying) membuat 1 commit,
  run kedua dengan JSON yang sama tidak membuat commit baru dan
  total commit tetap 1. Sesuai harapan.

## Cara menguji v2 (setelah disetujui)

1. Ganti file `.github/workflows/greencloud-check-poc.yml` di repo
   dengan versi v2 ini, commit dan push ke main.
2. Buka Actions, jalankan "GreenCloud check (PoC)" manual sekali.
3. Periksa: run sukses, dan file `data/greencloud-latest.json`
   muncul atau ter-update di repo.
4. Heno membaca file itu lewat koneksi GitHub dan memeriksa:
   status VERIFIED, products_count 42, products_with_price 42,
   qualifying 18, sama dengan baseline 2 Desember 05:58 WIB.
5. Kalau langkah 4 cocok, barulah bahas schedule per jam dan
   penggantian cron produksi. Keduanya masih butuh persetujuan
   terpisah dan TIDAK termasuk dalam v2 ini.

## Yang TIDAK dilakukan v2

- Tidak menambah schedule.
- Tidak mengubah cron produksi Muse, script produksi, baseline,
  filter qualifying, atau aturan notifikasi.
- Tidak mengubah parser atau menambah dependensi.
