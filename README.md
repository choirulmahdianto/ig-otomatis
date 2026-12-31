# ig-otomatis: informasiserangga.com ke Instagram @informasiserangga

Tiap jam, GitHub Actions membaca feed Blogger informasiserangga.com. Untuk setiap postingan baru, ia membuat
gambar carousel 1080x1350 (sampul, isi tulisan dari subjudul, ringkasan) dan caption, lalu:

- **mode tinjau (bawaan):** membuka isu di repo ini berisi gambar dan caption. Beri label `terbitkan` pada isu
  itu untuk mengunggahnya ke Instagram. Tutup isunya kalau tidak ingin diunggah.
- **mode langsung:** langsung mengunggah. Aktifkan dengan variabel repo `IG_MODE` = `langsung`.

Postingan yang sudah ada sebelum jalan pertama dicatat sebagai "lama" dan tidak diunggah.

## Isi repo
- `.github/workflows/instagram.yml`: jadwal tiap jam, unggah lewat label isu, perbarui token tiap Senin.
- `skrip/ig_bot.py`: baca feed, siapkan antrean, unggah lewat Instagram API (Instagram Login), perbarui token.
- `skrip/kartu.py`: pembuat gambar (huruf Inter, lisensi di `fonts/`).
- `data/status.json`: postingan yang sudah dilihat dan yang sudah terbit (dibuat otomatis).
- `antrean/<id>/`: gambar, caption, dan data tiap postingan. Gambar harus di repo publik karena Instagram
  mengambilnya dari alamat publik.

## Pemasangan
1. Akun Instagram harus profesional (Kreator atau Bisnis): Setelan > Jenis akun dan alat.
2. Di Meta for Developers, buat aplikasi untuk Instagram (Instagram API dengan Instagram Login), tambahkan
   akun @informasiserangga, lalu buat token dengan izin `instagram_business_basic` dan
   `instagram_business_content_publish`. Catat token panjang (60 hari) dan Instagram user ID.
3. Di repo ini: Settings > Secrets and variables > Actions, isi rahasia `IG_TOKEN` (`IG_USER_ID` boleh dikosongkan, diambil dari token). Lalu Run workflow perintah `periksa` untuk cek token tanpa memposting.
4. Agar token diperbarui sendiri tiap Senin, isi juga rahasia `GH_PAT`: fine-grained token GitHub untuk repo
   ini saja dengan izin Secrets: Read and write. Tanpa `GH_PAT`, token habis setelah 60 hari.
5. Actions > Instagram > Run workflow (perintah `cek`) sekali untuk mencatat postingan lama.
6. Uji satu postingan: Run workflow, perintah `siapkan`, isi id postingan. Isu tinjauan akan muncul.

## Catatan
- Batas Instagram: JPEG, 100 unggahan API per 24 jam, carousel maks 10 gambar. Tautan di caption tidak bisa diklik,
  jadi caption mengarah ke tautan di bio.
- GitHub mematikan jadwal kalau repo tidak ada aktivitas 60 hari. Tiap postingan baru membuat commit, jadi
  selama situs aktif jadwal tetap jalan.
- Versi API bawaan v22.0; bisa diganti lewat variabel repo `IG_API_VERSION`.
