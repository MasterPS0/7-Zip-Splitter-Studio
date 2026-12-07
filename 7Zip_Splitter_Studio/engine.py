"""7-Zip engine shared by GUI and automated tests."""
import os
import re
import shutil
import subprocess
import sys
import threading
from decimal import Decimal, InvalidOperation
from pathlib import Path

ARCHIVE_RE = re.compile(r"(?i)\.7z(?:\.001)?$|\.zip$")
PROGRESS_RE = re.compile(r"^\s*(\d{1,3})%")

class Problem(Exception):
    def __init__(self, key, detail=""):
        self.key, self.detail = key, detail
        super().__init__(detail or key)

def find_7zip():
    base = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    candidates = [base / "7z.exe", base / "7zz", base / "7-Zip" / "7z.exe"]
    if os.name == "nt":
        for k, default in (("ProgramW6432", r"C:\Program Files"), ("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            candidates.append(Path(os.environ.get(k, default)) / "7-Zip" / "7z.exe")
    for name in ("7zz", "7z", "7z.exe"):
        path = shutil.which(name)
        if path:
            candidates.append(Path(path))
    candidates.extend(map(Path, ("/opt/homebrew/bin/7zz", "/usr/local/bin/7zz", "/usr/bin/7z")))
    return next((str(p) for p in candidates if p.is_file() and os.access(p, os.X_OK)), None)

def volume_bytes(text):
    try:
        value = Decimal(text.strip().replace(",", "."))
        if not value.is_finite() or value <= 0 or value > Decimal("1000000"):
            raise ValueError()
        n = int(value * 1_000_000_000)
        if n < 1:
            raise ValueError()
        return n
    except (InvalidOperation, ValueError, OverflowError):
        raise Problem("invalid") from None

def parts_for(archive):
    prefix = archive.name.casefold() + "."
    return sorted((p for p in archive.parent.iterdir() if p.name.casefold().startswith(prefix) and p.name[len(prefix):].isdigit()), key=lambda p: int(p.name[len(prefix):]))

def source_size(source, cancel):
    if source.is_file():
        return source.stat().st_size, 1
    count = total = 0
    def raise_error(e): raise e
    for root, dirs, files in os.walk(source, onerror=raise_error, followlinks=False):
        if cancel.is_set():
            raise Problem("canceled")
        count += len(dirs)
        for name in files:
            if cancel.is_set():
                raise Problem("canceled")
            total += (Path(root) / name).stat().st_size
            count += 1
    return total, count

class Engine:
    def __init__(self, emit):
        self.emit = emit
        self.cancel = threading.Event()
        self.lock = threading.Lock()
        self.proc = None

    def pid(self):
        with self.lock:
            return self.proc.pid if self.proc is not None and self.proc.poll() is None else None

    def stop(self):
        self.cancel.set()
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                try: self.proc.terminate()
                except OSError: pass

    def check_cancel(self):
        if self.cancel.is_set():
            raise Problem("canceled")

    def run(self, cmd, phase, cwd=None):
        self.check_cancel()
        self.emit("phase", phase)
        self.emit("log", "$ " + subprocess.list2cmdline(cmd))
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            encoding="utf-8", errors="replace", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with self.lock:
            self.proc = proc
            if self.cancel.is_set():
                proc.terminate()
        last = -1
        def consume(line):
            nonlocal last
            line = line.strip()
            if not line: return
            m = PROGRESS_RE.match(line)
            if m:
                value = min(100, int(m.group(1)))
                if value != last:
                    last = value
                    self.emit("progress", value)
            else:
                self.emit("log", line)
        try:
            with proc.stdout:
                buffer = ""
                while True:
                    char = proc.stdout.read(1)
                    if not char: break
                    if char in "\r\n\b":
                        consume(buffer)
                        buffer = ""
                    else:
                        buffer += char
                        if len(buffer) >= 65536:
                            consume(buffer)
                            buffer = ""
                consume(buffer)
            rc = proc.wait()
            self.emit("log", f"7-Zip exit code: {rc}")
            self.check_cancel()
            if rc != 0:
                raise Problem("failed", f"7-Zip exit code: {rc}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            with self.lock:
                self.proc = None

    def verify(self, exe, first):
        self.check_cancel()
        first = Path(first).resolve()
        if not first.is_file() or not ARCHIVE_RE.search(first.name):
            raise Problem("invalid")
        if first.name.lower().endswith(".7z.001"):
            volumes = parts_for(Path(str(first)[:-4]))
            # 7-Zip itself checks if a trailing volume is missing; detect internal gaps too.
            for i, p in enumerate(volumes, 1):
                if p.name.rsplit(".", 1)[-1] != f"{i:03d}":
                    raise Problem("failed", f"Missing or misnamed volume: {i:03d}")
                self.emit("log", f"{p.name} | {p.stat().st_size:,} bytes")
            self.emit("log", f"Volumes found: {len(volumes)}")
        self.run([exe, "t", "-bsp1", "-bso1", "-bse1", "-sccUTF-8", "-spd", "--", str(first)], "testing")
        return first

    def split(self, exe, source, output, amount, auto):
        self.check_cancel()
        if not str(source).strip() or not str(output).strip():
            raise Problem("invalid")
        source, output = Path(source).resolve(), Path(output).resolve()
        if not (source.is_file() or source.is_dir()) or not output.is_dir() or not source.name:
            raise Problem("invalid")
        if source.is_dir() and (output == source or source in output.parents):
            raise Problem("invalid", "Output must be outside the source folder.")
        archive = output / (source.name + ".7z")
        if archive.exists() or parts_for(archive):
            raise Problem("existing")
        total, count = source_size(source, self.cancel)
        self.check_cancel()
        margin = max(1024 * 1024, count * 1024)
        if shutil.disk_usage(output).free < total + margin:
            raise Problem("space")
        self.emit("log", f"Source size: {total:,} bytes | Volume: {amount:,} bytes")
        self.emit("log", f"Estimated volume count: {max(1, (total + amount - 1)//amount)} (archive overhead not included)")
        self.run([exe, "a", "-t7z", "-mx=0", f"-v{amount}b", "-bsp1", "-bso1", "-bse1", "-sccUTF-8", "-spd", "--", str(archive), "." + os.sep + source.name], "splitting", cwd=source.parent)
        first = Path(str(archive) + ".001")
        if not first.is_file():
            raise Problem("failed", "First volume was not created.")
        volumes = parts_for(archive)
        self.emit("log", f"Created {len(volumes)} volumes")
        if auto:
            self.verify(exe, first)
        return first
