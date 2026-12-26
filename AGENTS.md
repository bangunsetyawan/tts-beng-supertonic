# AGENTS.md — supertonic-beng

Panduan kerja, aturan produksi, dan konteks proyek yang otomatis dimuat di setiap sesi Antigravity untuk folder `C:\Users\NOMENA\Documents\supertonic-beng`.

## 1. Tujuan Proyek & Lisensi
- **Tujuan:** Studio produksi voice-over lokal **100% offline** berbahasa Indonesia (dan 30 bahasa lain) untuk konten YouTube komersial secara cepat, dengan karakter suara unik hasil racikan *voice blending* (`0 CCU`, tanpa GPU).
- **Engine:** **Supertonic 3** (`Supertone/supertonic-3`, 99M parameter, Non-Autoregressive Flow Matching ONNX, output langsung **44,1 kHz**).
- **Bahasa yang didukung:** 31 bahasa native termasuk Bahasa Indonesia (`lang="id"`), Inggris (`en`), Jepang (`ja`), Korea (`ko`), Arab (`ar`), dll., plus fallback `na`.
- **Lisensi Terverifikasi:**
  - **Python SDK (`supertonic`):** lisensi **MIT**.
  - **Bobot model ONNX:** lisensi **BigScience Open RAIL-M** (salinan resmi tersimpan di `models/supertonic-3/LICENSE`).
  - **Aturan praktis untuk YouTube komersial:** Gratis dan bebas royalti selamanya, audio *Output* milik pengguna. Wajib patuhi *Attachment A*: tidak untuk saran medis, deepfake/meniru suara orang lain tanpa izin, hoaks/fitnah, dan wajib mencantumkan keterangan jelas bahwa audio dihasilkan mesin/AI (misal 1 kalimat singkat di bagian bawah deskripsi video: *"Narasi audio dibantu teknologi sintesis suara lokal."*).
  - **Status upstream:** Repo GitHub `supertone-oss-archive/supertonic` berstatus *archived* (tidak ada pembaruan baru), tetapi seluruh file model ONNX dan paket `supertonic 1.3.1` berjalan 100% lokal permanen.

## 2. Lingkungan Lokal Terverifikasi (Windows, PowerShell 5.1)
- **CPU:** Intel Core i5-4590 (4C/4T @ 3.30 GHz, mendukung AVX2)
- **RAM:** 11.9 GB
- **GPU:** Intel HD Graphics 4600 *(inferensi berjalan 100% di CPU via ONNX Runtime — tidak butuh CUDA maupun Docker)*
- **Toolchain terpasang:**
  - `uv`: `C:\Users\NOMENA\.local\bin\uv.exe`
  - **Python 3.11.15** (via `uv`) — **WAJIB dipakai untuk `.venv` proyek ini** (`requires-python = ">=3.11,<3.15"`). **Jangan pakai default sistem Python 3.15!**
  - `ffmpeg`: `C:\ffmpeg\bin\ffmpeg.exe`
  - `git` & `node` tersedia di PATH
- **Aturan Shell Windows:** PowerShell 5.1 tidak mendukung `&&` atau `||`; gunakan `;` dan cek `$LASTEXITCODE`. Selalu jalankan skrip Python lewat `uv run` dengan `PYTHONUTF8=1`.

## 3. Model & Preset Suara Lokal (`models/supertonic-3/`)
- Load model **strictly offline** dari folder lokal:
  ```python
  from supertonic import TTS
  tts = TTS(model="supertonic-3", model_dir="models/supertonic-3", auto_download=False, intra_op_num_threads=4)
  ```
- **10 preset bawaan:** `M1–M5` (pria) dan `F1–F5` (wanita).
- **3 suara racikan unik (custom blended, sudah tersimpan di `models/supertonic-3/voice_styles/`):**
  - `custom_dokumenter_dalam` (`55% M3 + 35% M5 + 10% M1`, ritme `60% M3 + 40% M4`, `speed=0.92`) — pria berat & tenang untuk dokumenter.
  - `custom_narator_hangat` (`45% M4 + 40% M2 + 15% M3`, ritme `50% M4 + 50% M2`, `speed=0.95`) — santai & berwibawa untuk podcast/ulasan.
  - `custom_storyteller_tegas` (`50% M5 + 35% M3 + 15% M2`, ritme `70% M5 + 30% M3`, `speed=0.96`) — tegas & jernih untuk edukasi/teknis.

