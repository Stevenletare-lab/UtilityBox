# 🧰 UtilityBox (English)

Your Everyday Desktop Toolkit. 20 small, useful tools in one local desktop app. Runs on your own computer, no account, no cloud, no telemetry.

> Status: **Phase 1–5 implemented** (foundation, all 20 tools, Task Center, history, output manager, search, Smart Drop Zone, workflow recipes). Packaging (installer, portable ZIP, AppImage, DEB, RPM) is **not built yet**. Windows testing is pending. See `docs/COMPATIBILITY.md`.

## ✨ Features
- 🖼️ **Image (4):** Image Converter, Image Compressor, Image Resizer, Color Extractor
- 📄 **Documents (4):** PDF Merger, PDF Splitter, PDF Compressor, Image to PDF
- 🎬 **Media (3):** Video Converter, Audio Converter, Video to GIF (FFmpeg)
- 🛠️ **Developer (4):** JSON Formatter & Validator, Base64 Encoder/Decoder, Hash Generator, Text Diff
- 🗂️ **Files (3):** Batch Renamer (preview, conflict check, undo), Duplicate File Finder (never deletes), Folder Size Analyzer
- 📱 **Everyday (2):** QR Code Generator (PNG/SVG), Unit Converter (decimal vs binary data sizes)
- ⚡ **App-wide:** Ctrl+K search, favorites and recent tools, Smart Drop Zone, Task Center with progress and cancel, local history, workflow recipes, Light/Dark theme
- 🔒 **Local only:** no account, no telemetry, files are never uploaded, originals are never overwritten

## 🛠️ Requirements
- Python 3.10+ (3.11 or 3.12 recommended)
- FFmpeg (only for the Video, Audio and GIF tools). Detected automatically, or set the path in Settings. UtilityBox never downloads it for you.
- Windows 10/11, or Linux (see `docs/COMPATIBILITY.md` for what has been tested)

## 🚀 Launch
- **Windows:** double-click `start.bat`
- **Linux / macOS:** `chmod +x start.sh` once, then `./start.sh`

The launcher creates a virtual environment in `.venv`, installs the requirements, and opens the app.

Developer run without the launcher:
```
python -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt     # Windows: .venv\Scripts\python
.venv/bin/python -m app.main
.venv/bin/python -m pytest                                  # run the test suite
```

## 🧪 Tests
75 automated tests cover each tool, invalid input, unsupported files, file-name conflicts, atomic output, cancellation, batch failures, history privacy, settings persistence and workflows. Tests use temporary folders only.

## 📦 Packaging
Not yet available. Planned: Windows portable ZIP and installer, Linux AppImage, DEB and RPM. Build steps will be documented in `packaging/` once they exist.

## 🩺 Troubleshooting
- **"FFmpeg was not found"**: install FFmpeg (the message shows the command for your system), restart, or set the path in Settings.
- **Logs**: `utilitybox.log` in the data folder. The log records errors, never file contents.
- **Where is my output?** Settings → Output folder. The default is `Documents/UtilityBox`.

## ⚠️ Known limitations
- PDF compression is lossless by default and often gives little or no gain. Lossy image recompression is opt-in.
- Password-protected PDFs are not unlocked.
- Packaging and Windows validation are pending.

## 📜 License
MIT License. See `LICENSE`.

---

# 🧰 UtilityBox (Indonesia)

Toolkit harian untuk desktop. 20 tool kecil yang berguna dalam satu aplikasi lokal. Berjalan di komputer Anda sendiri, tanpa akun, tanpa cloud, tanpa telemetri.

> Status: **Phase 1–5 sudah dibuat** (fondasi, 20 tool, Task Center, riwayat, output manager, pencarian, Smart Drop Zone, workflow recipe). Paket distribusi (installer, portable ZIP, AppImage, DEB, RPM) **belum dibuat**. Pengujian Windows masih menunggu. Lihat `docs/COMPATIBILITY.md`.

## ✨ Fitur
- 🖼️ **Gambar (4):** Image Converter, Image Compressor, Image Resizer, Color Extractor
- 📄 **Dokumen (4):** PDF Merger, PDF Splitter, PDF Compressor, Image to PDF
- 🎬 **Media (3):** Video Converter, Audio Converter, Video to GIF (FFmpeg)
- 🛠️ **Developer (4):** JSON Formatter & Validator, Base64 Encoder/Decoder, Hash Generator, Text Diff
- 🗂️ **File (3):** Batch Renamer (preview, cek konflik, undo), Duplicate File Finder (tidak pernah menghapus), Folder Size Analyzer
- 📱 **Harian (2):** QR Code Generator (PNG/SVG), Unit Converter (membedakan KB desimal dan KiB biner)
- ⚡ **Seluruh aplikasi:** Ctrl+K untuk mencari, favorit dan tool terakhir, Smart Drop Zone, Task Center dengan progres dan batal, riwayat lokal, workflow recipe, tema Light/Dark
- 🔒 **Lokal saja:** tanpa akun, tanpa telemetri, file tidak pernah diunggah, file asli tidak pernah ditimpa

## 🛠️ Persyaratan
- Python 3.10+ (disarankan 3.11 atau 3.12)
- FFmpeg (hanya untuk tool Video, Audio, dan GIF). Dideteksi otomatis, atau atur lokasinya di Settings. UtilityBox tidak mengunduh FFmpeg untuk Anda.
- Windows 10/11, atau Linux (lihat `docs/COMPATIBILITY.md` untuk yang sudah diuji)

## 🚀 Cara Menjalankan
- **Windows:** klik dua kali `start.bat`
- **Linux / macOS:** `chmod +x start.sh` sekali, lalu `./start.sh`

Launcher akan membuat virtual environment di `.venv`, memasang dependensi, lalu membuka aplikasi.

Menjalankan untuk pengembangan tanpa launcher:
```
python -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt     # Windows: .venv\Scripts\python
.venv/bin/python -m app.main
.venv/bin/python -m pytest                                  # menjalankan test
```

## 🧪 Test
75 test otomatis mencakup setiap tool, input tidak valid, file tidak didukung, konflik nama file, output atomik, pembatalan, kegagalan batch, privasi riwayat, penyimpanan pengaturan, dan alur kerja. Test hanya memakai folder sementara.

## 📦 Paket Distribusi
Belum tersedia. Rencana: Windows portable ZIP dan installer, Linux AppImage, DEB, dan RPM. Langkah build akan didokumentasikan di `packaging/` setelah dibuat.

## 🩺 Pemecahan Masalah
- **"FFmpeg was not found"**: pasang FFmpeg (pesan akan menampilkan perintah untuk sistem Anda), lalu restart, atau atur lokasinya di Settings.
- **Log**: `utilitybox.log` di folder data. Log hanya mencatat error, tidak pernah isi file.
- **Di mana hasil saya?** Settings → Output folder. Default-nya `Documents/UtilityBox`.

## ⚠️ Keterbatasan Diketahui
- Kompresi PDF secara default tanpa kehilangan kualitas, dan sering hanya sedikit mengecil. Kompresi gambar yang menurunkan kualitas harus diaktifkan sendiri.
- PDF yang diberi password tidak dibuka.
- Paket distribusi dan validasi Windows masih menunggu.

## 📜 Lisensi
MIT License. Lihat `LICENSE`.
