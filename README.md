# supertonic-beng

Studio produksi voice-over **Bahasa Indonesia 100% lokal & offline** berbasis **Supertonic 3 ONNX** (`99M` parameter, `44,1 kHz`, `0 CCU`, berjalan di CPU tanpa GPU).

---

## Perintah Cepat (PowerShell 5.1)

```powershell
# 1. Sinkronisasi environment Python 3.11 (cukup sekali)
uv sync --python 3.11

# 2. Jalankan benchmark standar Bahasa Indonesia (M1 step=8/5 & F1 step=8)
$env:PYTHONUTF8 = '1'; uv run python benchmark_id.py

# 3. Racik ulang 3 suara custom unik & render 8 sampel audisi (step=10)
$env:PYTHONUTF8 = '1'; uv run python create_custom_voices.py
```

---

## Hasil Benchmark Nyata di CPU Lokal (Intel Core i5-4590, 4 Thread, RAW `-14 LUFS`)

Waktu load model Supertonic 3 lokal: **`1,01–1,12 detik`** (`44,1 kHz`).

| Engine / Suara | Setting | Render | Audio | RTF | Kecepatan | Est. 10 Menit |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| **Supertonic 3** `custom_dokumenter_dalam` | `step=10`, `speed=0.92` | 13,93 dtk | 36,12 dtk | **`0.386`** | **`2.59x`** | **3m 51s** |
| **Supertonic 3** `custom_narator_hangat` | `step=10`, `speed=0.95` | 14,96 dtk | 38,25 dtk | **`0.391`** | **`2.56x`** | **3m 55s** |
| **Supertonic 3** `custom_storyteller_tegas` | `step=10`, `speed=0.96` | 14,67 dtk | 37,34 dtk | **`0.393`** | **`2.54x`** | **3m 56s** |
| **Supertonic 3** `M1` (bawaan default) | `step=8`, `speed=1.00` | 16,11 dtk | 37,52 dtk | `0.429` | `2.33x` | 4m 18s |
| **Supertonic 3** `M1` (mode cepat) | `step=5`, `speed=1.00` | 9,06 dtk | 37,52 dtk | `0.242` | `4.14x` | 2m 25s |
| **Supertonic 3** `F1` (wanita bawaan) | `step=8`, `speed=1.00` | 4,66 dtk | 15,05 dtk | `0.310` | `3.23x` | 3m 06s |
| *Pembanding:* **Libra-TTS** `omar_documentary` | ONNX CPU 4T | 116,77 dtk | 35,02 dtk | `3.335` | `0.30x` | 33m 21s |

---

## 3 Karakter Suara Custom Unik (`models/supertonic-3/voice_styles/`)

Diracik lewat **row-wise L2-normalized hypersphere blending** sehingga terdengar otentik dan tidak pasaran seperti `M1` bawaan:

1. **`custom_dokumenter_dalam`** — Timbre `55% M3 + 35% M5 + 10% M1`, ritme `60% M3 + 40% M4`, `speed=0.92` *(pria berat & tenang untuk dokumenter; tersedia juga varian EQ mikrofon kondensor hangat `custom_dokumenter_mic_warm_step10.mp3`)*.
2. **`custom_narator_hangat`** — Timbre `45% M4 + 40% M2 + 15% M3`, ritme `50% M4 + 50% M2`, `speed=0.95` *(hangat & santai untuk podcast/ulasan)*.
3. **`custom_storyteller_tegas`** — Timbre `50% M5 + 35% M3 + 15% M2`, ritme `70% M5 + 30% M3`, `speed=0.96` *(tegas & jernih untuk edukasi/teknis)*.

---

## Ringkasan Lisensi (`models/supertonic-3/LICENSE`)
- **Kode SDK (`supertonic`):** MIT.
- **Bobot model:** **BigScience Open RAIL-M** — gratis, bebas royalti, dan boleh dipakai untuk monetisasi YouTube. Audio *Output* milik pengguna.
- **Kewajiban utama (*Attachment A*):** tidak dipakai untuk saran medis, deepfake tanpa izin, hoaks/fitnah, serta mencantumkan keterangan jelas bahwa audio dihasilkan mesin/AI (contoh 1 baris di bawah deskripsi video: *"Narasi audio dibantu teknologi sintesis suara lokal."*).
