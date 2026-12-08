# Compatibility report

Status labels:

- **VERIFIED**: actually run and checked by the developer on that platform.
- **EXPECTED**: should work based on the code and libraries, but not tested.
- **UNSUPPORTED**: known not to work, or deliberately not offered.

Nothing is marked VERIFIED unless a test was run. Tests in the sandbox used offscreen Qt, which does
not exercise real window managers, drag and drop, or native dialogs.

## Platforms

| Platform | Status | Evidence / notes |
|---|---|---|
| Ubuntu 24.04.5 LTS (sandbox, offscreen Qt) | VERIFIED (headless) | Python 3.12.3, PySide6 6.12.1, Pillow 13.0.0, pypdf 6.17.0, segno 1.6.6, FFmpeg 6.1.1. 75 unit and integration tests pass. A scripted UI run covered all 20 tool pages, job submission, batch failure isolation, duplicate scan, rename and undo, recipe run, and theme switching. **Not tested**: a real desktop session, drag and drop, native file dialogs, Wayland, KDE, GNOME. |
| Windows 10 / 11 | NOT YET TESTED | Developer will run the app on Windows. Known Windows-specific code: `start.bat`, `pythonw` launch, `os.startfile`, `CREATE_NO_WINDOW` for FFmpeg calls, `%APPDATA%` / `%LOCALAPPDATA%` paths. |
| Linux Mint, Debian Stable, Fedora Workstation, Arch, EndeavourOS, openSUSE Tumbleweed | EXPECTED (not tested) | Pure Python plus PySide6 wheels. FFmpeg package names differ per distribution; see the install hints in Settings. |
| macOS | EXPECTED (not tested) | `start.sh` and `open` are used. Not part of the requested target list. |

## Features on each platform

| Feature | Status | Notes |
|---|---|---|
| Image tools (Pillow) | VERIFIED on Ubuntu headless | Convert, compress, resize, color extractor; batch with per-file errors. |
| PDF tools (pypdf) | VERIFIED on Ubuntu headless | Merge, split, compress (lossless by default), image to PDF. |
| Video / audio / GIF (FFmpeg) | VERIFIED on Ubuntu headless with FFmpeg 6.1.1 | Progress parsing and cancel are implemented; cancel itself was not exercised in the sandbox. Missing FFmpeg shows install guidance. |
| Developer tools | VERIFIED on Ubuntu headless | JSON, Base64, hashes, text diff (large input measured at well under a second for 20k lines). |
| File tools | VERIFIED on Ubuntu headless | Renamer preview/apply/undo, duplicate scan (symlinks not followed), folder size. |
| Everyday tools | VERIFIED on Ubuntu headless | QR code (PNG/SVG), unit converter (decimal vs binary data sizes). |
| Drag and drop into the window | EXPECTED / NOT TESTED | Implemented in code; not exercised with a real mouse. |
| Light/Dark follow OS | EXPECTED / NOT TESTED | Uses Qt color scheme where available; falls back to palette lightness. |
| Native folder/file dialogs | EXPECTED / NOT TESTED | Qt dialogs; behaviour depends on the desktop. |
| Ctrl+K command palette | VERIFIED headless | Search and keyboard navigation run through the dialog; real key events not exercised. |

## Known limitations

- Image Compressor and PDF Compressor shrink files in ways that depend on the input. Often the result is only slightly smaller, or no smaller at all. The app then says so and writes nothing.
- PDF Compressor is lossless unless "Recompress images" is turned on. Recompression uses pypdf and can degrade images.
- Video converter presets use libx264, libvpx-vp9, libopus and similar encoders. A minimal FFmpeg build may lack them; the app checks encoders and says which one is missing.
- Password-protected PDFs are refused; they are not unlocked.
- Packaging (portable ZIP, installer, AppImage, DEB, RPM) is **not built yet**.
