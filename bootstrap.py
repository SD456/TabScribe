#!/usr/bin/env python3
"""TabScribe one-shot launcher.

Creates a local virtual environment, installs TabScribe and the polyphonic
engine (with the basic-pitch/Python-3.12 workaround), provides ffmpeg if the
system lacks it, then starts the web UI and opens your browser.

Safe to run repeatedly: setup is skipped once a stamp file exists.
Stdlib only — works with any Python >= 3.10 on Windows, macOS and Linux.
"""
import os
import shutil
import socket
import subprocess
import sys
import time
import venv
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(HERE, ".venv")
STAMP = os.path.join(VENV, ".tabscribe-setup-v0.2.3")
HOST, PORT = "127.0.0.1", 5309

POLY_DEPS = ["onnxruntime", "pretty-midi", "resampy>=0.2.2,<0.4.3",
             "mir-eval", "scikit-learn", "typing-extensions",
             "setuptools<81"]  # resampy<0.4.3 needs pkg_resources (removed in setuptools 81)


def say(msg: str) -> None:
    print(f"[TabScribe] {msg}", flush=True)


def die(msg: str) -> None:
    say(f"ERROR: {msg}")
    if os.name == "nt":
        input("Press Enter to close...")
    sys.exit(1)


def venv_python() -> str:
    sub = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return os.path.join(VENV, *sub)


def pip(args: list[str], check: bool = True) -> int:
    cmd = [venv_python(), "-m", "pip"] + args + ["--disable-pip-version-check"]
    return subprocess.run(cmd).returncode if not check else \
        subprocess.check_call(cmd)


def ensure_ffmpeg() -> None:
    """mp3/wav/flac/ogg decode via libsndfile out of the box; m4a needs
    ffmpeg. If the system has none, use the binary bundled in the
    imageio-ffmpeg wheel (BSD-2) and expose it as `ffmpeg` inside the venv."""
    if shutil.which("ffmpeg"):
        say("ffmpeg found on system.")
        return
    say("No system ffmpeg — installing a bundled one (for m4a support)...")
    if pip(["install", "-q", "imageio-ffmpeg"], check=False) != 0:
        say("Could not install bundled ffmpeg; m4a files won't decode. "
            "mp3/wav/flac/ogg still work.")
        return
    out = subprocess.run([venv_python(), "-c",
                          "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
                         capture_output=True, text=True)
    src = out.stdout.strip()
    if not src or not os.path.exists(src):
        return
    bin_dir = os.path.dirname(venv_python())
    dst = os.path.join(bin_dir, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    try:
        shutil.copy2(src, dst)
        if os.name != "nt":
            os.chmod(dst, 0o755)
        say("Bundled ffmpeg installed into the app environment.")
    except OSError as e:
        say(f"ffmpeg shim skipped ({e}); m4a files may not decode.")


def setup() -> None:
    if os.path.exists(STAMP):
        say("Environment ready (delete .venv to force a reinstall).")
        return
    if sys.version_info < (3, 10):
        die(f"Python 3.10+ required, found {sys.version.split()[0]}. "
            "Install a newer Python from https://www.python.org/downloads/")

    if not os.path.exists(venv_python()):
        say("Creating virtual environment (.venv)...")
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV)

    say("Upgrading pip...")
    pip(["install", "-q", "--upgrade", "pip"], check=False)

    say("Installing TabScribe...")
    pip(["install", "-q", HERE])

    say("Installing polyphonic engine dependencies...")
    pip(["install", "-q"] + POLY_DEPS)

    say("Installing basic-pitch (no-deps workaround for Python 3.12+)...")
    if pip(["install", "-q", "--no-deps", "basic-pitch"], check=False) != 0:
        say("basic-pitch install failed — the app still works with the "
            "monophonic engine. You can retry later by deleting .venv.")

    ensure_ffmpeg()
    with open(STAMP, "w") as f:
        f.write("ok\n")
    say("Setup complete.")


def port_open() -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, PORT)) == 0


def launch() -> None:
    if port_open():
        say(f"Something is already running on port {PORT}; opening browser.")
        webbrowser.open(f"http://{HOST}:{PORT}")
        return
    say("Starting TabScribe web UI...")
    env = dict(os.environ)
    bin_dir = os.path.dirname(venv_python())
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
    proc = subprocess.Popen([venv_python(), "-m", "tabscribe.web"], env=env)
    for _ in range(100):  # first poly run loads the model; be patient
        if port_open():
            break
        if proc.poll() is not None:
            die("Server exited during startup — scroll up for the error.")
        time.sleep(0.3)
    url = f"http://{HOST}:{PORT}"
    say(f"Running at {url}  (Ctrl+C here to stop)")
    webbrowser.open(url)
    try:
        proc.wait()
    except KeyboardInterrupt:
        say("Stopping...")
        proc.terminate()


if __name__ == "__main__":
    setup()
    if "--setup-only" not in sys.argv:
        launch()
