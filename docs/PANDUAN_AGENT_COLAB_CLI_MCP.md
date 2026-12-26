# Panduan Lengkap Agent: Google Colab via CLI & MCP

Dokumen ini adalah referensi operasional tunggal untuk mengajari agent cara mengendalikan Google Colab secara penuh melalui dua jalur: **`colab` CLI** (`google-colab-cli` v0.8.1) untuk otomasi headless/terminal dan **`colab-mcp`** untuk manipulasi notebook interaktif di browser.

Seluruh flag perintah, skema tool MCP, dan pola Windows/runtime di bawah ini diambil langsung dari binary `colab.exe`, skema JSON `colab-mcp`, serta implementasi nyata di `webui/runner.py` dan benchmark `LAPORAN-ANALISIS-STARTUP.md` pada repo `beng-voice`.

---

## 1. Pilih Jalur yang Tepat: CLI vs MCP

| Aspek | `colab` CLI (`google-colab-cli`) | `colab-mcp` (MCP Server) |
| --- | --- | --- |
| **Tujuan utama** | Headless automation, training/inferensi GPU/TPU, sync file, script lokal `.py`/`.ipynb` | Edit & jalankan sel interaktif di tab browser Colab yang sedang terbuka |
| **Prasyarat sesi** | Tidak butuh browser aktif (kecuali OAuth awal & `drivemount`) | Wajib terhubung ke sesi browser Colab (`open_colab_browser_connection`) |
| **Provisioning VM & GPU/TPU** | Penuh (`CPU`, `T4`, `L4`, `G4`, `H100`, `A100`, `v5e1`, `v6e1`, `--high-mem`) | Tidak mengatur alokasi/stop VM secara langsung |
| **Transfer file** | Native (`ls`, `upload`, `download`, `rm`, `edit`) | Tidak ada tool file native (harus lewat kode Python di sel) |
| **Kontrol biaya CCU** | Ada (`usage`, `sessions`, `stop --all`) | Tidak tersedia |
| **State kernel** | Persisten antar `colab exec` dalam sesi yang sama | Persisten di kernel browser aktif |
| **Cocok untuk** | Worker GPU, batch job, pipeline CI/lokal, download output besar | Prototyping notebook, debug sel demi sel, membuat laporan `.ipynb` |

**Aturan praktis:**
- Pakai **CLI** untuk eksekusi berat, headless, upload/download file, atau saat agent harus memastikan VM mati & saldo CCU aman.
- Pakai **MCP** saat user sedang membuka notebook Colab di browser dan ingin agent menyusun, mengedit, merapikan, atau menjalankan sel langsung di notebook tersebut.

---

## 2. Bagian A — Google Colab CLI (`colab`)

### 2.1 Instalasi & Lokasi di Mesin Ini

- Binary lokal terverifikasi: `C:\Users\NOMENA\.local\bin\colab.exe` (versi `0.8.1`).
- Instalasi baru:
  ```bash
  uv tool install google-colab-cli
  # atau
  pip install google-colab-cli
  ```
- Dokumentasi bawaan CLI (bisa dibaca ulang oleh agent kapan saja):
  ```bash
  colab version
  colab skill      # mencetak SKILL.md bawaan
  colab readme     # mencetak README.md bawaan
  colab help <cmd> # bantuan lengkap per subcommand
  ```

