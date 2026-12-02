# GitHub Actions PoC - GreenCloud Budget KVM Sale

Status: disiapkan 2026-12-02 08:37 WIB, BELUM dijalankan di GitHub.
Alasan: `gh` di VM Muse belum login, tidak ada repo PoC, dan Fatih belum
menyetujui push ke repository atau pembuatan schedule produksi.

## File dalam PoC ini

- `.github/workflows/greencloud-check-poc.yml`
  Trigger hanya `workflow_dispatch` (manual). Tidak ada `schedule`,
  tidak ada trigger `push`. Runner `ubuntu-latest`, timeout 10 menit.
  Langkah: checkout, setup Python 3.12, jalankan parser satu kali
  direct GET, upload `greencloud-latest.json` + `page.html` sebagai
  artifact (retention 7 hari).
- `scripts/parse_greencloud.py`
  Stdlib only. Satu direct GET, User-Agent Chrome 126, timeout 30 detik.
  Memakai regex parsing dan aturan qualifies yang sama dengan
  `check_greencloud.py` produksi. VERIFIED hanya jika semua produk
  punya availability count DAN harga tahunan. Challenge, HTTP error,
  429, atau 0 produk = FAILED. Exit 1 jika bukan VERIFIED.
- `test-output-sample.json`
  Hasil validasi lokal parser terhadap
  `sample-store-html-20261201.html` (HTML terverifikasi 2026-12-01):
  status VERIFIED, 42 produk, 42 dengan harga, 18 qualifying,
  harga hanya $25 dan $45, semua 0 Available. Parser terbukti benar;
  yang belum terbukti adalah egress GitHub runner terhadap
  Cloudflare / Imunify360 GreenCloud.

## Cara menjalankan PoC (perlu persetujuan Fatih)

1. Buat repository baru di GitHub, misalnya `greencloud-monitor-poc`
   (private boleh, public lebih mudah dibaca Heno nanti).
2. Salin isi folder ini ke root repository, commit dan push.
3. Buka repository di GitHub, tab Actions, pilih
   "GreenCloud check (PoC)", klik "Run workflow".
4. Tunggu job selesai, buka run tersebut, unduh artifact
   `greencloud-<run_id>`, periksa `greencloud-latest.json`:
   status harus VERIFIED, products_count 42, products_with_price 42.
5. Jika status FAILED dan `page.html` berisi challenge atau
   HTTP 403 Imunify360, maka egress GitHub runner juga diblokir
   dan PoC ini dinyatakan gagal. Jangan ulangi tanpa perubahan kondisi.

## Bagaimana Heno membaca JSON setiap jam (jika PoC berhasil)

Pilihan A, artifact (yang dipakai PoC ini): Heno butuh token GitHub
dengan akses `actions:read` ke repo tersebut, lalu tiap jam memanggil
GitHub API untuk daftar artifact, mengunduh zip, dan mengekstrak JSON.
Kelemahan: butuh token, artifact kedaluwarsa (di sini 7 hari), dan
Muse saat ini belum terhubung ke GitHub (`gh auth status` belum login).
Tidak direkomendasikan untuk monitoring jam-jaman.

Pilihan B, direkomendasikan jika PoC berhasil: workflow diubah agar
menulis `greencloud-latest.json` ke repository (misalnya ke
`data/greencloud-latest.json` di branch utama) setiap jalan, lalu Heno
membaca file itu tiap jam lewat URL mentah
`https://raw.githubusercontent.com/<owner>/<repo>/<branch>/data/greencloud-latest.json`
dengan HTTP GET biasa, tanpa login jika repo public. Jika repo private,
butuh token GitHub yang sama seperti pilihan A, tetapi tanpa urusan
artifact dan kedaluwarsa. Langkah commit otomatis ini BELUM dibuat dan
butuh persetujuan terpisah dari Fatih, karena mengubah repository.

Pilihan C: workflow mengirim JSON ke tempat lain yang bisa dibaca Heno
(misalnya Gist atau S3 public). Sama-sama butuh token dan persetujuan,
tidak lebih sederhana dari pilihan B.

Kesimpulan sementara: PoC ini membuktikan parser dan workflow siap,
tetapi belum membuktikan GitHub runner bisa melewati proteksi
GreenCloud, dan belum membuktikan jalur konsumsi jam-jaman sampai
pilihan B disetujui dan diuji.
