"""Plant Regressionstests für ein geändertes Python-Modul anhand seiner lokalen Importe."""

import argparse
import ast
import json
import shlex
import sys
import tokenize
from collections import defaultdict, deque
from graphlib import CycleError, TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path
from zipfile import BadZipFile

from template_source import automation_directory


def source_files(root):
    folders = [root]
    while folders:
        for path in sorted(folders.pop().iterdir()):
            if path.is_symlink() or path.name.startswith("."):
                continue
            if path.is_dir():
                if path.name not in {"__pycache__", "node_modules", "venv", "site-packages"}:
                    folders.append(path)
            elif path.suffix == ".py" and path.is_file():
                yield path.relative_to(root)


def module_name(path):
    parts = path.with_suffix("").parts
    return ".".join(parts[:-1] if path.name == "__init__.py" else parts)


def imported_names(tree):
    """Ordnet lokal geschriebene Import-Aliasse ihren qualifizierten Namen zu."""
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                first = item.name.split(".")[0]
                aliases[item.asname or first] = item.name if item.asname else first
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for item in node.names:
                aliases[item.asname or item.name] = f"{node.module}.{item.name}"
    return aliases


def qualified_name(node, aliases):
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        return f"{qualified_name(node.value, aliases)}.{node.attr}"
    return ""


class ImportGraph:
    def __init__(self, paths):
        self.modules = {}
        self.packages = set()
        self.edges = set()
        self.unknown = set()
        self.tests = {}
        for path in paths:
            name = module_name(path)
            if name in self.modules:
                raise ValueError(f"Mehrdeutiger Modulname {name!r} für {self.modules[name]} und {path}.")
            self.modules[name] = path.as_posix()
            self.packages.update(".".join(parent.parts) for parent in path.parents if parent.parts)
            if path.name == "__init__.py":
                self.packages.add(name)

    def record_import(self, source, line, name, relative=False, package_base=False):
        parts = name.split(".")
        # Beim Import eines Untermoduls werden auch die vorhandenen Paketinitialisierer geladen.
        for size in range(1, len(parts)):
            parent = ".".join(parts[:size])
            if parent in self.packages and parent in self.modules and self.modules[parent] != source:
                self.edges.add((source, self.modules[parent], line))
        if name in self.modules:
            if self.modules[name] != source or not package_base:
                self.edges.add((source, self.modules[name], line))
        elif name not in self.packages:
            if relative or parts[0] in self.modules or parts[0] in self.packages:
                self.unknown.add((source, line, "lokales Modul fehlt", name))
            elif parts[0] not in sys.stdlib_module_names:
                self.unknown.add((source, line, "extern oder im Quellbaum fehlend", name))

    def from_import(self, path, node):
        source = path.as_posix()
        name = "." * node.level + (node.module or "")
        try:
            base = resolve_name(name, ".".join(path.parent.parts))
        except ImportError:
            self.unknown.add((source, node.lineno, "relativer Import außerhalb des Pakets", name))
            return
        self.record_import(source, node.lineno, base, relative=bool(node.level), package_base=base in self.packages)
        if base in self.packages:
            for item in node.names:
                child = f"{base}.{item.name}"
                if child in self.modules or child in self.packages:
                    self.record_import(source, node.lineno, child)
                else:
                    self.unknown.add((source, node.lineno, "Paketexport oder unbekanntes Untermodul", child))

    def dynamic_import(self, source, node, function):
        if len(node.args) == 1 and not node.keywords and isinstance(node.args[0], ast.Constant):
            name = node.args[0].value
            if isinstance(name, str) and all(part.isidentifier() for part in name.split(".")):
                self.record_import(source, node.lineno, name)
                return
        self.unknown.add((source, node.lineno, "dynamisches Importziel offen", function))

    def read_module(self, root, path):
        try:
            with tokenize.open(root / path) as stream:
                tree = ast.parse(stream.read(), filename=str(path))
        except SyntaxError as exc:
            raise ValueError(f"{path}, Zeile {exc.lineno or '?'}: {exc.msg}") from exc
        except UnicodeError as exc:
            raise ValueError(f"{path}: Quelltext lässt sich nicht dekodieren.") from exc

        source = path.as_posix()
        aliases = imported_names(tree)
        if path.name.startswith("test_") or path.name.endswith("_test.py"):
            self.tests[source] = any(
                qualified_name(base, aliases) in {"unittest.TestCase", "unittest.IsolatedAsyncioTestCase"}
                for node in tree.body if isinstance(node, ast.ClassDef) for base in node.bases
            )
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for item in node.names:
                    self.record_import(source, node.lineno, item.name)
            elif isinstance(node, ast.ImportFrom):
                self.from_import(path, node)
            elif isinstance(node, ast.Call):
                function = qualified_name(node.func, aliases)
                if function in {"__import__", "builtins.__import__", "importlib.import_module"}:
                    self.dynamic_import(source, node, function)

    def impact(self, changed):
        consumers = defaultdict(set)
        for caller, dependency, _ in self.edges:
            consumers[dependency].add(caller)
        reached = {changed}
        queue = deque([changed])
        while queue:
            for caller in consumers[queue.popleft()] - reached:
                reached.add(caller)
                queue.append(caller)

        direct = consumers[changed] - {changed}
        evidence = []
        graph = TopologicalSorter()
        for caller, dependency, line in sorted(self.edges):
            if caller in reached and dependency in reached:
                evidence.append({"importeur": caller, "importiert": dependency, "zeile": line})
                graph.add(caller, dependency)
        try:
            graph.prepare()
            cycle = []
        except CycleError as exc:
            cycle = list(reversed(exc.args[1]))  # Reihenfolge wie in den Importbelegen
        return {
            "modul": changed, "direkt": sorted(direct), "indirekt": sorted(reached - direct - {changed}),
            "importbelege": evidence, "zyklusbeispiel": cycle,
            "ungeklaert": [
                {"datei": path, "zeile": line, "grund": reason, "ziel": name}
                for path, line, reason, name in sorted(self.unknown)
            ],
        }


