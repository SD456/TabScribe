"""TabScribe web UI: upload an mp3/wav, get a tab PDF back."""
import os
import tempfile
import uuid

from flask import Flask, jsonify, render_template, request, send_file

from .cli import transcribe
from .fretboard import TUNINGS

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024  # 300 MB (WAVs are big)


@app.errorhandler(413)
def too_large(_e):
    return jsonify(error="File too large (limit 300 MB). Try exporting a "
                         "shorter section or an mp3."), 413


@app.errorhandler(500)
def server_error(_e):
    return jsonify(error="Something went wrong on the server — check the "
                         "console window for details."), 500


@app.get("/favicon.ico")
def favicon():
    return "", 204

JOBS_DIR = os.path.join(tempfile.gettempdir(), "tabscribe-jobs")
os.makedirs(JOBS_DIR, exist_ok=True)
ALLOWED = {".mp3", ".wav", ".flac", ".ogg", ".m4a"}


@app.get("/")
def index():
    return render_template("index.html", tunings=TUNINGS)


@app.post("/transcribe")
def do_transcribe():
    f = request.files.get("audio")
    if not f or not f.filename:
        return jsonify(error="No audio file received."), 400
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ALLOWED:
        return jsonify(error=f"Unsupported format {ext}. Use mp3, wav, flac, ogg or m4a."), 400

    job = uuid.uuid4().hex[:12]
    in_path = os.path.join(JOBS_DIR, job + ext)
    out_path = os.path.join(JOBS_DIR, job + ".pdf")
    f.save(in_path)

    tuning = request.form.get("tuning", "standard")
    if tuning not in TUNINGS:
        tuning = "standard"
    tempo_raw = request.form.get("tempo", "").strip()
    tempo = float(tempo_raw) if tempo_raw else None
    engine = request.form.get("engine", "auto")
    if engine not in ("auto", "poly", "mono"):
        engine = "auto"
    xml_path = os.path.join(JOBS_DIR, job + ".musicxml")

    try:
        doc = transcribe(
            in_path, out_path,
            title=request.form.get("title", "").strip() or None,
            artist=request.form.get("artist", "").strip(),
            tuning=tuning, tempo_override=tempo,
            engine=engine, musicxml_path=xml_path,
        )
    except Exception as e:  # surface analysis failures to the UI
        return jsonify(error=f"Transcription failed: {e}"), 500
    finally:
        if os.path.exists(in_path):
            os.remove(in_path)

    return jsonify(
        job=job, title=doc.title, tempo=round(doc.tempo),
        tuning=doc.tuning_name, notes=doc.note_count,
        measures=len(doc.measures),
        length=f"{int(doc.duration) // 60}:{int(doc.duration) % 60:02d}",
    )


@app.get("/download/<job>")
def download(job: str):
    if not job.isalnum():
        return "Bad job id", 400
    fmt = "musicxml" if request.args.get("fmt") == "musicxml" else "pdf"
    path = os.path.join(JOBS_DIR, f"{job}.{fmt}")
    if not os.path.exists(path):
        return "Not found", 404
    name = request.args.get("name", "tab").strip() or "tab"
    return send_file(path, as_attachment=True, download_name=f"{name}.{fmt}")


def main():
    app.run(host="127.0.0.1", port=5309, debug=False)


if __name__ == "__main__":
    main()
