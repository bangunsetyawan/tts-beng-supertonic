"""Standalone local FFmpeg audio post-processing (RAW -14 LUFS, Warm Mic EQ, Mastering, BGM) for supertonic-beng."""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from . import master_audio, mix_bgm

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
DEFAULT_BGM_WAV = ASSETS_DIR / "bgm_riset_ambient.wav"

WARM_MIC_FILTER = (
    "highpass=f=70,"
    "equalizer=f=135:t=q:w=1.1:g=2.0,"
    "equalizer=f=2800:t=q:w=1.8:g=-1.8,"
    "equalizer=f=8500:t=q:w=1.2:g=1.0"
)


def normalize_raw_14lufs(
    src_wav: Path,
    dst_path: Path,
    bitrate: str = "192k",
    ffmpeg_bin: str | None = None,
) -> dict:
    """Clean 2-pass linear -14 LUFS normalization preserving natural voice dynamics (no heavy compression)."""
    ff = ffmpeg_bin or master_audio.find_ffmpeg()
    tgt_i, tgt_tp, tgt_lra = -14.0, -1.5, 14.0

    p1_err = master_audio.run_ffmpeg(
        [
            "-i", str(src_wav),
            "-af", f"loudnorm=I={tgt_i}:TP={tgt_tp}:LRA={tgt_lra}:print_format=json",
            "-f", "null", "-",
        ],
        ff,
    )
    p1 = master_audio._parse_loudnorm_json(p1_err) or {}
    in_i = master_audio._to_float_or_none(p1.get("input_i"))
    in_tp = master_audio._to_float_or_none(p1.get("input_tp"))
    in_lra = master_audio._to_float_or_none(p1.get("input_lra"))
    in_th = master_audio._to_float_or_none(p1.get("input_thresh"))
    in_off = master_audio._to_float_or_none(p1.get("target_offset"))

    two_pass_used = False
    if None not in (in_i, in_tp, in_lra, in_th, in_off):
        ln_flt = (
            f"loudnorm=I={tgt_i}:TP={tgt_tp}:LRA={tgt_lra}"
            f":measured_I={in_i}:measured_TP={in_tp}:measured_LRA={in_lra}"
            f":measured_thresh={in_th}:offset={in_off}:linear=true:print_format=summary"
        )
        two_pass_used = True
    else:
        ln_flt = f"loudnorm=I={tgt_i}:TP={tgt_tp}:LRA={tgt_lra}"

    def _run_encode(flt: str) -> None:
        args = ["-i", str(src_wav), "-af", flt, "-ar", "48000", "-ac", "1"]
        if dst_path.suffix.lower() == ".mp3":
            args.extend(["-b:a", bitrate])
        else:
            args.extend(["-c:a", "pcm_f32le"])
        args.append(str(dst_path))
        master_audio.run_ffmpeg(args, ff)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _run_encode(ln_flt)
    except RuntimeError:
        if not two_pass_used:
            raise
        two_pass_used = False
        _run_encode(f"loudnorm=I={tgt_i}:TP={tgt_tp}:LRA={tgt_lra}")

    return {"two_pass_used": two_pass_used}


def postprocess_audio(
    audio: np.ndarray,
    sample_rate: int,
    dst_mp3: Path,
    enable_warm_mic: bool = False,
    enable_mastering: bool = False,
    mastering_profile: str = "master_dokumenter_dinamis",
    enable_bgm: bool = False,
    bgm_db: float = -26.0,
    bgm_wav: Path = DEFAULT_BGM_WAV,
    bitrate: str = "192k",
    measure_final: bool = True,
) -> dict:
    """Export synthesized audio to final MP3 using local FFmpeg pipeline (0 CCU)."""
    ff = master_audio.find_ffmpeg()
    dst_mp3.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="supertonic_post_") as td:
        tdir = Path(td)
        raw_wav = tdir / "raw_tts.wav"
        clipped = np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0)
        sf.write(str(raw_wav), clipped, sample_rate, subtype="PCM_16")

        work_wav = raw_wav
        mode_parts: list[str] = []

        if enable_warm_mic:
            eq_wav = tdir / "warm_eq.wav"
            master_audio.run_ffmpeg(
                ["-i", str(work_wav), "-af", WARM_MIC_FILTER, "-c:a", "pcm_f32le", str(eq_wav)],
                ff,
            )
            work_wav = eq_wav
            mode_parts.append("Warm Mic EQ")

        if enable_bgm:
            if not bgm_wav.exists():
                raise FileNotFoundError(f"Asset BGM tidak ditemukan: {bgm_wav}")
            vo_stage = tdir / "vo_prepared.wav"
        else:
            vo_stage = dst_mp3

        if enable_mastering:
            profile = (
                mastering_profile
                if mastering_profile in master_audio.MASTERING_PROFILES
                else "master_dokumenter_dinamis"
            )
            master_audio.apply_mastering(work_wav, vo_stage, profile, ffmpeg_bin=ff)
            mode_parts.append(f"Mastering ({profile})")
        else:
            normalize_raw_14lufs(work_wav, vo_stage, bitrate=bitrate, ffmpeg_bin=ff)
            mode_parts.append("RAW -14 LUFS Natural")

        if enable_bgm:
            mix_bgm.mix_voice_with_bgm(
                vo_stage,
                bgm_wav,
                dst_mp3,
                bgm_db=float(bgm_db),
                bitrate=bitrate,
                ffmpeg_bin=ff,
            )
            mode_parts.append(f"BGM ({bgm_db:.0f} dB)")

    loudness = master_audio.measure_loudness(dst_mp3, ff) if measure_final else {}
    dur_sec = master_audio._get_duration_sec(dst_mp3, ff)
    return {
        "output_path": str(dst_mp3),
        "bytes": dst_mp3.stat().st_size,
        "duration_sec": dur_sec,
        "mode_label": " + ".join(mode_parts),
        "loudness": loudness,
    }


def apply_warm_mic_raw14lufs(
    audio: np.ndarray,
    sample_rate: int,
    dst_mp3: Path,
    bitrate: str = "192k",
) -> dict:
    """Convenience wrapper: subtle Warm Condenser-Mic EQ + RAW -14 LUFS natural."""
    return postprocess_audio(
        audio,
        sample_rate,
        dst_mp3,
        enable_warm_mic=True,
        enable_mastering=False,
        enable_bgm=False,
        bitrate=bitrate,
        measure_final=True,
    )
