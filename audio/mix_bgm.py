"""Synthesize a warm documentary ambient BGM bed and mix with mastered VO (0 CCU, stdlib + FFmpeg)."""

from __future__ import annotations

import argparse
import array
import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import master_audio  # noqa: E402


# 4-chord documentary progression: Am9 -> Fmaj7 -> Cmaj9 -> G6 (8s each = 32s seamless loop)
CHORDS: list[dict] = [
    {
        "name": "Am9",
        "bass": 55.00 * 2.0,  # A2 (110 Hz, clean on laptop/phone speakers)
        "pad": [110.00, 164.81, 196.00, 246.94, 261.63],
        "arp": [220.00, 261.63, 329.63, 392.00, 493.88, 329.63, 261.63, 246.94],
    },
    {
        "name": "Fmaj7",
        "bass": 87.31,  # F2
        "pad": [87.31, 130.81, 164.81, 220.00, 261.63],
        "arp": [174.61, 220.00, 261.63, 329.63, 440.00, 329.63, 261.63, 220.00],
    },
    {
        "name": "Cmaj9",
        "bass": 65.41,  # C2
        "pad": [130.81, 196.00, 246.94, 293.66, 329.63],
        "arp": [196.00, 246.94, 293.66, 329.63, 392.00, 329.63, 293.66, 246.94],
    },
    {
        "name": "G6",
        "bass": 98.00,  # G2
        "pad": [98.00, 146.83, 164.81, 246.94, 293.66],
        "arp": [196.00, 246.94, 293.66, 329.63, 493.88, 329.63, 293.66, 246.94],
    },
]


def _chord_env(local_t: float, chord_dur: float, fade: float = 0.9) -> float:
    if local_t < fade:
        return 0.5 - 0.5 * math.cos(math.pi * local_t / fade)
    if local_t > chord_dur - fade:
        rem = chord_dur - local_t
        return 0.5 - 0.5 * math.cos(math.pi * max(0.0, rem) / fade)
    return 1.0


