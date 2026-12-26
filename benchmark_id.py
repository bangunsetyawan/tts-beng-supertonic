"""Standalone Bahasa Indonesia CPU benchmark for Supertone/supertonic-3 ONNX."""

from __future__ import annotations

import json
import platform
import time
from pathlib import Path

import numpy as np

from audio import postprocess

ROOT_DIR = Path(__file__).resolve().parent
MODEL_DIR = ROOT_DIR / "models" / "supertonic-3"
OUT_DIR = ROOT_DIR / "output"

DOC_TEXT_ID = (
    "Di tengah gempuran layanan berbasis awan yang serba berbayar, banyak kreator mulai "
    "mencari cara agar produksi suara tetap berjalan seratus persen lokal di komputer sendiri. "
    "Tahun 2026 ini, dengan modal prosesor kelas menengah dan biaya Rp0, kita bisa "
    "menghasilkan narasi dokumenter yang tenang, jernih, serta memiliki jeda pernapasan "
    "yang alami. Kuncinya sederhana: memilih model ringan dengan pelafalan Bahasa Indonesia "
    "yang tepat, tanpa harus pusing mengkloning suara dari nol."
)

CALM_TEXT_ID = (
    "Selamat datang di studio produksi suara lokal. Mulai hari ini, Anda dapat membuat "
    "narasi Bahasa Indonesia untuk konten YouTube tanpa biaya langganan, dengan intonasi "
    "yang tenang dan pelafalan yang bersih."
)

SAMPLES = [
    {
        "id": "M1_doc_step8",
        "voice": "M1",
        "total_steps": 8,
        "speed": 1.0,
        "silence_duration": 0.3,
        "lang": "id",
        "text": DOC_TEXT_ID,
        "out_mp3": "supertonic3_id_M1_step8_raw14lufs.mp3",
    },
    {
        "id": "F1_calm_step8",
        "voice": "F1",
        "total_steps": 8,
        "speed": 1.0,
        "silence_duration": 0.3,
        "lang": "id",
        "text": CALM_TEXT_ID,
        "out_mp3": "supertonic3_id_F1_step8_raw14lufs.mp3",
    },
    {
        "id": "M1_doc_step5",
        "voice": "M1",
        "total_steps": 5,
        "speed": 1.0,
        "silence_duration": 0.3,
        "lang": "id",
        "text": DOC_TEXT_ID,
        "out_mp3": "supertonic3_id_M1_step5_raw14lufs.mp3",
    },
]


def fmt_mmss(sec: float) -> str:
    s = int(round(sec))
    return f"{s // 60}m {s % 60:02d}s"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    from supertonic import TTS

    print(f"CPU: {platform.processor()} | Python: {platform.python_version()}")
    t_load0 = time.perf_counter()
    tts = TTS(
        model="supertonic-3",
        model_dir=str(MODEL_DIR),
        auto_download=False,
        intra_op_num_threads=4,
    )
    load_sec = time.perf_counter() - t_load0

    print(f"Model loaded (supertonic-3 ONNX) dalam {load_sec:.2f}s | SR: {tts.sample_rate} Hz")
    print(f"Voices: {tts.voice_style_names}\n")

    style_cache = {}
    results: list[dict] = []

    for sample in SAMPLES:
        voice = sample["voice"]
        if voice not in style_cache:
            style_cache[voice] = tts.get_voice_style(voice_name=voice)
        style = style_cache[voice]

        print(
            f"=== Sample: {sample['id']} "
            f"(voice={voice}, steps={sample['total_steps']}, speed={sample['speed']}, lang={sample['lang']}) ==="
        )
        t0 = time.perf_counter()
        wav, _dur = tts.synthesize(
            text=sample["text"],
            voice_style=style,
            total_steps=sample["total_steps"],
            speed=sample["speed"],
            silence_duration=sample["silence_duration"],
            lang=sample["lang"],
        )
        render_sec = time.perf_counter() - t0

        audio = np.asarray(wav, dtype=np.float32).squeeze()
        if audio.ndim != 1 or len(audio) == 0:
            raise RuntimeError(f"Unexpected audio shape {audio.shape} for {sample['id']}")
        if not np.isfinite(audio).all():
            raise RuntimeError(f"Non-finite samples detected for {sample['id']}")

        audio_dur = len(audio) / tts.sample_rate
        if audio_dur <= 0.5:
            raise RuntimeError(f"Audio too short ({audio_dur:.2f}s) for {sample['id']}")

        rtf = render_sec / audio_dur
        speedup = 1.0 / rtf if rtf > 0 else 0.0
        est_5m = rtf * 300.0
        est_10m = rtf * 600.0

        out_mp3 = OUT_DIR / sample["out_mp3"]
        post = postprocess.postprocess_audio(
            audio,
            tts.sample_rate,
            out_mp3,
            enable_warm_mic=False,
            enable_mastering=False,
            enable_bgm=False,
            measure_final=True,
        )
        ld = post["loudness"]
        entry = {
            "id": sample["id"],
            "voice": voice,
            "total_steps": sample["total_steps"],
            "speed": sample["speed"],
            "lang": sample["lang"],
            "words": len(sample["text"].split()),
            "render_sec": round(render_sec, 2),
            "audio_dur_sec": round(audio_dur, 2),
            "rtf": round(rtf, 3),
            "speedup_x": round(speedup, 2),
            "est_5min_sec": round(est_5m, 1),
            "est_5min_human": fmt_mmss(est_5m),
            "est_10min_sec": round(est_10m, 1),
            "est_10min_human": fmt_mmss(est_10m),
            "sample_mp3": out_mp3.name,
            "bytes": post["bytes"],
            "loudness": ld,
        }
        results.append(entry)
        print(
            f"  Render: {entry['render_sec']}s | Audio: {entry['audio_dur_sec']}s | "
            f"RTF: {entry['rtf']} ({entry['speedup_x']}x realtime) | "
            f"Est 5m: {entry['est_5min_human']} | Est 10m: {entry['est_10min_human']} | "
            f"LUFS: {ld.get('integrated_lufs')} / TP: {ld.get('true_peak_dbtp')} dBTP / LRA: {ld.get('lra_lu')} LU"
        )
        print(f"  Saved: output/{out_mp3.name} ({post['bytes']} B)\n")

    report = {
        "model": "Supertone/supertonic-3",
        "license": "OpenRAIL-M (weights) / MIT (SDK)",
        "backend": "onnxruntime-cpu",
        "sample_rate": tts.sample_rate,
        "threads": 4,
        "load_sec": round(load_sec, 2),
        "voices": tts.voice_style_names,
        "results": results,
    }
    report_path = OUT_DIR / "supertonic3_id_benchmark.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Report saved: {report_path}")


if __name__ == "__main__":
    main()
