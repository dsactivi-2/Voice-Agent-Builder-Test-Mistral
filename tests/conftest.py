"""Stellt das mitgelieferte Hormon-Paket bereit, auch für gestartete Unterprozesse.

Es steht nicht in uv.lock, weil die Lückenprüfung nur Pakete von PyPI kennt. Entpackt, weil es
seine Profile als Dateien liest und aus der Wheel-Datei heraus nicht funktioniert.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

wheel, = (Path(__file__).resolve().parents[1] / "automation/voice_template").glob("voice_hormones-*.whl")
ordner = tempfile.mkdtemp(prefix="voice-hormones-")
atexit.register(shutil.rmtree, ordner, ignore_errors=True)
with ZipFile(wheel) as archiv:
    archiv.extractall(ordner)
sys.path.insert(0, ordner)
os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [ordner, os.environ.get("PYTHONPATH")]))