## 4. Aturan Produksi Bahasa Indonesia & Kualitas
- **Gunakan `total_steps=8..10`** (`step=10` direkomendasikan untuk produksi final — jauh lebih bersih tanpa kata *miss*, tetap **`~2.55x` lebih cepat dari realtime** / ~3m 51–56s per 10 menit audio di i5-4590). Hindari `total_steps <= 5` untuk rilis final.
- **Normalisasi angka/simbol Bahasa Indonesia:** `_preprocess_text` bawaan Supertonic 3 tidak mengeja angka/mata uang Indonesia. Wajib ubah sebelum sintesis: `2026` → `dua ribu dua puluh enam`, `Rp0` → `nol rupiah`, `%` → `persen`, dll.
- **Voice blending wajib row-wise L2-normalized:** Setiap baris tensor `style_ttl` `(1, 50, 256)` dan `style_dp` `(1, 8, 16)` bernorma unit `1.0`. Baca skill `.agents/skills/supertonic-voice-blending/SKILL.md` sebelum membuat preset baru.
- **Output shape SDK:** `tts.synthesize(...)` mengembalikan `(wav, dur)` dengan `wav.shape == (1, N)`. Selalu flatten ke 1D (`np.asarray(wav, dtype=np.float32).squeeze()`) sebelum diproses lebih lanjut.

## 5. Struktur Folder & Skill Proyek
- `models/supertonic-3/` — Bobot ONNX + `voice_styles/*.json` (diabaikan `.gitignore`).
- `audio/` — Pipeline post-processing lokal (`0 CCU`, FFmpeg):
  - `audio/postprocess.py` — Normalisasi RAW `-14 LUFS`, Warm Mic EQ halus, serta wrapper mastering & BGM.
  - `audio/master_audio.py` — 2-pass FFmpeg loudnorm `-14 LUFS`, 3 profil mastering, dan audit gate.
  - `audio/mix_bgm.py` — Synthesizer ambient BGM 32 detik + mixer VO+BGM sidechain ducking.
- `assets/bgm_riset_ambient.wav` — Loop stereo 32 detik `-14 LUFS` siap pakai.
- `benchmark_id.py` — Benchmark Bahasa Indonesia lokal (`M1 step=8/5`, `F1 step=8`).
- `create_custom_voices.py` — Racik embedding suara custom + render paket audisi.
- `scripts/` — Penyimpanan naskah YouTube Bahasa Indonesia.
- `output/` — Hasil render MP3 & laporan JSON (diabaikan `.gitignore`).
- `docs/PANDUAN_AGENT_COLAB_CLI_MCP.md` — Referensi Colab CLI v0.8.1 & `colab-mcp`.
- `.agents/skills/` — Skill proyek siap pakai:
  - `audio-mastering-bgm`
  - `supertonic-voice-blending`
  - `colab-cli-mcp`

## 6. Preferensi Produksi & UI Beng
- **Kualitas suara:** Default **RAW `-14 LUFS` natural** (tanpa kompresi broadcast berat). Warm Mic EQ halus, Mastering (`audio/master_audio.py`), dan BGM (`-26 dB` via `audio/mix_bgm.py`) dijadikan **opsi toggle** (default OFF).
- **Web UI lokal (jika dibangun):** HTML/CSS/JS murni super ringan + FastAPI/Uvicorn lokal + launcher `.cmd` satu-klik dengan dukungan `--host 0.0.0.0` untuk akses via Tailscale.
- **Verifikasi nyata:** Semua angka kecepatan (RTF, estimasi durasi), metrik LUFS/TP/LRA, dan status layanan wajib diverifikasi dari hasil eksekusi nyata.
