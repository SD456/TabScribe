# TabScribe

Transcribe isolated guitar recordings (riffs, solos, fingerstyle, chords) into
a printable **PDF tab** — with tempo, tuning, time signature, measure numbers
and technique markings — plus **MusicXML** you can open and edit in
Guitar Pro, MuseScore or TuxGuitar.

## Features

- **Polyphonic transcription** — chords come out as chords, via Spotify's
  [basic-pitch](https://github.com/spotify/basic-pitch) neural model (ONNX,
  no TensorFlow needed). A lightweight monophonic pYIN engine is the fallback.
- **Technique detection (heuristic)** — bends (`4b6`), hammer-ons (`5h`),
  pull-offs (`7p`) and slides (`5/`), inferred from pitch contours and
  note-pair timing/attack patterns.
- **Playable fingerings** — a cost-based search assigns strings/frets,
  minimizing hand span and jumps; legato pairs stay on one string.
- **Six tunings** — standard, drop D, half-step down, drop C, open G, DADGAD.
- **Two interfaces** — a drag-and-drop web UI and a CLI.

## Quick start (no terminal knowledge needed)

Download/clone the project, then:

| OS | Do this |
|---|---|
| **Windows** | double-click `launch.bat` |
| **macOS** | double-click `launch-macos.command` (first time: right-click it, choose Open) |
| **Linux** | run `./launch.sh` |

The launcher checks for Python 3.10+ (and points you to the installer if
missing), creates a private `.venv`, installs everything — including the
polyphonic engine and a bundled ffmpeg if your system has none — then starts
the web UI and opens your browser at http://127.0.0.1:5309. The first run
downloads packages and takes a few minutes; after that it starts in seconds.
Delete the `.venv` folder to force a clean reinstall.

## Install (manual)

```bash
pip install .                # core: mono engine + PDF + MusicXML + web UI
# system requirement for mp3/m4a decoding:
#   apt install ffmpeg   |   brew install ffmpeg
```

### Polyphonic engine (recommended)

```bash
pip install ".[poly]"
pip install --no-deps basic-pitch
```

Why the two-step: basic-pitch 0.4.0's metadata requests old TensorFlow on
Linux, which breaks resolution on Python 3.12. The `[poly]` extra installs the
dependencies it actually needs (including the ONNX runtime); `--no-deps` then
installs basic-pitch itself, which ships the model and runs fine on ONNX.

## Use

```bash
tabscribe-web                          # open http://127.0.0.1:5309
```

```bash
tabscribe riff.mp3                                 # -> riff.pdf
tabscribe solo.wav -x                              # -> solo.pdf + solo.musicxml
tabscribe take.wav -t "Blues in A" -a "Me" --tuning drop-d --tempo 92
tabscribe take.wav --engine mono                   # force single-line engine
tabscribe take.wav --sensitivity 0.25              # catch quieter notes
```

## How it works

1. **poly.py / audio.py** — tempo from librosa beat tracking. Notes from
   basic-pitch's onset/frame posteriorgrams (polyphonic) or pYIN pitch
   tracking over onset segments (monophonic).
2. **techniques.py** — a note whose pitch contour drifts up ≥ ⅔ semitone is a
   bend; two notes joined with no gap and a weak second attack are a
   hammer-on/pull-off (small interval) or slide (larger interval).
3. **fretboard.py** — simultaneous notes group into chords; a combinatorial
   search puts each chord on distinct strings, minimizing fret span and hand
   movement, keeping legato pairs on one string.
4. **model.py** — onsets snap to a 16th-note grid in 4/4 measures.
5. **render.py / musicxml.py** — reportlab draws the PDF sheet; the MusicXML
   writer emits a TAB-clef part with staff tunings, string/fret technicals,
   bend/hammer/pull/slide notations, ties and rests.

## Honest limitations

- Technique detection is heuristic: it catches clear bends and legato, and
  will miss or mislabel subtle ones. Verify by ear.
- Rhythm snaps to a 16th grid in 4/4; triplets and odd meters get approximated.
- Works best on clean, isolated guitar. Full-band mixes will be rough.

## License

TabScribe is **MIT licensed** (see [LICENSE](LICENSE)). It contains no code
copied from its dependencies. All dependencies are under permissive,
MIT-compatible licenses:

| Dependency | License |
|---|---|
| librosa, resampy | ISC |
| numpy, scipy, scikit-learn, soundfile, Flask, reportlab, numba | BSD |
| onnxruntime, pretty-midi, mir-eval, audioread | MIT |
| basic-pitch (optional, incl. model weights) | Apache-2.0 |

basic-pitch is Apache-2.0 (© Spotify AB) and is installed as a separate
package, which is fully compatible with distributing this project under MIT.
