"""Polyphonic transcription via Spotify's basic-pitch model (Apache-2.0).

Runs the bundled ONNX network; falls back cleanly if basic-pitch isn't
installed so the monophonic pYIN engine can take over.
"""
import logging
import warnings

import numpy as np
import librosa

from .model import TabNote

# basic-pitch logs noisy backend warnings on import; keep our CLI clean.
logging.getLogger().addFilter(
    lambda r: "reinstall basic-pitch" not in r.getMessage())

try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from basic_pitch.inference import predict as _bp_predict
    HAVE_BASIC_PITCH = True
except Exception:  # pragma: no cover - optional dependency
    HAVE_BASIC_PITCH = False


def analyze_poly(path: str, tuning_hint_min_midi: int = 38,
                 sensitivity: float = 0.35):
    """Full-polyphony analysis. Returns (notes, tempo, first_beat, duration)."""
    if not HAVE_BASIC_PITCH:
        raise RuntimeError("basic-pitch is not installed; use the mono engine "
                           "or `pip install tabscribe[poly]`.")

    y, sr = librosa.load(path, sr=22050, mono=True)
    duration = len(y) / sr
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0]) or 120.0
    beat_times = librosa.frames_to_time(beats, sr=sr)
    first_beat = float(beat_times[0]) if len(beat_times) else 0.0

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, _, events = _bp_predict(
            path,
            onset_threshold=0.5,
            frame_threshold=0.3,
            minimum_note_length=70,
            minimum_frequency=librosa.midi_to_hz(tuning_hint_min_midi - 2),
            maximum_frequency=librosa.midi_to_hz(100),
        )

    notes = []
    for start, end, midi, amp, bend in sorted(events):
        if amp < sensitivity:
            continue  # harmonic ghosts / bleed
        notes.append(TabNote(midi=int(midi), time=float(start),
                             duration=float(end - start), amp=float(amp),
                             bend=list(bend) if bend else []))
    return notes, tempo, first_beat, duration
