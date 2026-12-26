"""Standalone custom voice blender (row-wise L2-normalized) and audition pack generator for supertonic-beng."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from audio import postprocess

ROOT_DIR = Path(__file__).resolve().parent
MODEL_DIR = ROOT_DIR / "models" / "supertonic-3"
STYLES_DIR = MODEL_DIR / "voice_styles"
AUDITION_DIR = ROOT_DIR / "output" / "supertonic3_audition"

SHORT_TEXT_ID = (
    "Di tahun dua ribu dua puluh enam ini, kita bisa menghasilkan narasi dokumenter "
    "yang tenang, jernih, serta memiliki jeda pernapasan alami, seratus persen lokal "
    "di komputer sendiri dengan biaya nol rupiah."
)

FULL_DOC_TEXT_ID = (
    "Di tengah gempuran layanan berbasis awan yang serba berbayar, banyak kreator mulai "
    "mencari cara agar produksi suara tetap berjalan seratus persen lokal di komputer sendiri. "
    "Tahun dua ribu dua puluh enam ini, dengan modal prosesor kelas menengah dan biaya nol rupiah, "
    "kita bisa menghasilkan narasi dokumenter yang tenang, jernih, serta memiliki jeda pernapasan "
    "yang alami. Kuncinya sederhana: memilih model ringan dengan pelafalan Bahasa Indonesia "
    "yang tepat, tanpa harus pusing mengkloning suara dari nol."
)

CUSTOM_RECIPES = [
    {
        "name": "custom_dokumenter_dalam",
        "description": "Pria berat, tenang, agak pelan untuk dokumenter (jauh dari M1)",
        "ttl_weights": {"M3": 0.55, "M5": 0.35, "M1": 0.10},
        "dp_weights": {"M3": 0.60, "M4": 0.40},
        "speed": 0.92,
        "silence_duration": 0.40,
        "total_steps": 10,
        "out_mp3": "custom_dokumenter_dalam_step10.mp3",
    },
    {
        "name": "custom_narator_hangat",
        "description": "Pria hangat, santai, cocok untuk podcast / narasi kasual berwibawa",
        "ttl_weights": {"M4": 0.45, "M2": 0.40, "M3": 0.15},
        "dp_weights": {"M4": 0.50, "M2": 0.50},
        "speed": 0.95,
        "silence_duration": 0.35,
        "total_steps": 10,
        "out_mp3": "custom_narator_hangat_step10.mp3",
    },
    {
        "name": "custom_storyteller_tegas",
        "description": "Pria tegas, jernih, ritme bercerita stabil untuk edukasi & ulasan teknis",
        "ttl_weights": {"M5": 0.50, "M3": 0.35, "M2": 0.15},
        "dp_weights": {"M5": 0.70, "M3": 0.30},
        "speed": 0.96,
        "silence_duration": 0.35,
        "total_steps": 10,
        "out_mp3": "custom_storyteller_tegas_step10.mp3",
    },
]


def fmt_mmss(sec: float) -> str:
    s = int(round(sec))
    return f"{s // 60}m {s % 60:02d}s"


def _load_style_arrays(styles_dir: Path, name: str) -> tuple[np.ndarray, np.ndarray]:
    path = styles_dir / f"{name}.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    ttl = np.array(raw["style_ttl"]["data"], dtype=np.float32).reshape(*raw["style_ttl"]["dims"])
    dp = np.array(raw["style_dp"]["data"], dtype=np.float32).reshape(*raw["style_dp"]["dims"])
    return ttl, dp


def _blend_unit_rows(weights: dict[str, float], arrays: dict[str, np.ndarray]) -> np.ndarray:
    acc: np.ndarray | None = None
    for name, w in weights.items():
        arr = arrays[name]
        acc = (w * arr) if acc is None else (acc + w * arr)
    assert acc is not None
    norms = np.linalg.norm(acc, axis=-1, keepdims=True)
    norms = np.maximum(norms, 1e-8)
    blended = (acc / norms).astype(np.float32)
    check = np.linalg.norm(blended[0], axis=-1)
    if float(np.max(np.abs(check - 1.0))) >= 1e-5:
        raise RuntimeError(f"Unit-norm check failed: max diff {float(np.max(np.abs(check - 1.0)))}")
    return blended


def blend_voice_styles(
    styles_dir: Path,
    ttl_weights: dict[str, float],
    dp_weights: dict[str, float],
    out_path: Path,
    description: str = "",
) -> Path:
    needed = set(ttl_weights.keys()) | set(dp_weights.keys())
    ttl_map: dict[str, np.ndarray] = {}
    dp_map: dict[str, np.ndarray] = {}
    for name in needed:
        ttl_arr, dp_arr = _load_style_arrays(styles_dir, name)
        ttl_map[name] = ttl_arr
        dp_map[name] = dp_arr

    blended_ttl = _blend_unit_rows(ttl_weights, ttl_map)
    blended_dp = _blend_unit_rows(dp_weights, dp_map)

    payload = {
        "style_ttl": {
            "dims": list(blended_ttl.shape),
            "data": blended_ttl.tolist(),
            "type": "float32",
        },
        "style_dp": {
            "dims": list(blended_dp.shape),
            "data": blended_dp.tolist(),
            "type": "float32",
        },
        "metadata": {
            "description": description,
            "ttl_weights": ttl_weights,
            "dp_weights": dp_weights,
            "target_sample_rate": 44100,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    }
    out_path.write_text(json.dumps(payload), encoding="utf-8")
    return out_path


def main() -> None:
    AUDITION_DIR.mkdir(parents=True, exist_ok=True)

    print("=== Generating 3 custom blended voice styles ===")
    for recipe in CUSTOM_RECIPES:
        out_json = STYLES_DIR / f"{recipe['name']}.json"
        blend_voice_styles(
            STYLES_DIR,
            recipe["ttl_weights"],
            recipe["dp_weights"],
            out_json,
            description=recipe["description"],
        )
        print(f"  Created: models/supertonic-3/voice_styles/{out_json.name}")

    from supertonic import TTS

    t_load0 = time.perf_counter()
    tts = TTS(
        model="supertonic-3",
        model_dir=str(MODEL_DIR),
        auto_download=False,
        intra_op_num_threads=4,
    )
    load_sec = time.perf_counter() - t_load0
    print(f"\nLoaded Supertonic-3 in {load_sec:.2f}s | SR: {tts.sample_rate} Hz")
    print(f"Available styles ({len(tts.voice_style_names)}): {tts.voice_style_names}\n")

    results: list[dict] = []

    print("=== Part A: Built-in Male Presets (M2-M5, step=10, speed=0.95) ===")
    for voice in ("M2", "M3", "M4", "M5"):
        style = tts.get_voice_style(voice_name=voice)
        t0 = time.perf_counter()
        wav, _dur = tts.synthesize(
            text=SHORT_TEXT_ID,
            voice_style=style,
            total_steps=10,
            speed=0.95,
            silence_duration=0.35,
            lang="id",
        )
        render_sec = time.perf_counter() - t0
        audio = np.asarray(wav, dtype=np.float32).squeeze()
        if audio.ndim != 1 or len(audio) == 0 or not np.isfinite(audio).all():
            raise RuntimeError(f"Invalid audio for preset {voice}")
        audio_dur = len(audio) / tts.sample_rate
        if audio_dur <= 0.5:
            raise RuntimeError(f"Audio too short ({audio_dur:.2f}s) for preset {voice}")

        rtf = render_sec / audio_dur
        out_mp3 = AUDITION_DIR / f"preset_{voice}_step10.mp3"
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
            "group": "preset",
            "id": f"preset_{voice}",
            "voice": voice,
            "total_steps": 10,
            "speed": 0.95,
            "render_sec": round(render_sec, 2),
            "audio_dur_sec": round(audio_dur, 2),
            "rtf": round(rtf, 3),
            "speedup_x": round(1.0 / rtf, 2),
            "est_10min_human": fmt_mmss(rtf * 600.0),
            "file": out_mp3.name,
            "bytes": post["bytes"],
            "loudness": ld,
        }
        results.append(entry)
        print(
            f"  {voice}: Render {entry['render_sec']}s | Audio {entry['audio_dur_sec']}s | "
            f"RTF {entry['rtf']} ({entry['speedup_x']}x) | Est 10m {entry['est_10min_human']} | "
            f"LUFS {ld.get('integrated_lufs')} / TP {ld.get('true_peak_dbtp')} / LRA {ld.get('lra_lu')}"
        )

    print("\n=== Part B: Custom Authentic Voices (Full 68-word doc text, step=10) ===")
    dokumenter_audio: np.ndarray | None = None
    dokumenter_meta: dict | None = None

    for recipe in CUSTOM_RECIPES:
        voice = recipe["name"]
        style = tts.get_voice_style(voice_name=voice)
        t0 = time.perf_counter()
        wav, _dur = tts.synthesize(
            text=FULL_DOC_TEXT_ID,
            voice_style=style,
            total_steps=recipe["total_steps"],
            speed=recipe["speed"],
            silence_duration=recipe["silence_duration"],
            lang="id",
        )
        render_sec = time.perf_counter() - t0
        audio = np.asarray(wav, dtype=np.float32).squeeze()
        if audio.ndim != 1 or len(audio) == 0 or not np.isfinite(audio).all():
            raise RuntimeError(f"Invalid audio for custom {voice}")
        audio_dur = len(audio) / tts.sample_rate
        if audio_dur <= 0.5:
            raise RuntimeError(f"Audio too short ({audio_dur:.2f}s) for custom {voice}")

        rtf = render_sec / audio_dur
        out_mp3 = AUDITION_DIR / recipe["out_mp3"]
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
            "group": "custom",
            "id": voice,
            "voice": voice,
            "description": recipe["description"],
            "ttl_weights": recipe["ttl_weights"],
            "dp_weights": recipe["dp_weights"],
            "total_steps": recipe["total_steps"],
            "speed": recipe["speed"],
            "silence_duration": recipe["silence_duration"],
            "render_sec": round(render_sec, 2),
            "audio_dur_sec": round(audio_dur, 2),
            "rtf": round(rtf, 3),
            "speedup_x": round(1.0 / rtf, 2),
            "est_10min_human": fmt_mmss(rtf * 600.0),
            "file": out_mp3.name,
            "bytes": post["bytes"],
            "loudness": ld,
        }
        results.append(entry)
        print(
            f"  {voice}: Render {entry['render_sec']}s | Audio {entry['audio_dur_sec']}s | "
            f"RTF {entry['rtf']} ({entry['speedup_x']}x) | Est 10m {entry['est_10min_human']} | "
            f"LUFS {ld.get('integrated_lufs')} / TP {ld.get('true_peak_dbtp')} / LRA {ld.get('lra_lu')}"
        )

        if voice == "custom_dokumenter_dalam":
            dokumenter_audio = audio
            dokumenter_meta = entry

    assert dokumenter_audio is not None and dokumenter_meta is not None
    warm_mp3 = AUDITION_DIR / "custom_dokumenter_mic_warm_step10.mp3"
    warm_post = postprocess.apply_warm_mic_raw14lufs(dokumenter_audio, tts.sample_rate, warm_mp3)
    w_ld = warm_post["loudness"]
    warm_entry = {
        "group": "custom_eq",
        "id": "custom_dokumenter_mic_warm",
        "voice": "custom_dokumenter_dalam",
        "description": "Sama dengan custom_dokumenter_dalam + Warm Condenser Mic EQ halus (tanpa kompresi berat)",
        "eq_filter": postprocess.WARM_MIC_FILTER,
        "total_steps": dokumenter_meta["total_steps"],
        "speed": dokumenter_meta["speed"],
        "render_sec": dokumenter_meta["render_sec"],
        "audio_dur_sec": dokumenter_meta["audio_dur_sec"],
        "rtf": dokumenter_meta["rtf"],
        "speedup_x": dokumenter_meta["speedup_x"],
        "est_10min_human": dokumenter_meta["est_10min_human"],
        "file": warm_mp3.name,
        "bytes": warm_post["bytes"],
        "loudness": w_ld,
    }
    results.append(warm_entry)
    print(
        f"  custom_dokumenter_mic_warm (EQ A/B): LUFS {w_ld.get('integrated_lufs')} / "
        f"TP {w_ld.get('true_peak_dbtp')} / LRA {w_ld.get('lra_lu')} | {warm_post['bytes']} B"
    )

    report = {
        "model": "Supertone/supertonic-3",
        "sample_rate": tts.sample_rate,
        "threads": 4,
        "load_sec": round(load_sec, 2),
        "results": results,
    }
    report_path = AUDITION_DIR / "audition_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nAudition report saved: {report_path}")


if __name__ == "__main__":
    main()