def synthesize_ambient_bed(
    dst_wav: Path,
    chord_dur: float = 8.0,
    sr: int = 24000,
    ffmpeg_bin: str | None = None,
) -> dict:
    """Synthesize a seamless 32s stereo documentary ambient bed normalized to -14 LUFS."""
    ff = ffmpeg_bin or master_audio.find_ffmpeg()
    n_chords = len(CHORDS)
    total_dur = chord_dur * n_chords
    total_samples = int(round(total_dur * sr))
    two_pi = 2.0 * math.pi
    detune = 0.35

    buf = array.array("h")
    buf_extend = buf.append

    # Pre-unpack chord data for fast inner loop
    chord_specs = [
        (c["bass"], c["pad"], c["arp"])
        for c in CHORDS
    ]

    for i in range(total_samples):
        t = i / sr
        c_idx = int(t // chord_dur) % n_chords
        local_t = t - (int(t // chord_dur) * chord_dur)
        bass_f, pad_fs, arp_fs = chord_specs[c_idx]

        # Smooth crossfade with previous chord during first 0.9s for click-free loop
        env = _chord_env(local_t, chord_dur, fade=0.9)
        lfo = 0.90 + 0.10 * math.sin(two_pi * 0.125 * t)

        # Warm felt-pad (stereo detuned pair)
        pad_l = 0.0
        pad_r = 0.0
        for idx_f, f in enumerate(pad_fs):
            df = detune if (idx_f % 2 == 0) else -detune
            ph_l = two_pi * (f + df) * t
            ph_r = two_pi * (f - df) * t
            pad_l += math.sin(ph_l) + 0.22 * math.sin(2.0 * ph_l) + 0.06 * math.sin(3.0 * ph_l)
            pad_r += math.sin(ph_r) + 0.22 * math.sin(2.0 * ph_r) + 0.06 * math.sin(3.0 * ph_r)
        pad_scale = (0.11 / len(pad_fs)) * env * lfo
        sig_l = pad_l * pad_scale
        sig_r = pad_r * pad_scale

        # Soft sub-root bass
        ph_b = two_pi * bass_f * t
        bass_val = (math.sin(ph_b) + 0.15 * math.sin(2.0 * ph_b)) * 0.11 * env
        sig_l += bass_val
        sig_r += bass_val

        # Gentle felt-piano arpeggio (1 note/sec, very soft)
        step = int(local_t) % len(arp_fs)
        dt = local_t - int(local_t)
        arp_f = arp_fs[step]
        atk = min(1.0, dt / 0.025)
        arp_env = atk * math.exp(-dt / 0.95) * env
        ph_a = two_pi * arp_f * t
        arp_val = (math.sin(ph_a) + 0.20 * math.sin(2.0 * ph_a)) * 0.055 * arp_env
        pan = 0.62 if (step % 2 == 0) else 0.38
        sig_l += arp_val * pan
        sig_r += arp_val * (1.0 - pan)

        # Soft clip clamp
        il = int(max(-32767, min(32767, sig_l * 32767.0)))
        ir = int(max(-32767, min(32767, sig_r * 32767.0)))
        buf_extend(il)
        buf_extend(ir)

    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="beng_bgm_") as td:
        raw_wav = Path(td) / "raw_bed.wav"
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(buf.tobytes())

        # Warm documentary EQ (carve voice presence 1.8-4 kHz) + gentle stereo reverb
        flt = (
            "highpass=f=45,"
            "lowpass=f=1800,"
            "equalizer=f=2400:t=q:w=1.2:g=-4,"
            "aecho=0.8:0.88:55|110:0.28|0.18"
        )
        shaped_wav = Path(td) / "shaped_bed.wav"
        master_audio.run_ffmpeg(
            ["-i", str(raw_wav), "-af", flt, "-ar", "48000", "-ac", "2", "-c:a", "pcm_f32le", str(shaped_wav)],
            ff,
        )

        # Two-pass loudnorm to -14 LUFS so 0 dB reference matches mastered VO (-14 LUFS)
        p1_err = master_audio.run_ffmpeg(
            ["-i", str(shaped_wav), "-af", "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"],
            ff,
        )
        p1 = master_audio._parse_loudnorm_json(p1_err) or {}
        in_i = master_audio._to_float_or_none(p1.get("input_i"))
        in_tp = master_audio._to_float_or_none(p1.get("input_tp"))
        in_lra = master_audio._to_float_or_none(p1.get("input_lra"))
        in_th = master_audio._to_float_or_none(p1.get("input_thresh"))
        in_off = master_audio._to_float_or_none(p1.get("target_offset"))
        if None not in (in_i, in_tp, in_lra, in_th, in_off):
            ln = (
                f"loudnorm=I=-14:TP=-1.5:LRA=7:measured_I={in_i}:measured_TP={in_tp}"
                f":measured_LRA={in_lra}:measured_thresh={in_th}:offset={in_off}:linear=true"
            )
        else:
            ln = "loudnorm=I=-14:TP=-1.5:LRA=7"

        # Trim exact 32.0s after reverb tail for seamless loop
        master_audio.run_ffmpeg(
            [
                "-i", str(shaped_wav),
                "-af", f"{ln},atrim=0:{total_dur:.3f},afade=t=in:st=0:d=0.15,afade=t=out:st={total_dur - 0.15:.3f}:d=0.15",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(dst_wav),
            ],
            ff,
        )

    loud = master_audio.measure_loudness(dst_wav, ff)
    return {
        "bgm_path": str(dst_wav),
        "bytes": dst_wav.stat().st_size,
        "duration_sec": master_audio._get_duration_sec(dst_wav, ff),
        "loudness": loud,
    }


def mix_voice_with_bgm(
    voice_path: Path,
    bgm_wav: Path,
    dst_mp3: Path,
    bgm_db: float = -26.0,
    tail_sec: float = 2.5,
    fade_in_sec: float = 2.0,
    fade_out_sec: float = 3.0,
    bitrate: str = "128k",
    ffmpeg_bin: str | None = None,
) -> dict:
    """Mix mastered VO with looped ambient BGM at bgm_db relative to VO plus gentle sidechain ducking."""
    ff = ffmpeg_bin or master_audio.find_ffmpeg()
    vo_dur = master_audio._get_duration_sec(voice_path, ff)
    if not vo_dur or vo_dur <= 0:
        raise RuntimeError(f"Tidak bisa membaca durasi VO: {voice_path}")
    total_dur = round(vo_dur + tail_sec, 3)
    fade_out_start = max(0.0, round(total_dur - fade_out_sec, 3))

    fc = (
        f"[0:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur={tail_sec:.3f}[vo];"
        f"[vo]asplit=2[vo_mix][vo_sc];"
        f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"volume={bgm_db:.2f}dB,"
        f"afade=t=in:st=0:d={fade_in_sec:.2f},"
        f"afade=t=out:st={fade_out_start:.3f}:d={fade_out_sec:.2f}[bgm_lvl];"
        f"[bgm_lvl][vo_sc]sidechaincompress=threshold=0.05:ratio=2.0:attack=40:release=350:makeup=1[bgm_duck];"
        f"[vo_mix][bgm_duck]amix=inputs=2:duration=first:normalize=0,"
        f"alimiter=limit=0.89:attack=3:release=40:level=disabled[out]"
    )

    dst_mp3.parent.mkdir(parents=True, exist_ok=True)
    master_audio.run_ffmpeg(
        [
            "-i", str(voice_path),
            "-stream_loop", "-1", "-i", str(bgm_wav),
            "-filter_complex", fc,
            "-map", "[out]",
            "-ar", "48000", "-ac", "2", "-b:a", bitrate,
            str(dst_mp3),
        ],
        ff,
    )

    metrics = master_audio.measure_audio_metrics(dst_mp3, ff)
    loudness = master_audio.measure_loudness(dst_mp3, ff)
    gates = master_audio.evaluate_master_gates(metrics, loudness)
    bgm_loud = master_audio.measure_loudness(bgm_wav, ff)
    eff_bgm_lufs = (
        round(bgm_loud["integrated_lufs"] + bgm_db, 2)
        if bgm_loud.get("integrated_lufs") is not None
        else None
    )
    return {
        "output": str(dst_mp3),
        "bytes": dst_mp3.stat().st_size,
        "duration_sec": metrics["duration_sec"],
        "bgm_gain_db": bgm_db,
        "bgm_bed_effective_lufs": eff_bgm_lufs,
        "overall": metrics["overall"],
        "loudness": loudness,
        "gates": gates,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize ambient BGM bed and mix with mastered VO")
    parser.add_argument("--voice", type=Path, help="Mastered VO WAV/MP3 input")
    parser.add_argument("--bgm", type=Path, default=BASE_DIR / "assets" / "bgm_riset_ambient.wav")
    parser.add_argument("--output", type=Path, help="Final mixed MP3 output")
    parser.add_argument("--bgm-db", type=float, default=-26.0, help="BGM level relative to -14 LUFS VO")
    parser.add_argument("--synth-only", action="store_true", help="Only synthesize/refresh BGM bed")
    args = parser.parse_args()

    res: dict = {}
    if args.synth_only or not args.bgm.exists():
        res["bgm_synth"] = synthesize_ambient_bed(args.bgm)

    if not args.synth_only:
        if not args.voice or not args.output:
            raise SystemExit("--voice and --output are required unless --synth-only is set")
        res["mix"] = mix_voice_with_bgm(args.voice, args.bgm, args.output, bgm_db=args.bgm_db)

    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
