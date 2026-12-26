---
name: supertonic-voice-blending
description: >-
  Panduan teknis meracik suara custom unik Supertonic 3 ONNX (row-wise L2-normalized
  hypersphere blending untuk style_ttl dan style_dp), normalisasi teks/angka Bahasa Indonesia,
  pengaturan total_steps/speed, serta Warm Mic EQ halus agar suara tidak pasaran seperti M1 bawaan.
---

# Skill: Supertonic 3 Voice Blending & Produksi Bahasa Indonesia (`supertonic-voice-blending`)

Gunakan skill ini saat meracik preset suara baru, menyempurnakan pelafalan Bahasa Indonesia, atau menyetel karakter audio di proyek `supertonic-beng`.

## 1. Geometri Tensor `voice_styles/*.json` (Terverifikasi)
Setiap file gaya suara di `models/supertonic-3/voice_styles/*.json` memuat 2 tensor `float32`:
- **`style_ttl`** — shape `(1, 50, 256)`, Frobenius norm `7.071` (`sqrt(50)`). Mengontrol **timbre / warna suara**.
- **`style_dp`** — shape `(1, 8, 16)`, Frobenius norm `2.828` (`sqrt(8)`). Mengontrol **ritme bicara / durasi jeda**.
- **Fakta penting:** Setiap baris (*token row*) pada kedua tensor memiliki norma unit **`L2 = 1.0`** (`axis=-1`).

### Aturan Wajib Blending
Jangan hanya merata-ratakan tensor mentah (`w1 * A + w2 * B`) tanpa normalisasi ulang, karena norma vektor akan menyusut `< 1.0` dan menurunkan ketajaman suara. Wajib lakukan **row-wise L2 re-normalization**:
```python
acc = sum(w * arr_map[name] for name, w in weights.items())
norms = np.maximum(np.linalg.norm(acc, axis=-1, keepdims=True), 1e-8)
blended = (acc / norms).astype(np.float32)
```
Karena tetap berada di *unit hypersphere* (`norm == 1.0` per baris), Supertonic 3 memuat file JSON hasilnya secara native lewat `tts.get_voice_style("custom_...")` tanpa artefak.

## 2. Peta Kemiripan Preset Pria Bawaan (`style_ttl` Cosine Similarity)
- `M1` & `M2` sangat dekat (`0.97`).
- **`M3` paling berbeda dari `M1` (`0.87`)** — bahan utama terbaik agar suara menjauh dari `M1` yang familiar.
- **`M4` & `M5`** membentuk klaster terpisah (`0.92–0.93` dari `M1`, saling dekat `0.96`).
- Timbre (`style_ttl`) dan ritme (`style_dp`) boleh dicampur dengan resep bobot berbeda.

## 3. Resep Suara Custom Terverifikasi (`create_custom_voices.py`)
1. **`custom_dokumenter_dalam`** (`speed=0.92`, `silence_duration=0.40`, `total_steps=10`, RTF `0.386` / `2.59x`):
   - `style_ttl`: `55% M3 + 35% M5 + 10% M1`
   - `style_dp`: `60% M3 + 40% M4`
2. **`custom_narator_hangat`** (`speed=0.95`, `silence_duration=0.35`, `total_steps=10`, RTF `0.391` / `2.56x`):
   - `style_ttl`: `45% M4 + 40% M2 + 15% M3`
   - `style_dp`: `50% M4 + 50% M2`
3. **`custom_storyteller_tegas`** (`speed=0.96`, `silence_duration=0.35`, `total_steps=10`, RTF `0.393` / `2.54x`):
   - `style_ttl`: `50% M5 + 35% M3 + 15% M2`
   - `style_dp`: `70% M5 + 30% M3`

## 4. Warm Condenser-Mic EQ Halus (Opsional, Tanpa Kompresor Berat)
Tersedia di `audio/postprocess.py` (`enable_warm_mic=True`):
```text
highpass=f=70,equalizer=f=135:t=q:w=1.1:g=2.0,equalizer=f=2800:t=q:w=1.8:g=-1.8,equalizer=f=8500:t=q:w=1.2:g=1.0
```
Filter ini menambah kehangatan proximity mic (`135 Hz`), mengurangi kesan datar/kaleng (`2.8 kHz`), dan memberi sedikit *air* (`8.5 kHz`) sebelum 2-pass linear RAW `-14 LUFS`.

## 5. Checklist Anti Kata *Miss* untuk Bahasa Indonesia
- **Gunakan `total_steps=10`** (atau `8–12`). Hindari `total_steps=5` untuk rilis final karena sebagian suku kata bisa agak kabur/terlewat.
- **Eja angka, tahun, mata uang, dan simbol** ke kata Bahasa Indonesia sebelum masuk `tts.synthesize(..., lang="id")`:
  - `2026` → `dua ribu dua puluh enam`
  - `Rp0` / `Rp50.000` → `nol rupiah` / `lima puluh ribu rupiah`
  - `%` → `persen`, `&` → `dan`
- **Flatten output:** `wav` dari `tts.synthesize(...)` berbentuk `(1, N)`; wajib `.squeeze()` ke 1D `float32`.
