"""Interrupt the real worker script between writes; restart without any worker."""
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    run = work / "run"
    script = work / "truthy-model"
    source = (root / "bin/truthy-model").read_text()
    shutil.copy(root / "bin/truthy_reconcile.py", work)
    subprocess.run(["sh", root / "bin/truthy-new", run, "fixture"], check=True)
    trace, edges = run / "trace.tsv", run / "edges.tsv"
    (run / "model-runs/.pending.unfinished").mkdir()
    restart = ["sh", root / "bin/truthy-model", "--reconcile", run]
    for index, marker in enumerate(['mv -- "$staged" "$published"', '>> "$run_dir/trace.tsv"', '>> "$run_dir/edges.tsv"']):
        assert source.count(marker) == 1
        script.write_text(source.replace(marker, marker + "\n    exit 97"))
        status = 7 if index == 0 else 0
        command = ["sh", script, run, "m", "r", "--", "sh", "-c", f"cat; exit {status}"]
        assert subprocess.run(command, input=b"identical").returncode == 97
        subprocess.run(restart, check=True)
        expected = trace.read_bytes(), edges.read_bytes()
        subprocess.run(restart, check=True)
        assert (trace.read_bytes(), edges.read_bytes()) == expected
        captures = list((run / "model-runs").glob("run-*"))
        assert len(captures) == index + 1
        for capture in captures:
            key = b"\tmodel-runs/" + capture.name.encode() + b"\t"
            assert all(rows.count(key) == 1 for rows in expected)
        assert b"exit=7\n" in expected[0]
    for path in [trace, edges]:
        path.write_bytes(path.read_bytes()[:-9])
        subprocess.run(restart, check=True)
        assert (trace.read_bytes(), edges.read_bytes()) == expected
    trace.write_bytes(expected[0].replace(b"exit=7", b"exit=0"))
    edges.write_bytes(expected[1].splitlines(keepends=True)[0])
    assert subprocess.run(restart, capture_output=True).returncode != 0
    assert edges.read_bytes() == expected[1].splitlines(keepends=True)[0]
print("model recovery passed")
