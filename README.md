# BLTrace (Budi Luhur Trace) — Functional Prototype

> **“Lost. Traced. Returned.”**

Platform website laporan barang hilang dan temuan kampus Universitas Budi Luhur, dibuat dengan HTML/CSS/JavaScript, Python Flask, SQLite, Flask-SQLAlchemy, Flask-Login, dan Flask-WTF (CSRF protection).

## Fitur yang bisa didemonstrasikan
- Registrasi, login, logout, profil mahasiswa (nama, NIM, fakultas, program studi).
- Dropdown program studi dinamis berdasarkan fakultas dan validasi kombinasi fakultas/program studi di backend.
- CRUD laporan kehilangan dan barang temuan.
- Upload foto laporan JPG/JPEG/PNG/WEBP hingga 5 MB, preview sebelum dikirim, thumbnail di daftar, foto detail, dan foto di panel admin.
- Foto opsional; edit laporan tanpa memilih foto baru akan mempertahankan foto lama.
- Pencarian teks dan filter jenis/kategori/status.
- Rekomendasi kecocokan sederhana berdasarkan kategori, warna, dan lokasi.
- Klaim barang dengan bukti kepemilikan yang hanya dapat dilihat admin.
- Dashboard admin untuk memeriksa akun mahasiswa, memverifikasi/menolak verifikasi, menyetujui/menolak klaim, dan mencatat barang dikembalikan.
- Password hashing, session login, kontrol akses, validasi form, CSRF protection, dan halaman error 403/404.
- Data demo otomatis dibuat ketika aplikasi pertama kali dijalankan.

## Cara menjalankan di Windows (PowerShell)
Buka terminal di folder `CampusLost`, lalu jalankan:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Jika PowerShell memblokir aktivasi, jalankan langsung executable virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

## Cara menjalankan di Linux / WSL Ubuntu
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Buka `http://127.0.0.1:5000` di browser. Database lokal dibuat otomatis di `instance/campuslost.db`.

## Akun demo
**Admin**
- Email: `admin@campuslost.test`
- Password: `AdminDemo123!`

**Mahasiswa**
- Email: `mahasiswa@campuslost.test`
- Password: `DemoMahasiswa123!`
**Abie**
- Email: 'abi@gmail.com'
- Passwors: 'Alakhtar012345'

Semua akun/laporan bawaan adalah data simulasi. Setelah demo, hapus database `instance/campuslost.db` jika ingin mengulang kondisi awal.

## Skenario demo yang disarankan
1. Login sebagai mahasiswa demo dan buka laporan barang temuan.
2. Logout, lalu daftar akun mahasiswa kedua dengan data fiktif.
3. Buka laporan barang temuan dan ajukan klaim dengan menjelaskan ciri khusus.
4. Login sebagai admin, buka Dashboard Admin, lalu periksa bukti dan ciri rahasia.
5. Setujui klaim, kemudian catat barang sudah dikembalikan.
6. Kembali ke beranda dan tunjukkan status barang berubah.

## Pengujian fitur baru

1. Daftar akun baru, pilih satu fakultas lalu periksa daftar program studi yang berubah. Ubah fakultas dan pastikan pilihan program studi direset.
2. Coba kirim kombinasi fakultas/program studi yang tidak cocok melalui request yang dimodifikasi; backend harus menolak.
3. Login sebagai mahasiswa, buat laporan kehilangan atau temuan, pilih foto JPG/PNG/WEBP maksimal 5 MB, lalu pastikan preview tampil sebelum submit.
4. Periksa thumbnail di beranda dan foto besar di detail. Edit laporan tanpa memilih foto baru untuk memastikan foto lama tetap ada.
5. Coba file teks yang hanya diganti ekstensi menjadi `.jpg`, file format tidak diizinkan, dan foto di atas 5 MB; aplikasi harus menolak upload.
6. Jalankan pengujian otomatis dari root project dengan `python -m pytest -q` jika pytest sudah terpasang.

