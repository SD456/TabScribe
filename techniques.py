"""Detect playing techniques from note timing, amplitude and pitch contours.

Heuristic layer: basic-pitch gives per-note pitch-bend contours (in 1/3-semitone
bins); pair-wise timing/amplitude patterns suggest legato articulations.
"""
from .model import TabNote

BEND_RISE_BINS = 2          # >= 2/3 semitone of upward drift within a note
LEGATO_GAP = 0.07           # seconds between end of one note and next onset
HAMMER_MAX_INTERVAL = 4     # semitones
SLIDE_MIN_INTERVAL = 3
SLIDE_MAX_INTERVAL = 12
WEAK_ATTACK_RATIO = 0.85    # second note's amp vs first => no fresh pick attack


def _bend_rise(bend: list) -> float:
    """Upward drift of the pitch contour, in bins."""
    if len(bend) < 6:
        return 0.0
    head = sum(bend[:3]) / 3
    tail = sum(bend[-3:]) / 3
    return tail - head


def detect(notes: list[TabNote]) -> tuple[list[TabNote], set[int]]:
    """Annotate techniques in place.

    Returns (notes, joins) where joins is a set of indices i meaning
    notes[i] and notes[i+1] are legato-joined and should share a string.
    Bent pairs are merged, so the returned list can be shorter.
    """
    notes = sorted(notes, key=lambda n: (n.time, n.midi))
    merged: list[TabNote] = []
    joins: set[int] = set()
    skip = False

    for i, n in enumerate(notes):
        if skip:
            skip = False
            continue
        nxt = notes[i + 1] if i + 1 < len(notes) else None
        gap = (nxt.time - (n.time + n.duration)) if nxt else 99.0
        interval = (nxt.midi - n.midi) if nxt else 0
        same_moment = nxt is not None and abs(nxt.time - n.time) < 0.04  # chord

        # 1) bend inside a single note's contour
        rise = _bend_rise(n.bend)
        if rise >= BEND_RISE_BINS and n.technique is None:
            n.technique = "bend"
            n.tech_target = round(rise / 3)  # semitones, converted to fret later

        # 2) bend split across two detected notes (contour keeps rising into next)
        if (nxt and not same_moment and gap < LEGATO_GAP and 1 <= interval <= 3
                and rise > 0.8 and nxt.amp < n.amp * 1.25):
            n.technique = "bend"
            # where the glide actually lands: next note's pitch plus any
            # further rise inside its own contour (bins are 1/3 semitone)
            n.tech_target = round(interval + max(0.0, _bend_rise(nxt.bend)) / 3)
            n.duration = (nxt.time + nxt.duration) - n.time
            merged.append(n)
            skip = True  # swallow the second half of the bend
            continue

        # 3) hammer-on / pull-off: legato join, small interval, weak 2nd attack
        if (nxt and not same_moment and gap < LEGATO_GAP
                and 1 <= abs(interval) <= HAMMER_MAX_INTERVAL
                and nxt.amp < WEAK_ATTACK_RATIO * n.amp and n.technique is None):
            n.technique = "hammer" if interval > 0 else "pull"
            joins.add(len(merged))

        # 4) slide: legato join over a wider interval
        elif (nxt and not same_moment and gap < LEGATO_GAP
              and SLIDE_MIN_INTERVAL <= abs(interval) <= SLIDE_MAX_INTERVAL
              and n.technique is None):
            n.technique = "slide"
            joins.add(len(merged))

        merged.append(n)

    return merged, joins
