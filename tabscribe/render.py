"""Render a TabDocument to PDF with reportlab."""
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .fretboard import string_labels
from .model import TabDocument

PAGE_W, PAGE_H = letter
MARGIN = 18 * mm
LINE_GAP = 3.4 * mm            # gap between the 6 tab lines
SYSTEM_GAP = 15 * mm           # gap between systems
STAFF_H = LINE_GAP * 5
INK = (0.13, 0.12, 0.11)
FAINT = (0.55, 0.53, 0.50)
ACCENT = (0.72, 0.34, 0.10)


def _header(c: canvas.Canvas, doc: TabDocument, page: int) -> float:
    """Draw the title block; return the y where systems may start."""
    c.setFillColorRGB(*INK)
    if page > 1:
        c.setFont("Helvetica", 9)
        c.setFillColorRGB(*FAINT)
        c.drawString(MARGIN, PAGE_H - MARGIN, doc.title)
        c.drawRightString(PAGE_W - MARGIN, PAGE_H - MARGIN, f"Page {page}")
        return PAGE_H - MARGIN - 10 * mm

    y = PAGE_H - MARGIN - 6
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(PAGE_W / 2, y, doc.title)
    y -= 14
    if doc.artist:
        c.setFont("Helvetica-Oblique", 11)
        c.setFillColorRGB(*FAINT)
        c.drawCentredString(PAGE_W / 2, y, doc.artist)
        y -= 12
    c.setFont("Helvetica", 8)
    c.setFillColorRGB(*FAINT)
    c.drawCentredString(PAGE_W / 2, y, f"Transcribed by TabScribe from {doc.source_file}")
    y -= 20

    # info line: tempo / tuning / time sig / duration
    c.setFillColorRGB(*INK)
    c.setFont("Helvetica-Bold", 10)
    mins, secs = divmod(int(round(doc.duration)), 60)
    info = (f"Tempo: {doc.tempo:.0f} BPM      Tuning: {doc.tuning_name}      "
            f"Time: {doc.time_sig[0]}/{doc.time_sig[1]}      Length: {mins}:{secs:02d}      "
            f"Notes: {doc.note_count}")
    c.drawCentredString(PAGE_W / 2, y, info)
    y -= 8
    c.setStrokeColorRGB(*ACCENT)
    c.setLineWidth(1.2)
    c.line(MARGIN, y, PAGE_W - MARGIN, y)
    return y - 12 * mm


def _draw_system(c: canvas.Canvas, doc: TabDocument, measures, top_y: float,
                 labels: list[str]) -> None:
    left = MARGIN + 8 * mm
    right = PAGE_W - MARGIN
    width = right - left

    # string lines + tuning letters
    c.setStrokeColorRGB(*FAINT)
    c.setLineWidth(0.6)
    ys = [top_y - i * LINE_GAP for i in range(6)]
    for i, y in enumerate(ys):
        c.line(left, y, right, y)
        c.setFont("Helvetica", 7)
        c.setFillColorRGB(*FAINT)
        c.drawRightString(left - 2 * mm, y - 2, labels[i])

    # TAB clef
    c.setFont("Helvetica-Bold", 8)
    c.setFillColorRGB(*INK)
    for i, ch in enumerate("TAB"):
        c.drawString(MARGIN, top_y - (0.7 + i * 1.55) * LINE_GAP, ch)

    total_slots = sum(m.slots for m in measures)
    slot_w = width / total_slots
    x = left

    c.setStrokeColorRGB(*INK)
    c.setLineWidth(0.9)
    c.line(left, ys[0], left, ys[-1])  # opening barline

    for m in measures:
        # measure number
        c.setFont("Helvetica", 6.5)
        c.setFillColorRGB(*FAINT)
        c.drawString(x + 1, top_y + 2.2 * mm, str(m.number))

        for local_slot, notes in sorted(m.notes.items()):
            nx = x + (local_slot + 0.5) * slot_w
            for note in notes:
                if note.position is None:
                    continue
                y = ys[note.position.string]
                text = str(note.position.fret)
                if note.technique == "bend" and note.tech_target is not None:
                    text += f"b{note.tech_target}"
                elif note.technique == "hammer":
                    text += "h"
                elif note.technique == "pull":
                    text += "p"
                elif note.technique == "slide":
                    text += "/"
                c.setFont("Courier-Bold", 9)
                w = c.stringWidth(text, "Courier-Bold", 9)
                # knock out the line behind the number
                c.setFillColorRGB(1, 1, 1)
                c.rect(nx - w / 2 - 1, y - 3.2, w + 2, 7.4, stroke=0, fill=1)
                c.setFillColorRGB(*INK)
                c.drawCentredString(nx, y - 2.6, text)

        x += m.slots * slot_w
        c.setStrokeColorRGB(*INK)
        c.line(x, ys[0], x, ys[-1])  # closing barline


def render_pdf(doc: TabDocument, out_path: str, measures_per_system: int = 4) -> None:
    c = canvas.Canvas(out_path, pagesize=letter)
    c.setTitle(doc.title)
    c.setAuthor("TabScribe")

    labels = string_labels(doc.tuning_key)
    y = _header(c, doc, page=1)
    page = 1

    chunks = [doc.measures[i:i + measures_per_system]
              for i in range(0, len(doc.measures), measures_per_system)] or [[]]

    for chunk in chunks:
        if y - STAFF_H < MARGIN + 8 * mm:
            c.showPage()
            page += 1
            y = _header(c, doc, page=page)
        _draw_system(c, doc, chunk, y, labels)
        y -= STAFF_H + SYSTEM_GAP

    # footer legend on last page
    c.setFont("Helvetica", 7)
    c.setFillColorRGB(*FAINT)
    c.drawString(MARGIN, MARGIN - 6 * mm,
                 "16th grid  |  7b9 bend to 9  ·  5h hammer-on  ·  7p pull-off  ·  5/ slide  |  "
                 "Auto-transcribed — verify tricky passages by ear.")
    c.save()
