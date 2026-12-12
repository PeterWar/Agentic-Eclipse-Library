"""Check the Windows supervisor and the actual runner, with no GUI. Optional path to a built photoshop-ael folder."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time

plugin = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(plugin / "python"))
from ael_windows import supervise

engine = plugin / "runtime" if (plugin / "runtime").exists() else plugin.parents[1]
launcher = plugin / "python/ael_windows.py"


def setup(base, name, operation="probe"):
    root = base / name
    root.mkdir()
    (root / "config.json").write_text(json.dumps({"operation": operation}), encoding="utf-8")
    (root / "engine.json").write_text(json.dumps(str(engine)), encoding="utf-8")
    return root


def launch(root, mode):
    subprocess.run([sys.executable, "-E", "-B", str(launcher), mode, str(root)], timeout=90, check=True)
    for _ in range(450):
        if (root / "result.json").exists():
            return json.loads((root / "result.json").read_text(encoding="utf-8"))
        time.sleep(0.2)
    raise AssertionError(f"No {mode} result in {root}")


with tempfile.TemporaryDirectory(prefix="AEL test à ") as folder:
    base = Path(folder)
    for mode in ("sync", "start"):
        result = launch(setup(base, mode), mode)
        assert result["ok"] and Path(result["runtime"]["ael_file"]).resolve().is_relative_to(engine), result
        print(mode, result["runtime"]["ael_version"], "from expected engine")
    invalid = launch(setup(base, "unknown", "unknown"), "start")
    assert not invalid["ok"] and "Unsupported operation" in invalid["message"], invalid
    print("Structured runner error preserved")
    stub = base / "fake_worker.py"
    for name, script, expected in [
            ("cancel", "import time; time.sleep(60)", "Cancelled"),
            ("exit", "raise SystemExit(19)", "exit 19"),
            ("partial", "import pathlib,sys; pathlib.Path(sys.argv[2]).write_text('{')", "Expecting")]:
        stub.write_text(script, encoding="utf-8")
        root = setup(base, name)
        if name == "cancel":
            (root / "cancel").touch()
        start = time.monotonic()
        try:
            supervise(root, stub, grace=0.1)
            raise AssertionError("Unexpected success")
        except (RuntimeError, ValueError) as error:
            assert expected in str(error), error
        assert not (root / "result.json").exists() and time.monotonic() - start < 10
        print(name, "detected")
