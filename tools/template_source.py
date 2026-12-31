"""Öffnet dieselben Vorlagen im Checkout, im entpackten Profil und im Codex-Plugin-Cache."""

from contextlib import contextmanager
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def automation_directory():
    for folder in (ROOT / "automation", ROOT.parents[1] / "automation"):
        if (folder / "voice_template/modules.json").is_file() and (
                folder.parent == ROOT or (folder.parent / "plugins/ds-agent-builder").resolve() == ROOT):
            yield folder
            return
    meta = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    resource = ROOT / "resources" / f"Sprachvorlage-{meta['version']}.zip"
    with tempfile.TemporaryDirectory(prefix="ds-voice-vorlage-") as tmp, ZipFile(resource) as archive:
        for member in archive.infolist():
            path = PurePosixPath(member.filename)
            if path.parts[:1] != ("automation",) or ".." in path.parts or "\\" in member.filename:
                raise ValueError("Unerwarteter Pfad in der Plugin-Vorlage.")
            target = Path(tmp) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as dest:
                dest.write(archive.read(member))
        yield Path(tmp) / "automation"


if __name__ == "__main__":
    try:
        with automation_directory() as path:
            sys.exit(subprocess.call([sys.executable, "-B", str(path / "agent_wizard.py"), *sys.argv[1:]]))
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        sys.exit(f"Vorlagen-Wizard abgebrochen: {exc}")