def planned_checks(affected, root, tests, bundled):
    checks = []

    def add(purpose, command=None):
        checks.append({"status": "noch auszuführen", "prueffall": purpose, "befehl": command})

    if bundled:
        command = "python3 -B -m unittest discover -v -s tests -p "
        add("Erzeugten Worker starten und die Registrierung, den Gesprächszustand und seine Werkzeuge prüfen.",
            command + "test_livekit_runtime.py")
        if "voice_runtime/callback.py" in affected:
            add("Bestätigung, Wiederholung und Mandantenzuordnung des Rückrufs prüfen.",
                command + "test_voice_callback.py")
        if "voice_runtime/lookup.py" in affected:
            add("Quelle und Antwort auf dieselbe Frage im erzeugten Textprofil prüfen.",
                command + "test_portable_voice_builder.py -k test_shared_lookup_in_generated_text_profile")
        return checks

    for name in sorted(affected & tests.keys()):
        path = Path(name)
        command = None
        if tests[name]:
            top = path.parent
            while top.parts and (root / top / "__init__.py").is_file():
                top = top.parent
            command = shlex.join(["python3", "-B", "-m", "unittest", "discover", "-v",
                                  "-s", str(path.parent), "-t", str(top), "-p", path.name])
        add(f"Testdatei {name} mit dem Projekt-Testläufer ausführen und die Fallabdeckung prüfen.", command)
    if not checks:
        add("Für das Modul und seine betroffenen Verbraucher einen Verhaltenstest im Projekt zuordnen.")
    return checks


def report(root, module, bundled):
    if module.is_absolute() or ".." in module.parts or module.suffix != ".py":
        raise ValueError("Gib einen relativen .py-Modulpfad unterhalb der Quellwurzel ohne '..' an.")
    if not root.is_dir():
        raise ValueError(f"Quellwurzel ist kein Verzeichnis: {root}")
    paths = sorted(source_files(root))
    if module not in paths:
        raise ValueError(f"Modul fehlt im untersuchten Quellbaum: {module}")
    graph = ImportGraph(paths)
    read_errors = []
    for path in paths:
        try:
            graph.read_module(root, path)
        except (ValueError, OSError, RecursionError) as error:
            if path == module:
                raise ValueError(f"Zielmodul ist nicht lesbar: {error}") from error
            read_errors.append({"datei": path.as_posix(), "grund": str(error)})
    result = graph.impact(module.as_posix())
    affected = {result["modul"], *result["direkt"], *result["indirekt"]}
    return {
        "quelle": "Mitgelieferte Sprachvorlage" if bundled else str(root),
        **result,
        "alle_dateien_gelesen": not read_errors, "lesefehler": read_errors,
        "pruefort": "DS-Scripts-Checkout derselben Version" if bundled else str(root),
        "pruefungen": planned_checks(affected, root, graph.tests, bundled),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modul", type=Path, help="Relativer .py-Pfad, z. B. voice_runtime/lookup.py")
    parser.add_argument("--quelle", type=Path, help="Eigene Python-Importwurzel, z. B. projekt/src")
    args = parser.parse_args()
    if args.quelle is None:
        with automation_directory() as automation:
            result = report(automation / "voice_template", args.modul, bundled=True)
    else:
        result = report(args.quelle.resolve(), args.modul, bundled=False)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, BadZipFile) as error:
        sys.exit(f"Modulprüfung abgebrochen: {error}")
