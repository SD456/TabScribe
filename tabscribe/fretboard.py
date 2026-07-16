"""Map MIDI pitches to guitar string/fret positions.

Strings are indexed 0..5 from high e (string 1) to low E (string 6),
matching how tab is drawn top-to-bottom.
"""
from dataclasses import dataclass

# Open-string MIDI numbers, listed high-to-low (tab line order).
TUNINGS = {
    "standard":  {"name": "Standard (E A D G B E)",   "midi": [64, 59, 55, 50, 45, 40]},
    "drop-d":    {"name": "Drop D (D A D G B E)",      "midi": [64, 59, 55, 50, 45, 38]},
    "half-down": {"name": "Half-step down (Eb Ab Db Gb Bb Eb)", "midi": [63, 58, 54, 49, 44, 39]},
    "drop-c":    {"name": "Drop C (C G C F A D)",      "midi": [62, 57, 53, 48, 43, 36]},
    "open-g":    {"name": "Open G (D G D G B D)",      "midi": [62, 59, 55, 50, 43, 38]},
    "dadgad":    {"name": "DADGAD (D A D G A D)",      "midi": [62, 57, 55, 50, 45, 38]},
}

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

MAX_FRET = 22


def midi_to_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def string_labels(tuning_key: str) -> list[str]:
    """Letters drawn at the left edge of each tab line, high to low."""
    return [NOTE_NAMES[m % 12] for m in TUNINGS[tuning_key]["midi"]]


@dataclass(frozen=True)
class Position:
    string: int  # 0 = high e ... 5 = low E
    fret: int


def candidates(midi: int, tuning_key: str) -> list[Position]:
    out = []
    for s, open_midi in enumerate(TUNINGS[tuning_key]["midi"]):
        fret = midi - open_midi
        if 0 <= fret <= MAX_FRET:
            out.append(Position(s, fret))
    return out


def assign_positions(midi_notes: list[int], tuning_key: str = "standard") -> list[Position | None]:
    """Assign each pitch a string/fret, minimizing hand movement (Viterbi).

    Cost = fret height (prefer low positions) + jump distance from the
    previous fretted note. Open strings are free to reach from anywhere.
    Returns None for pitches that don't fit the instrument's range.
    """
    if not midi_notes:
        return []

    cand_lists = [candidates(m, tuning_key) or [None] for m in midi_notes]

    def move_cost(prev: Position | None, cur: Position | None) -> float:
        if cur is None:
            return 50.0  # unplayable note
        height = 0.35 * cur.fret
        if prev is None or prev.fret == 0 or cur.fret == 0:
            return height
        return height + 1.0 * abs(cur.fret - prev.fret) + 0.3 * abs(cur.string - prev.string)

    # Viterbi over the candidate lattice
    best = [(move_cost(None, c), [c]) for c in cand_lists[0]]
    for cands in cand_lists[1:]:
        nxt = []
        for c in cands:
            cost, path = min(((b[0] + move_cost(b[1][-1], c), b[1]) for b in best),
                             key=lambda t: t[0])
            nxt.append((cost, path + [c]))
        best = nxt
    return min(best, key=lambda t: t[0])[1]


def assign_chords(notes, tuning_key: str = "standard", joins: set[int] | None = None):
    """Chord-aware assignment. `notes` is a time-sorted TabNote list; notes
    within 40 ms are treated as one chord and placed on distinct strings.
    `joins` marks indices legato-joined to the next note (prefer same string).
    Sets note.position in place.
    """
    from itertools import product
    joins = joins or set()

    # group simultaneous notes
    groups: list[list[int]] = []
    for i, n in enumerate(notes):
        if groups and abs(n.time - notes[groups[-1][0]].time) < 0.04:
            groups[-1].append(i)
        else:
            groups.append([i])

    prev_pos: dict[int, Position] = {}   # note index -> chosen position
    prev_center = 0.0

    for g in groups:
        cand_lists = []
        for idx in g:
            c = candidates(notes[idx].midi, tuning_key)
            cand_lists.append(c or [None])

        best_combo, best_cost = None, float("inf")
        for combo in product(*cand_lists):
            used = [p.string for p in combo if p is not None]
            if len(used) != len(set(used)):
                continue  # two notes on one string: impossible
            fretted = [p.fret for p in combo if p is not None and p.fret > 0]
            cost = sum(0.35 * p.fret for p in combo if p is not None)
            cost += 50.0 * sum(1 for p in combo if p is None)
            if fretted:
                cost += 1.2 * (max(fretted) - min(fretted))          # hand span
                center = sum(fretted) / len(fretted)
                if prev_center:
                    cost += 0.8 * abs(center - prev_center)           # hand jump
            # legato pairs want to stay on one string
            for k, idx in enumerate(g):
                prev_idx = idx - 1
                if prev_idx in prev_pos and (prev_idx in joins):
                    if combo[k] is None or combo[k].string != prev_pos[prev_idx].string:
                        cost += 6.0
            if cost < best_cost:
                best_cost, best_combo = cost, combo

        for k, idx in enumerate(g):
            notes[idx].position = best_combo[k] if best_combo else None
            if best_combo and best_combo[k] is not None:
                prev_pos[idx] = best_combo[k]
        fretted = [p.fret for p in (best_combo or []) if p is not None and p.fret > 0]
        if fretted:
            prev_center = sum(fretted) / len(fretted)

    # convert bend/hammer/pull semitone targets into fret numbers
    for n in notes:
        if n.position and n.technique == "bend" and n.tech_target is not None:
            n.tech_target = n.position.fret + n.tech_target
    return notes
