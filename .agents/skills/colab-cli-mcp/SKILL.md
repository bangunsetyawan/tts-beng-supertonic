---
name: colab-cli-mcp
description: >-
  Panduan operasional menggunakan Google Colab via `colab` CLI v0.8.1 dan `colab-mcp`
  pada mesin Windows ini (termasuk pola UTF-8, OAuth/ADC, Drive mount, dan penjagaan
  saldo CCU). Aktifkan hanya saat pekerjaan memang membutuhkan offload GPU/TPU ke Google Colab.
---

# Skill: Google Colab CLI & MCP (`colab-cli-mcp`)

Gunakan skill ini hanya jika pekerjaan memang membutuhkan komputasi GPU/TPU di Google Colab. Untuk inferensi **Supertonic 3 ONNX**, jalankan secara lokal di CPU (0 CCU, sudah ~2,5x lebih cepat dari realtime di i5-4590).

## 1. Baca Referensi Lengkap Terlebih Dahulu
Sebelum menjalankan perintah Colab apa pun, baca panduan lengkap yang sudah tersedia di proyek ini:
- `docs/PANDUAN_AGENT_COLAB_CLI_MCP.md`

## 2. Binary & Jalur
- **`colab` CLI:** `C:\Users\NOMENA\.local\bin\colab.exe` (v0.8.1) — untuk otomasi headless, provisioning VM GPU/TPU, upload/download file, dan kontrol saldo CCU.
- **`colab-mcp`:** untuk manipulasi sel interaktif di tab notebook Colab yang sedang terbuka di browser (`open_colab_browser_connection`).

## 3. Aturan Wajib Windows & Penjagaan CCU
1. **Environment UTF-8 wajib di Windows:** Setiap pemanggilan `colab` dari PowerShell/subprocess harus menyetel:
   - `PYTHONIOENCODING=utf-8`
   - `PYTHONUTF8=1`
   - `NO_COLOR=1`
   - `COLUMNS=2000`
   - `TERM=dumb`
   - Gunakan `stdin=DEVNULL` pada subprocess Python agar tidak menggantung.
2. **Nama sesi eksplisit:** Selalu gunakan `-s <nama>` pada `colab new`, `colab exec`, `colab upload`, `colab download`, dan `colab status`.
3. **OAuth Drive Mount:** Jika `colab drivemount` meminta autentikasi OAuth, **wajib tampilkan URL OAuth lengkap yang bisa diklik langsung di chat** agar user bisa login.
4. **Hemat bandwidth & storage:** Jangan mengunduh file bobot model besar (`.safetensors`, `.pt`, dll.) yang tidak diperlukan dari Google Drive ke PC lokal.
5. **Teardown & Verifikasi Wajib (Anti Bocor CCU):** Setiap selesai memakai Colab, WAJIB jalankan dan verifikasi ketiga perintah ini secara nyata:
   - `colab stop --all`
   - `colab sessions` → pastikan output menunjukkan `No active sessions found on server`
   - `colab usage` → pastikan output menunjukkan `Usage rate: 0.00/hr`