Foto disimpan di `app/static/uploads/items/`, sedangkan database menyimpan nama file acak pada `report.image_filename`. Saat aplikasi dimulai, migrasi ringan menambahkan kolom nullable `image_filename` dan `storage_location` pada tabel laporan serta `verification_status` pada tabel pengguna jika belum ada. Migrasi tidak menghapus atau membuat ulang database. Status `verified` lama dipertahankan saat migrasi.

## Batasan prototype
- Menu verifikasi admin hanya mengubah status internal prototype; belum terhubung dengan sistem identitas/email resmi kampus dan bukan bukti verifikasi kampus sungguhan. Penolakan tidak menghapus akun.
- Matching masih berbasis aturan sederhana, bukan AI.
- Tidak untuk deployment publik apa adanya. Sebelum digunakan sungguhan, atur `SECRET_KEY` yang kuat, HTTPS, rate limiting, kebijakan privasi, backup, validasi verifikasi mahasiswa, audit log, dan prosedur pengelolaan data.
- Akun admin demo dan secret key bawaan hanya untuk lokal/presentasi. Jangan gunakan kredensial tersebut di server publik.


## CampusLost Direct dan tampilan mobile

- Inbox dan percakapan privat dua arah tersedia melalui menu **Pesan**.
- Dari detail laporan, pengguna login dapat memilih **Chat Pelapor**. Percakapan dikaitkan dengan laporan tersebut.
- Pesan baru diperbarui otomatis setiap 3 detik tanpa reload halaman penuh.
- Pada layar kecil, aplikasi menggunakan navigasi bawah dan layout chat yang lebih menyerupai aplikasi mobile. Manifest PWA tersedia di `/static/manifest.webmanifest`; ini adalah web app bergaya aplikasi, bukan paket native iOS/App Store.
- Riwayat chat disimpan dalam tabel `conversation` dan `message`. Tabel baru dibuat aman oleh `db.create_all()` tanpa menghapus tabel lama.

### Uji fitur pesan
1. Login dengan dua akun mahasiswa berbeda.
2. Akun pertama membuat atau membuka laporan. Akun kedua membuka detail laporan dan menekan **Chat Pelapor**.
3. Kirim pesan dari kedua akun; pesan baru muncul otomatis setelah polling.
4. Pastikan akun ketiga yang bukan peserta percakapan tidak dapat membuka URL chat atau endpoint pembaruan.
5. Uji tampilan pada viewport mobile.


## Catatan pembaruan

### Upload foto laporan
- Form laporan menggunakan `multipart/form-data`.
- Foto opsional menerima JPG/JPEG, PNG, dan WEBP dengan batas 5 MB.
- Nama file disimpan menggunakan UUID agar nama asli file tidak dipakai sebagai path.
- Untuk pengembangan lokal, foto disimpan pada `app/static/uploads/items/`.
- Pada deployment serverless seperti Vercel, filesystem aplikasi tidak bersifat persisten. Agar foto tetap tersedia setelah deployment/restart, gunakan object storage (misalnya layanan penyimpanan berkas eksternal) dan konfigurasi kredensialnya melalui environment variables. Perubahan ini belum menghubungkan provider cloud karena kredensial penyimpanan tidak disertakan.

### Otorisasi
- Navigasi admin dipisahkan dari navigasi mahasiswa.
- Admin diarahkan ke dashboard, pengelolaan laporan, verifikasi akun, dan pesan.
- Pembuatan laporan dan pengajuan klaim dibatasi untuk akun mahasiswa yang sudah terverifikasi.
- Pemeriksaan role tetap dilakukan di sisi server, bukan hanya menyembunyikan menu.

### Zona waktu
- Timestamp sistem seperti `created_at`, `last_message_at`, dan waktu pesan disimpan sebagai UTC (naive UTC mengikuti skema database yang sudah ada).
- Saat ditampilkan, timestamp tersebut dikonversi ke `Asia/Jakarta` (WIB).
- `occurred_at` berasal dari input `datetime-local` pengguna, sehingga diperlakukan sebagai waktu lokal yang dimasukkan pengguna, bukan dikonversi ulang dari UTC.
