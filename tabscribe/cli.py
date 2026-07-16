"""Pipeline + command line: tabscribe song.mp3 -o song.pdf"""
import argparse
import os

from .fretboard import TUNINGS, assign_chords, assign_positions
from .model import TabDocument, quantize
from .render import render_pdf
from . import techniques
from .musicxml import render_musicxml


def transcribe(path: str, out_path: str, title: str | None = None,
               artist: str = "", tuning: str = "standard",
               tempo_override: float | None = None, engine: str = "auto",
               musicxml_path: str | None = None,
               sensitivity: float = 0.35) -> TabDocument:
    min_midi = min(TUNINGS[tuning]["midi"])

    from .poly import HAVE_BASIC_PITCH, analyze_poly
    use_poly = engine == "poly" or (engine == "auto" and HAVE_BASIC_PITCH)

    if use_poly:
        notes, tempo, first_beat, duration = analyze_poly(
            path, tuning_hint_min_midi=min_midi, sensitivity=sensitivity)
    else:
        from .audio import analyze
        notes, tempo, first_beat, duration = analyze(
            path, tuning_hint_min_midi=min_midi)
    if tempo_override:
        tempo = tempo_override

    notes, joins = techniques.detect(notes)
    assign_chords(notes, tuning, joins)
    measures = quantize(notes, tempo, first_beat)

    doc = TabDocument(
        title=title or os.path.splitext(os.path.basename(path))[0],
        artist=artist,
        tuning_key=tuning,
        tuning_name=TUNINGS[tuning]["name"],
        tempo=tempo,
        time_sig=(4, 4),
        duration=duration,
        source_file=os.path.basename(path),
        measures=measures,
        note_count=len(notes),
    )
    render_pdf(doc, out_path)
    if musicxml_path:
        render_musicxml(doc, musicxml_path, ordered_notes=notes, joins=joins)
    return doc


def main() -> None:
    p = argparse.ArgumentParser(prog="tabscribe",
                                description="Transcribe guitar audio (mp3/wav) to a tab PDF.")
    p.add_argument("audio", help="input .mp3 or .wav")
    p.add_argument("-o", "--output", help="output PDF path (default: <audio>.pdf)")
    p.add_argument("-x", "--musicxml", nargs="?", const="", metavar="PATH",
                   help="also write MusicXML (default: <audio>.musicxml)")
    p.add_argument("-t", "--title", help="song title for the sheet")
    p.add_argument("-a", "--artist", default="", help="artist line")
    p.add_argument("--tuning", choices=sorted(TUNINGS), default="standard")
    p.add_argument("--tempo", type=float, help="override detected tempo (BPM)")
    p.add_argument("--engine", choices=["auto", "poly", "mono"], default="auto",
                   help="poly = basic-pitch (chords), mono = pYIN (single lines)")
    p.add_argument("--sensitivity", type=float, default=0.35,
                   help="0..1, lower catches quieter notes but more ghosts")
    args = p.parse_args()

    base = os.path.splitext(args.audio)[0]
    out = args.output or base + ".pdf"
    xml = None
    if args.musicxml is not None:
        xml = args.musicxml or base + ".musicxml"

    doc = transcribe(args.audio, out, args.title, args.artist, args.tuning,
                     args.tempo, args.engine, xml, args.sensitivity)
    tail = f" + {xml}" if xml else ""
    print(f"✓ {doc.note_count} notes, {len(doc.measures)} measures, "
          f"{doc.tempo:.0f} BPM → {out}{tail}")


if __name__ == "__main__":
    main()
