"""Export a TabDocument to MusicXML (opens in MuseScore, Guitar Pro, TuxGuitar).

Emits a TAB-clef part with staff tunings, string/fret technicals, and
bend / hammer-on / pull-off / slide notations. No external dependencies.
"""
from xml.sax.saxutils import escape

from .fretboard import TUNINGS
from .model import Measure, TabDocument, SLOTS_PER_BEAT

STEP_ALTER = [("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0), ("F", 0),
              ("F", 1), ("G", 0), ("G", 1), ("A", 0), ("A", 1), ("B", 0)]

# duration (in 16th slots) -> (type, dots); irregular values get tied pieces
TYPES = {16: ("whole", 0), 12: ("half", 1), 8: ("half", 0), 6: ("quarter", 1),
         4: ("quarter", 0), 3: ("eighth", 1), 2: ("eighth", 0), 1: ("16th", 0)}


def _decompose(slots: int) -> list[int]:
    out = []
    for v in (16, 12, 8, 6, 4, 3, 2, 1):
        while slots >= v:
            out.append(v)
            slots -= v
    return out or [1]


def _pitch_xml(midi: int) -> str:
    step, alter = STEP_ALTER[midi % 12]
    octave = midi // 12 - 1
    alter_xml = f"<alter>{alter}</alter>" if alter else ""
    return f"<pitch><step>{step}</step>{alter_xml}<octave>{octave}</octave></pitch>"


def _note_xml(note, dur: int, chord: bool, tie: str | None,
              start_join: str | None, stop_join: str | None) -> str:
    typ, dots = TYPES[dur]
    parts = ["<note>"]
    if chord:
        parts.append("<chord/>")
    parts.append(_pitch_xml(note.midi))
    parts.append(f"<duration>{dur}</duration>")
    if tie in ("start", "stop", "both"):
        for t in (["start", "stop"] if tie == "both" else [tie]):
            parts.append(f'<tie type="{t}"/>')
    parts.append(f"<type>{typ}</type>")
    parts.extend("<dot/>" for _ in range(dots))

    tech = []
    if note.position:
        tech.append(f"<string>{note.position.string + 1}</string>"
                    f"<fret>{note.position.fret}</fret>")
    if note.technique == "bend" and note.tech_target is not None and note.position:
        alter = note.tech_target - note.position.fret
        tech.append(f"<bend><bend-alter>{alter}</bend-alter></bend>")
    if start_join == "hammer":
        tech.append('<hammer-on type="start" number="1">H</hammer-on>')
    elif start_join == "pull":
        tech.append('<pull-off type="start" number="1">P</pull-off>')
    if stop_join == "hammer":
        tech.append('<hammer-on type="stop" number="1"/>')
    elif stop_join == "pull":
        tech.append('<pull-off type="stop" number="1"/>')

    notations = []
    if tie in ("start", "both"):
        notations.append('<tied type="start"/>')
    if tie in ("stop", "both"):
        notations.append('<tied type="stop"/>')
    if start_join == "slide":
        notations.append('<slide type="start" line-type="solid" number="1"/>')
    if stop_join == "slide":
        notations.append('<slide type="stop" line-type="solid" number="1"/>')
    if tech:
        notations.append(f"<technical>{''.join(tech)}</technical>")
    if notations:
        parts.append(f"<notations>{''.join(notations)}</notations>")
    parts.append("</note>")
    return "".join(parts)


def _rest_xml(dur: int) -> str:
    typ, dots = TYPES[dur]
    return (f"<note><rest/><duration>{dur}</duration><type>{typ}</type>"
            + "<dot/>" * dots + "</note>")


def _attributes_xml(doc: TabDocument) -> str:
    midi = TUNINGS[doc.tuning_key]["midi"]  # high -> low
    tunings = []
    for line in range(1, 7):                # MusicXML line 1 = lowest string
        m = midi[6 - line]
        step, alter = STEP_ALTER[m % 12]
        alter_xml = f"<tuning-alter>{alter}</tuning-alter>" if alter else ""
        tunings.append(f'<staff-tuning line="{line}"><tuning-step>{step}'
                       f"</tuning-step>{alter_xml}<tuning-octave>{m // 12 - 1}"
                       f"</tuning-octave></staff-tuning>")
    return (f"<attributes><divisions>{SLOTS_PER_BEAT}</divisions>"
            f"<key><fifths>0</fifths></key>"
            f"<time><beats>{doc.time_sig[0]}</beats>"
            f"<beat-type>{doc.time_sig[1]}</beat-type></time>"
            f'<clef><sign>TAB</sign><line>5</line></clef>'
            f"<staff-details><staff-lines>6</staff-lines>{''.join(tunings)}"
            f"</staff-details></attributes>")


def _measure_xml(m: Measure, joins_start: dict, joins_stop: dict) -> str:
    out = []
    cursor = 0
    slots = sorted(m.notes)
    for i, slot in enumerate(slots):
        if slot > cursor:
            out.extend(_rest_xml(d) for d in _decompose(slot - cursor))
        end = slots[i + 1] if i + 1 < len(slots) else m.slots
        dur_total = max(1, end - slot)
        pieces = _decompose(dur_total)
        for k, note in enumerate(m.notes[slot]):
            nid = id(note)
            for j, dur in enumerate(pieces):
                tie = None
                if len(pieces) > 1:
                    tie = ("start" if j == 0 else
                           "stop" if j == len(pieces) - 1 else "both")
                out.append(_note_xml(
                    note, dur, chord=(k > 0),
                    tie=tie,
                    start_join=joins_start.get(nid) if j == len(pieces) - 1 else None,
                    stop_join=joins_stop.get(nid) if j == 0 else None,
                ))
                if k > 0:
                    break  # chord notes share the first piece's duration only
        cursor = end
    if cursor < m.slots:
        out.extend(_rest_xml(d) for d in _decompose(m.slots - cursor))
    return "".join(out)


def render_musicxml(doc: TabDocument, out_path: str,
                    ordered_notes=None, joins: set[int] | None = None) -> None:
    joins = joins or set()
    joins_start: dict[int, str] = {}
    joins_stop: dict[int, str] = {}
    if ordered_notes:
        for i in joins:
            if i + 1 < len(ordered_notes) and ordered_notes[i].technique:
                joins_start[id(ordered_notes[i])] = ordered_notes[i].technique
                joins_stop[id(ordered_notes[i + 1])] = ordered_notes[i].technique

    measures = []
    for i, m in enumerate(doc.measures):
        head = _attributes_xml(doc) if i == 0 else ""
        tempo = (f'<direction placement="above"><direction-type>'
                 f'<metronome><beat-unit>quarter</beat-unit>'
                 f'<per-minute>{doc.tempo:.0f}</per-minute></metronome>'
                 f'</direction-type><sound tempo="{doc.tempo:.0f}"/></direction>'
                 ) if i == 0 else ""
        measures.append(f'<measure number="{m.number}">{head}{tempo}'
                        f"{_measure_xml(m, joins_start, joins_stop)}</measure>")

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="4.0">
<work><work-title>{escape(doc.title)}</work-title></work>
<identification>{f'<creator type="composer">{escape(doc.artist)}</creator>' if doc.artist else ''}
<encoding><software>TabScribe</software></encoding></identification>
<part-list><score-part id="P1"><part-name>Guitar</part-name>
<score-instrument id="P1-I1"><instrument-name>Acoustic Guitar</instrument-name></score-instrument>
<midi-instrument id="P1-I1"><midi-channel>1</midi-channel><midi-program>26</midi-program></midi-instrument>
</score-part></part-list>
<part id="P1">{''.join(measures)}</part>
</score-partwise>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(xml)
