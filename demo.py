"""Run a complete example inside an automatically removed temporary folder."""

from pathlib import Path
from tempfile import TemporaryDirectory

from driftcheck import main


with TemporaryDirectory() as temp:
    root = Path(temp) / "robot"
    root.mkdir()
    baseline = Path(temp) / "before.json"
    (root / "calibration.csv").write_text("offset,11")
    (root / "notes.txt").write_text("Review joint limits")
    (root / "old.log").touch()
    main(["snapshot", str(root), str(baseline)])

    (root / "calibration.csv").write_text("offset,14")
    (root / "notes.txt").rename(root / "todo.txt")
    (root / "old.log").unlink()
    (root / "run.csv").write_text("elapsed,120")
    main(["check", str(root), str(baseline)])
