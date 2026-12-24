"""Offline check of the two-terminal workflow with the local backend, not S3."""
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time


def run(root, *args, timeout=30):
    return subprocess.run(["terraform", "-chdir=" + str(root), *args],
                          capture_output=True, text=True, timeout=timeout)


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    (root / "main.tf").write_text('output "lock_demo" { value = "State locking demo" }\n')
    assert run(root, "init", "-input=false", "-no-color").returncode == 0
    proc = subprocess.Popen(["terraform", "-chdir=" + str(root), "apply", "-no-color"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        output = b""
        deadline = time.monotonic() + 25
        while b"Enter a value:" not in output and time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            if select.select([proc.stdout], [], [], 0.2)[0]:
                output += os.read(proc.stdout.fileno(), 4096)
        assert b"Enter a value:" in output, output.decode(errors="replace")
        blocked = run(root, "plan", "-lock-timeout=2s", "-no-color")
        assert blocked.returncode != 0 and "error acquiring the state lock" in blocked.stderr.lower(), blocked.stderr
        proc.communicate(b"no\n", timeout=15)
        released = run(root, "plan", "-lock-timeout=5s", "-no-color")
        assert released.returncode == 0, released.stderr
        print("Local backend smoke test: contention and normal release verified.")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
