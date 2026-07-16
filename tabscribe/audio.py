"""Audio → notes. Tempo via beat tracking, onsets via spectral flux,
pitch per inter-onset segment via probabilistic YIN."""
import numpy as np
import librosa

from .model import TabNote

SR = 22050
FMIN = librosa.note_to_hz("D2")   # a bit below low E for drop tunings
FMAX = librosa.note_to_hz("E6")
HOP = 256


def analyze(path: str, tuning_hint_min_midi: int = 38):
    y, sr = librosa.load(path, sr=SR, mono=True)
    duration = len(y) / sr

    # --- tempo & first beat ---
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0]) or 120.0
    beat_times = librosa.frames_to_time(beats, sr=sr)
    first_beat = float(beat_times[0]) if len(beat_times) else 0.0

    # --- note onsets ---
    onset_frames = librosa.onset.onset_detect(
        y=y, sr=sr, hop_length=HOP, backtrack=True, units="frames",
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr, hop_length=HOP)
    if len(onset_times) == 0:
        return [], tempo, first_beat, duration

    # Onset detectors miss a note that starts at t=0; if there's real
    # energy before the first detected onset, treat the start as an onset.
    head = y[: int(0.05 * sr)]
    if onset_times[0] > 0.08 and len(head) and np.sqrt(np.mean(head**2)) > 0.01:
        onset_times = np.concatenate([[0.01], onset_times])

    # --- pitch track over the whole file ---
    f0, voiced_flag, _ = librosa.pyin(
        y, fmin=FMIN, fmax=FMAX, sr=sr, hop_length=HOP, fill_na=np.nan,
    )
    f0_times = librosa.times_like(f0, sr=sr, hop_length=HOP)

    # rms for gating out silence
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    rms_gate = np.median(rms[rms > 0]) * 0.15 if np.any(rms > 0) else 0.0

    # --- one note per inter-onset segment ---
    bounds = list(onset_times) + [duration]
    notes: list[TabNote] = []
    for i, t0 in enumerate(onset_times):
        t1 = bounds[i + 1]
        # skip the attack transient, look at the body of the note
        lo = t0 + 0.02
        hi = max(lo + 0.03, min(t1, t0 + 0.35))
        mask = (f0_times >= lo) & (f0_times <= hi)
        seg = f0[mask]
        seg = seg[~np.isnan(seg)]
        seg_rms = rms[mask.nonzero()[0]] if mask.any() else np.array([])
        if len(seg) < 3 or (len(seg_rms) and np.max(seg_rms) < rms_gate):
            continue
        midi = int(round(librosa.hz_to_midi(float(np.median(seg)))))
        if midi < tuning_hint_min_midi - 2 or midi > 100:
            continue
        notes.append(TabNote(midi=midi, time=float(t0), duration=float(t1 - t0)))

    return notes, tempo, first_beat, duration
