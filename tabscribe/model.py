"""Tab data model + rhythmic quantization."""
from dataclasses import dataclass, field

from .fretboard import Position, midi_to_name

SLOTS_PER_BEAT = 4  # 16th-note grid


@dataclass
class TabNote:
    midi: int
    time: float           # seconds
    duration: float       # seconds
    position: Position | None = None
    slot: int = 0         # global 16th-note index
    amp: float = 1.0      # detection confidence / amplitude (0..1)
    bend: list = field(default_factory=list)  # per-frame pitch offsets (1/3-semitone bins)
    technique: str | None = None   # 'bend' | 'slide' | 'hammer' | 'pull'
    tech_target: int | None = None # target fret for bend/slide/hammer/pull

    @property
    def name(self) -> str:
        return midi_to_name(self.midi)


@dataclass
class Measure:
    number: int
    slots: int                      # e.g. 16 for 4/4
    notes: dict[int, list[TabNote]] = field(default_factory=dict)  # local slot -> notes (chords)


@dataclass
class TabDocument:
    title: str
    tuning_key: str
    tuning_name: str
    tempo: float
    time_sig: tuple[int, int]
    duration: float
    source_file: str
    measures: list[Measure]
    note_count: int
    artist: str = ""


def quantize(notes: list[TabNote], tempo: float, first_beat: float,
             time_sig: tuple[int, int] = (4, 4)) -> list[Measure]:
    """Snap note onsets to a 16th grid and bucket them into measures."""
    beat_len = 60.0 / tempo
    slot_len = beat_len / SLOTS_PER_BEAT
    slots_per_measure = time_sig[0] * SLOTS_PER_BEAT

    for n in notes:
        n.slot = max(0, round((n.time - first_beat) / slot_len))

    if not notes:
        return []

    n_measures = notes[-1].slot // slots_per_measure + 1
    measures = [Measure(i + 1, slots_per_measure) for i in range(n_measures)]
    for n in notes:
        m = measures[n.slot // slots_per_measure]
        m.notes.setdefault(n.slot % slots_per_measure, []).append(n)
    return measures
