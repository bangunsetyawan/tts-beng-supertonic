# Prompt Awal untuk Sesi Baru Antigravity (`supertonic-beng`)

Salin dan tempel prompt di bawah ini saat membuka folder `C:\Users\NOMENA\Documents\supertonic-beng` di sesi Antigravity baru:

---

```text
Baca dulu `AGENTS.md` di root proyek ini, lalu ketahui bahwa 3 skill lokal sudah tersedia di `.agents/skills/`:
1. `supertonic-voice-blending` (resep racikan suara custom L2-normalized, normalisasi angka Indonesia, Warm Mic EQ)
2. `audio-mastering-bgm` (pipeline lokal FFmpeg RAW -14 LUFS, mastering opsional, dan BGM -26 dB)
3. `colab-cli-mcp` (jika suatu saat butuh offload GPU Colab)

Model Supertonic 3 ONNX (`models/supertonic-3/`) dan 3 suara custom (`custom_dokumenter_dalam`, `custom_narator_hangat`, `custom_storyteller_tegas`) serta environment `uv` Python 3.11 sudah siap dan terverifikasi.

Tugas berikutnya yang ingin saya kerjakan:
1. [Pilih/tulis kebutuhanmu di sini, misal: "Sempurnakan racikan suara custom favorit saya ..."]
2. [Atau: "Bangun Web UI lokal minimalis (`supertonic-beng-ui.cmd`, mendukung `--host 0.0.0.0` via Tailscale) dengan fitur voice blender, normalisasi angka Bahasa Indonesia otomatis, preview cepat, render full MP3, toggle Warm Mic EQ / Mastering / BGM -26 dB."]
```