> **Catatan dukungan OS:** README resmi mencatat Linux/macOS sebagai target utama, namun `colab.exe` berjalan baik di Windows dengan konfigurasi environment UTF-8 dan `stdin=DEVNULL` (lihat bagian [2.5 Pola Windows & Subprocess Python](#25-pola-windows--subprocess-python)).

### 2.2 Mental Model (Wajib Dipahami Sebelum Eksekusi)

1. **1 sesi = 1 kernel Jupyter hidup di VM berbayar.** `colab new` menyewa VM (mulai menagih CCU jika memakai akselerator/tier berbayar); `colab stop` melepas VM.
2. **State kernel PERSISTEN antar `colab exec` / `colab repl`.** Setiap pemanggilan terhubung ulang ke *kernel ID* yang sama, menutup WebSocket saat selesai, tetapi **tidak mematikan kernel**. Import, variabel, dan model yang sudah dimuat tetap hidup sampai `colab restart-kernel` atau `colab stop`.
3. **Working directory default adalah `/content`.** Selalu gunakan path absolut (`/content/...`) untuk operasi file dan skrip. Pada `colab ls`, argumen default-nya `content` (relatif ke root VM).
4. **Fire-and-forget.** Setiap perintah melakukan autentikasi, menjalankan satu tugas, lalu keluar.
5. **Selalu beri nama sesi eksplisit (`-s <nama>`).** Jika diabaikan, CLI membuat ID acak 6-hex dan memicu ambiguitas saat agent mengelola lebih dari satu sesi.

### 2.3 Autentikasi (Sumber Masalah #1 Agent)

Flag global `--auth {oauth2,adc}` diletakkan **sebelum** subcommand (default: `oauth2`):

```bash
colab --auth=adc sessions
colab --auth=adc new -s kerja --gpu T4
```

| Strategi | Kapan dipakai | Setup & Penyimpanan |
| --- | --- | --- |
| **`adc`** | Paling andal untuk agent/headless | Wajib re-mint dengan **4 scope lengkap** (lihat bawah) |
| **`oauth2`** (default) | Pemakaian interaktif manusia | Membuka browser consent; token disimpan di OS keyring (`keyring`). Client config default `~/.colab-cli-oauth-config.json` (atau `-c PATH`). |

Perintah ADC yang wajib dipakai jika 401/403:
```bash
gcloud auth application-default login \
  --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
```
Alasan keempat scope wajib ada: `colaboratory` & `userinfo.email` dibutuhkan backend Colab (`colab.research.google.com`, tanpa itu 401), sedangkan `openid` & `cloud-platform` diwajibkan oleh `gcloud`.

**Verifikasi cepat:**
```bash
colab sessions   # read-only, menampilkan daftar sesi aktif di server
colab whoami     # perintah debug tersembunyi: email, scopes, audience, expiry
```

> **Jangan tertukar!** `colab auth -s <nama>` hanya menyuntikkan kredensial GCP *di dalam VM* (untuk akses GCS/BigQuery dari kode notebook). Perintah itu **bukan** untuk memperbaiki 401/403 autentikasi CLI.

### 2.4 Indeks Lengkap Perintah & Flag

#### Global Options (taruh sebelum subcommand)
- `--auth {oauth2,adc}` — strategi autentikasi CLI (default: `oauth2`).
- `-c, --client-oauth-config <path>` — path OAuth client JSON (default: `~/.colab-cli-oauth-config.json`).
- `--config <path>` — path state sesi lokal (default: `~/.config/colab-cli/sessions.json`). **Sangat berguna untuk mengisolasi eksekusi paralel agent** (contoh: `--config C:\temp\agent1.json`).
- `--public-api / --no-public-api` — pakai Colab Public API dibanding legacy tunnel API (env: `COLAB_CLI_PUBLIC_API`).
- `--logtostderr` — arahkan log debug ke stderr.

#### Manajemen Sesi
| Perintah | Flag Penting | Fungsi |
| --- | --- | --- |
| `colab new` | `-s NAME`, `--gpu {T4,L4,G4,H100,A100}`, `--tpu {v5e1,v6e1}`, `--high-mem` | Alokasi VM baru. Tanpa `--gpu`/`--tpu` = CPU. |
| `colab sessions` | — | Daftar sesi aktif di server & otomatis membersihkan state lokal basi. Yatim tanpa catatan lokal tampil `[?]`. |
| `colab status` | `-s NAME` | Info hardware, machine shape, `IDLE`/`BUSY`, eksekusi terakhir. |
| `colab restart-kernel` | `-s NAME` | Reset kernel tanpa membuang VM/disk. |
| `colab stop` | `-s NAME` atau `--all` | Matikan VM dan hentikan penagihan CCU. |
| `colab url` | `-s NAME`, `--open` | Cetak/buka URL browser yang menempel ke sesi CLI yang sama (bukan VM baru). |

> **Gotcha `--gpu`:** Nilai GPU yang tidak dikenali bisa *silently fallback* ke **A100** (lalu gagal di alokasi). Respons `400` pada `colab new` berarti akun tidak punya kuota/entitlement untuk akselerator tersebut — turunkan ke `--gpu T4` atau CPU. `--high-mem` hanya berlaku untuk CPU, T4, A100, dll. (diabaikan pada L4 dan TPU).

#### Eksekusi Kode
| Perintah | Flag Penting | Fungsi |
| --- | --- | --- |
| `colab run` | `-s NAME`, `--gpu`, `--tpu`, `--high-mem`, `--keep`, `--timeout FLOAT` (default `30.0`, `0` = tanpa batas), `--env KEY=VALUE` (bisa diulang) | **Ephemeral one-shot:** `new` + `exec` + `stop` otomatis. Argumen setelah `script.py` diteruskan ke `sys.argv[1:]`. |
| `colab exec` | `-s NAME`, `-f FILE` (`.py` atau `.ipynb`), `--output-image PATH`, `--timeout FLOAT` (default `30.0`), `--env KEY=VALUE` | Jalankan kode dari stdin atau file lokal di kernel yang sama. File `.py` dibaca lokal lalu dikirim ke kernel (tidak perlu upload manual). |
| `colab repl` | `-s NAME`, `--output-image PATH` | REPL interaktif (keluar saat EOF jika di-pipe). Jangan jalankan interaktif dari agent. |
| `colab ssh` | `-s NAME`, `--proxy-mode`, `-i KEY`, `--gpu`, `--tpu`, `--high-mem`, `--rm`, `--force`, `-- CMD [ARGS]...` | Shell SSH lewat WebSocket, jembatan OpenSSH `ProxyCommand`, atau perintah shell sekali jalan (`-- CMD`). |

**Catatan penting `colab run`:**
- Exit code ikut aturan CPython (`sys.exit(0)` → 0, `sys.exit(N)` → N, uncaught exception → non-zero).
- Pemisahan stream: pesan `[colab] ...` ke **stderr**, output script ke **stdout** (aman untuk redirect `> out.txt`).
- Jika path script lokal tidak ada, CLI gagal **sebelum** menyewa VM (0 CCU terbuang).
- Mendukung shebang di Linux/macOS: `#!/usr/bin/env -S colab run --gpu T4` (tambah `--keep` jika ingin VM tidak langsung dimatikan).

**Catatan shell dari agent:**
- Untuk satu perintah shell cepat di VM saat SSH tidak tersedia, kirim baris `!` atau blok `%%bash` ke `colab exec`:
  ```python
  %%bash
  ls -la /content
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
  ```
- Hindari menaruh teks tak terpercaya ke baris `!` karena IPython mengekspansi `{expr}` dan `$name`.
- Jika memakai `colab ssh -s NAME -- CMD`, selalu taruh `--` sebelum perintah dan pisahkan argumen.
- Jika `colab ssh` gagal HTTP 429 akibat koneksi lama menggantung, tambahkan `--force`.

#### Operasi File (di `/content` dan filesystem VM)
| Perintah | Format |
| --- | --- |
| `colab ls` | `colab ls [-s NAME] [path]` (default `content`) |
| `colab upload` | `colab upload [-s NAME] <local_path> <remote_path>` |
| `colab download` | `colab download [-s NAME] <remote_path> <local_path>` |
| `colab rm` | `colab rm [-s NAME] <remote_path>` |
| `colab edit` | `colab edit [-s NAME] <remote_path>` (pakai `$EDITOR` lokal — tidak untuk agent) |

#### Otomasi, Log & Akun
| Perintah | Flag Penting | Catatan Agent |
| --- | --- | --- |
| `colab install` | `-s NAME`, `-r requirements.txt` atau `pkg1 pkg2` | Pakai `uv pip install --system` (fallback ke `pip`). |
| `colab drivemount` | `-s NAME`, `[path]` (default `/content/drive`) | **Interaktif OAuth.** Perlu manusia klik izin sekali per VM baru. |
| `colab auth` | `-s NAME` | **Interaktif.** Kredensial GCP *VM-side* (bukan auth CLI). |
| `colab log` | `-s NAME`, `-n INT`, `-t TYPE`, `-o FILE` | Export ke `.ipynb`, `.md`, `.txt`, atau `.jsonl` berdasarkan ekstensi. |
| `colab usage` | — | Cek saldo CCU (`Current balance:`) dan laju pakai (`Usage rate:`). |
| `colab pay` | — | Buka halaman langganan/kuota CCU. |
| `colab logout` | — | Hapus token OAuth2 lokal dan cache token runtime. |
| `colab update` | `[--install]` | Cek versi terbaru (dan opsi upgrade). |

### 2.5 Pola Windows & Subprocess Python

Saat agent atau skrip Python di Windows memanggil `colab.exe`, gunakan konfigurasi berikut (terbukti stabil di `webui/runner.py`):

1. **Environment wajib** agar output tidak rusak oleh ANSI/wrapping/encoding cp1252:
   ```python
   def colab_env() -> dict:
       env = os.environ.copy()
       env.update({
           "PYTHONIOENCODING": "utf-8",
           "PYTHONUTF8": "1",
           "PYTHONUNBUFFERED": "1",
           "COLUMNS": "2000",
           "NO_COLOR": "1",
           "TERM": "dumb",
       })
       return env
   ```
2. **Flag subprocess Windows:**
   - `stdin=subprocess.DEVNULL` untuk perintah non-interaktif supaya tidak hang menunggu input.
   - `encoding="utf-8", errors="replace"`.
   - `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)` supaya tidak memunculkan jendela konsol.
   - Selalu pasang `timeout` eksplisit dan kill proses jika melewati batas waktu atau dibatalkan.
3. **Redaksi token OAuth di log/disk:** Sebelum menyimpan transkrip `drivemount` ke file `.json`/`.log`, potong query string URL `https://accounts.google.com/...?...` dan `https://colab.research.google.com/...?...`.
4. **Timeout eksekusi `--timeout`:** Default `colab exec` dan `colab run` adalah **30 detik tanpa output**. Untuk training, instalasi, atau unduh bobot model yang diam >30 detik, wajib cetak progres berkala (`flush=True`) atau naikkan `--timeout` (mis. `--timeout 120` atau `--timeout 0` bila proses dipantau ketat).

### 2.6 Menangani `colab drivemount` & OAuth Sekali per VM

Fakta terverifikasi dari produksi:
- **OAuth Drive hanya terjadi sekali per VM baru.** Mengakses banyak folder berbeda (`/content/drive/MyDrive/A`, `B`, `models/`) atau memanggil ulang `drivemount` di VM yang sama **tidak** memicu OAuth ulang.
- **Alur otomatis yang aman:**
  1. Jalankan `colab drivemount -s <nama>` lewat `Popen` dengan `stdin=PIPE` dan `stdout=PIPE`.
  2. Baca baris demi baris; saat muncul URL `https://...` disertai teks `Please visit` / `Authorization`, teruskan URL ke manusia untuk diizinkan.
  3. Setelah manusia selesai memberi izin, kirim `"\n"` ke `stdin` proses.
  4. **Optimasi paralel:** Selagi menunggu manusia mengklik OAuth, agent dapat langsung meng-upload bundle proyek kecil (`colab upload`) secara paralel ke `/content` sehingga waktu upload hilang dari jalur kritis (0 detik tambahan).
  5. **Recovery timeout 120 detik:** Jika output memuat `"Credentials propagated"` dan `"mount failed"`, jangan minta OAuth ulang. Jalankan 1× script remount:
     ```python
     from google.colab import drive
     drive.mount('/content/drive', force_remount=False, timeout_ms=300000)
     ```
- Perlu diperhatikan: Jangan pernah menjalankan `colab drivemount` secara *blind* tanpa jalur untuk menangkap URL dan mengirim `Enter`.

### 2.7 Pola Lanjutan: Sesi Hangat & Worker Persisten

Untuk workload berulang (seperti inferensi audio `beng-voice` atau eksperimen iteratif), membayar cold-start ~4 menit berkali-kali sangat boros. Terapkan pola:

1. **Startup sekali, kerja berkali-kali:** Muat model ke GPU di proses worker persisten (`colab_worker.py`) yang memantau folder antrean `/content/worker_queue/pending/*.json`.
2. **Submit & tunggu di dalam VM (*in-VM wait slice*):** Alih-alih polling `colab exec` setiap 1–2 detik dari lokal, kirim 1 script singkat yang menulis job secara atomik (`.tmp` → `replace`) lalu `while True` menunggu di dalam VM maksimal 25 detik per slice (`time.sleep(0.15)`). Ini memangkas latensi RPC klien secara drastis.
3. **Catatan kompatibilitas CUDA host Colab:** Host Colab terbaru bisa sudah memakai CUDA 13 (`torch 2.14+cu130`). Library seperti `ctranslate2`/`faster-whisper` dapat gagal dengan `RuntimeError: Library libcublas.so.12 is not found or cannot be loaded`. Membuat `venv` terisolasi dengan `uv venv --python 3.12` (Jalur A) jauh lebih stabil dan bahkan lebih cepat daripada mengekstrak tarball 7 GB dari Drive FUSE.
4. **Pagar keras biaya (contoh referensi):**
   - Batas idle otomatis (mis. 15 menit / `900s`).
   - Batas keras total sesi (mis. 60 menit / `3600s` lokal, `3540s` di worker VM).
   - Tarif terukur GPU **Tesla T4** di `beng-voice`: **`~1,02–1,12 CCU/jam`**. (Waspadai *billing settlement lag* beberapa menit pasca-stop saat menghitung selisih saldo.)

### 2.8 Keselamatan Biaya & Shutdown Terverifikasi (WAJIB)

Jangan pernah mengakhiri tugas yang menyewa VM tanpa langkah ini:

```bash
colab stop --all
colab sessions
colab usage
```

Kriteria **benar-benar mati** yang harus diverifikasi dari output nyata:
- `colab sessions` memuat `"No active sessions found on server"`.
- `colab usage` cocok pola `Usage rate: 0.00/hr` (regex: `r"Usage rate:\s*0(?:\.0+)?\s*/hr"`).

Jika belum nol, ulangi jeda 15 detik lalu cek ulang (hingga beberapa percobaan).

### 2.9 Tabel Diagnosa & Recovery Cepat

| Gejala / Error | Penyebab Paling Umum | Solusi |
| --- | --- | --- |
| `401` / `403` saat `colab sessions` atau `new` | Kredensial/scope ADC kurang | Jalankan `colab whoami`, lalu re-mint ADC dengan **4 scope wajib** |
| `400` saat `colab new --gpu ...` | Akun tidak punya kuota/entitlement GPU tersebut | Turunkan ke `--gpu T4` atau hapus flag GPU (CPU) |
| `404` / `Session not found` saat `exec` | Backend memangkas VM idle/putus | Jalankan `colab sessions`, lalu buat sesi baru dengan `colab new -s <nama>` |
| Kernel macet / timeout berulang | Kode blocking/OOM/loop | `colab restart-kernel -s <nama>` (hemat VM) atau `stop` → `new` |
| `colab exec` putus setelah 30 detik diam | Melewati default `--timeout 30.0` | Naikkan `--timeout` atau cetak progres periodik (`flush=True`) |
| `colab ssh` gagal HTTP `429` | Sesi SSH mati masih terdaftar di runtime | Tambahkan `--force` pada `colab ssh` |
| `drivemount`: `Credentials propagated` + `mount failed` | Timeout FUSE awal 120 detik | Jalankan 1× `drive.mount(..., force_remount=False, timeout_ms=300000)` tanpa OAuth ulang |
| `libcublas.so.12 is not found` | Konflik CUDA 13 host Colab | Gunakan `uv venv --python 3.12` terisolasi dari `--system-site-packages` |
| Output garbled / UnicodeEncodeError di Windows | Encoding konsol bukan UTF-8 / ANSI wrapping | Pasang `colab_env()` (`PYTHONUTF8=1`, `NO_COLOR=1`, `COLUMNS=2000`, `TERM=dumb`) |

---

## 3. Bagian B — Google Colab MCP (`colab-mcp`)

Server MCP `colab-mcp` membuka 8 tool untuk berinteraksi langsung dengan notebook Colab yang sedang terbuka di browser.

### 3.1 Prasyarat & Urutan Wajib

1. **Selalu panggil `open_colab_browser_connection` lebih dulu.** Tool pengeditan & eksekusi notebook baru terbuka/aktif setelah koneksi browser berhasil (mengembalikan boolean).
2. Jika koneksi gagal (`false`), hentikan operasi MCP dan minta user memastikan halaman Google Colab terbuka/tersambung — jangan mengarang isi sel.
3. **Indeks sel bersifat 0-based dan bergeser.** Setiap `add_*_cell` atau `move_cell` menggeser indeks sel lain. Selalu rujuk **`cellId`** untuk `update_cell`, `delete_cell`, `move_cell`, dan `run_code_cell`.

### 3.2 Referensi Lengkap 8 Tool MCP

| Tool | Parameter Wajib | Parameter Opsional | Fungsi & Return |
| --- | --- | --- | --- |
| `open_colab_browser_connection` | *(tidak ada)* | — | Membuka koneksi ke sesi browser Colab dan membuka akses tool notebook. Return: `boolean`. |
| `get_cells` | *(tidak ada)* | `cellIndexStart` (`int >= 0`, default `0`), `cellIndexEnd` (`int >= start`, default sel terakhir), `includeOutputs` (`bool`, default `false`) | Mengambil rentang sel sebagai JSON (id, tipe, isi, dan opsional output eksekusi). |
| `add_code_cell` | `cellIndex` (`int >= 0`), `language` (`"python" \| "r" \| "julia"`), `code` (`string`) | — | Menyisipkan sel kode baru pada indeks tertentu & menggeser sel berikutnya. Return: ID sel baru. |
| `add_text_cell` | `cellIndex` (`int >= 0`), `content` (`string`, dukung Markdown & LaTeX) | — | Menyisipkan sel teks/markdown baru pada indeks tertentu. Return: ID sel baru. |
| `update_cell` | `cellId` (`string`), `content` (`string`) | — | Menimpa seluruh isi sel yang sudah ada. |
| `delete_cell` | `cellId` (`string`) | — | Menghapus sel berdasarkan `cellId`. |
| `move_cell` | `cellId` (`string`), `cellIndex` (`int >= 0`) | — | Memindahkan sel ke indeks baru & menggeser sel lain. |
| `run_code_cell` | `cellId` (`string`) | — | Menjalankan sel bertipe **code** berdasarkan `cellId` dan mengembalikan output eksekusinya. |

> **Catatan parameter ketat:** Semua skema tool `colab-mcp` menetapkan `additionalProperties: false`. Jangan menambahkan field ekstra yang tidak ada di tabel di atas.

### 3.3 Pola Kerja Aman Agent di `colab-mcp`

1. **Konek:** Panggil `open_colab_browser_connection`.
2. **Inspeksi dulu:** Panggil `get_cells` (awal dengan `includeOutputs: false` agar konteks hemat; aktifkan `true` hanya untuk sel yang perlu diperiksa error/hasilnya).
3. **Edit terstruktur:**
   - Tambahkan penjelasan/judul dengan `add_text_cell`.
   - Tambahkan kode dengan `add_code_cell` (selalu isi `language: "python"`, `"r"`, atau `"julia"`).
   - Untuk perbaikan kecil pada sel yang ada, pakai `update_cell` dengan `cellId` hasil `get_cells` (ingat: menimpa *seluruh* isi sel).
4. **Eksekusi & verifikasi:** Panggil `run_code_cell` dengan `cellId` sel kode. Cek output; jika gagal, perbaiki lewat `update_cell` lalu jalankan ulang.
5. **Rapikan urutan:** Gunakan `move_cell` atau `delete_cell` untuk membuang sel uji coba sementara.

### 3.4 Contoh Pemanggilan (JSON Arguments)

```json
// 1. Buka koneksi
{ "ServerName": "colab-mcp", "ToolName": "open_colab_browser_connection", "Arguments": {} }

// 2. Baca sel 0..5 beserta output
{ "ServerName": "colab-mcp", "ToolName": "get_cells", "Arguments": { "cellIndexStart": 0, "cellIndexEnd": 5, "includeOutputs": true } }

// 3. Tambah sel kode Python di akhir (mis. index 6)
{ "ServerName": "colab-mcp", "ToolName": "add_code_cell", "Arguments": { "cellIndex": 6, "language": "python", "code": "import torch\nprint(torch.cuda.is_available())" } }

// 4. Jalankan sel dengan cellId hasil respons sebelumnya
{ "ServerName": "colab-mcp", "ToolName": "run_code_cell", "Arguments": { "cellId": "<CELL_ID>" } }
```

### 3.5 Keterbatasan `colab-mcp`

- Tidak bisa memantau saldo CCU atau menghentikan VM secara otomatis.
- Tidak menyediakan tool `upload`/`download` file biner lokal secara langsung.
- Tidak mendukung provisioning runtime baru tanpa browser (`colab new --gpu ...` tetap harus lewat CLI atau UI).
- Jika tab browser Colab terputus/refresh, panggil ulang `open_colab_browser_connection` lalu `get_cells` untuk menyegarkan daftar `cellId`.

---

## 4. Checklist Eksekusi Wajib untuk Agent

- [ ] **Pilih mode:** CLI untuk headless/GPU/transfer file/biaya; MCP untuk edit & eksekusi sel di browser.
- [ ] **CLI auth:** Pastikan `colab sessions` berhasil sebelum menyewa VM. Jika 401/403, cek `colab whoami` dan re-mint ADC 4 scope.
- [ ] **Isolasi paralel:** Jika lebih dari 1 agent memakai CLI bersamaan, pakai `--config <file_state_unik.json>`.
- [ ] **Nama sesi jelas:** Selalu gunakan `-s <nama>` (atau `colab run` untuk job sekali jalan agar otomatis teardown).
- [ ] **Windows hygiene:** Selalu set `PYTHONIOENCODING=utf-8`, `PYTHONUTF8=1`, `NO_COLOR=1`, `COLUMNS=2000`, `TERM=dumb`, `stdin=DEVNULL`, dan `CREATE_NO_WINDOW`.
- [ ] **Timeout eksplisit:** Naikkan `--timeout` atau gunakan flush berkala untuk proses yang diam >30 detik.
- [ ] **Jangan hang di command interaktif:** Jangan jalankan `repl` interaktif, `ssh` tanpa `-- CMD`, `auth`, atau `edit` langsung dari agent; untuk `drivemount`, tangkap URL OAuth dan teruskan ke manusia.
- [ ] **Verifikasi matikan VM (CLI):** Selalu tutup sesi dengan `colab stop --all` lalu konfirmasi `colab sessions` → `No active sessions found on server` dan `colab usage` → `Usage rate: 0.00/hr`.
- [ ] **MCP hygiene:** Selalu panggil `open_colab_browser_connection` → `get_cells` sebelum mengedit, pakai `cellId` (bukan indeks statis), dan jangan kirim properti JSON di luar skema.
