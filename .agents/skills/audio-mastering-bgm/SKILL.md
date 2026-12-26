---
name: audio-mastering-bgm
description: >-
  Panduan memakai skrip lokal `audio/master_audio.py` (FFmpeg 2-pass broadcast mastering
  & audit LUFS/TP/LRA/spektrum) dan `audio/mix_bgm.py` (synthesizer & mixer BGM ambient
  dengan sidechain ducking) tanpa GPU dan tanpa biaya (0 CCU, stdlib + FFmpeg).
---

# Skill: Audio Mastering & BGM Mixing Lokal (`audio-mastering-bgm`)

Proyek ini sudah membawa pipeline post-processing audio lokal siap pakai yang berjalan dengan Python stdlib + `C:\ffmpeg\bin\ffmpeg.exe` (tidak butuh `numpy`, tidak butuh GPU, `0 CCU`).

## 1. Preferensi Audio User (Penting)
- Untuk voice-over narasi YouTube, user lebih menyukai **suara RAW yang natural dan dinamis** (cukup normalisasi loudness `-14 LUFS` bersih) ketimbang kompresi broadcast berat (`LRA ~2 LU`).
- Perlakukan mastering dan BGM sebagai **opsi toggle** (default: RAW `-14 LUFS`, mastering OFF, BGM OFF/opsional).

## 2. Mastering & Audit Audio (`audio/master_audio.py`)
Tersedia 3 profil bawaan:
- `master_dokumenter_dinamis` *(default)* — hangat & menjaga dinamika (`LRA=10`, de-esser post-kompresor).
- `masterA_jernih_padat` — natural padat & jernih (`LRA=8`).
- `masterB_studio_tebal` — tebal dekat mic broadcast (`LRA=6`).

Gate kualitas otomatis (`evaluate_master_gates`):
- Integrated Loudness: `-15.0` s.d. `-13.0 LUFS` (target `-14.0 LUFS`)
- True Peak: `<= -1.0 dBTP` (target `-1.5 dBTP`)
- Flat factor: `0.0` (bebas clipping)

Contoh pemakaian CLI:
```powershell
python audio\master_audio.py --input output\vo_raw.wav --output output\vo_master.mp3 --profile master_dokumenter_dinamis
```
Bisa juga diimpor langsung di Python (`apply_mastering`, `measure_audio_metrics`, `measure_loudness`, `evaluate_master_gates`).

## 3. Ambient BGM & Mixing (`audio/mix_bgm.py`)
- Bed ambient siap pakai sudah tersedia di `assets/bgm_riset_ambient.wav` (loop stereo mulus 32 detik, progresi `Am9 -> Fmaj7 -> Cmaj9 -> G6`, `-14 LUFS`).
- Mixing otomatis memakai looping mulus, fade-in/fade-out, dan sidechain ducking halus saat suara narator masuk.
- Level standar yang disukai: `--bgm-db -26.0` (tipis di belakang narasi, efektif sekitar `-40 LUFS`).

Contoh pemakaian CLI:
```powershell
# Campur VO (RAW atau Master) dengan BGM -26 dB
python audio\mix_bgm.py --voice output\vo_raw_14lufs.mp3 --output output\vo_bgm26.mp3 --bgm-db -26.0

# Regenerasi bed ambient jika diperlukan
python audio\mix_bgm.py --synth-only --bgm assets\bgm_riset_ambient.wav
```
