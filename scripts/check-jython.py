#!/usr/bin/env python3
"""Compiles every Ignition script with Jython 2.7, the Python that Ignition runs.

ign-lint reads scripts as Python 3, so it accepts code such as f-strings that the gateway rejects.
Covers script libraries and the scripts inside view, tag and UDT JSON.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import jdk4py

VERSION = "2.7.5"
SHA256 = "82355253a7f29f5d6008011c978c4ceced30aaf839130ab43892d1bdecb5888c"
URL = f"https://repo1.maven.org/maven2/org/python/jython-standalone/{VERSION}/jython-standalone-{VERSION}.jar"
SCRIPT_KEYS = {"script", "code", "eventScript"}

COMPILE = """
import io, json, sys
failed = 0
for name, offset, source in json.load(io.open(sys.argv[1], encoding='utf-8')):
    try:
        compile(source, name, 'exec')
    except SyntaxError as e:
        failed = 1
        line = (e.lineno or 1) - offset
        print('%s: line %d: %s' % (name.encode('utf-8'), line, e.msg))
sys.exit(failed)
"""


def jython_jar() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "check-jython"
    jar = cache / f"jython-standalone-{VERSION}.jar"
    if not jar.exists():
        cache.mkdir(parents=True, exist_ok=True)
        part = jar.with_suffix(f".{os.getpid()}")
        with urllib.request.urlopen(URL, timeout=60) as response:
            part.write_bytes(response.read())
        part.replace(jar)
    if hashlib.sha256(jar.read_bytes()).hexdigest() != SHA256:
        jar.unlink()
        sys.exit(f"{jar} has the wrong checksum and was removed. Run this again.")
    return jar


def embedded(node, path=""):
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, value in items:
        here = f"{path}.{key}" if path else str(key)
        if key in SCRIPT_KEYS and isinstance(value, str):
            if value.strip():
                yield here, value
        else:
            yield from embedded(value, here)


def tracked(*patterns: str) -> list[str]:
    out = subprocess.check_output(["git", "ls-files", "-z", "--", *patterns], text=True)
    return [name for name in out.split("\0") if name]


def main() -> int:
    sources = [(name, 0, Path(name).read_text(encoding="utf-8")) for name in tracked("*/ignition/script-python/*.py")]
    libraries = len(sources)
    for name in tracked("*.json"):
        for where, body in embedded(json.loads(Path(name).read_text(encoding="utf-8-sig"))):
            # Ignition stores these as an indented function body.
            if body[0] not in " \t":
                body = "\n".join(f"\t{line}" for line in body.split("\n"))
            sources.append((f"{name}: {where}", 1, f"def script():\n{body}\n"))

    if not libraries or len(sources) == libraries:
        sys.exit("Found no scripts to check, so the layout or this script is wrong.")

    with tempfile.TemporaryDirectory() as tmp:
        batch = Path(tmp) / "scripts.json"
        batch.write_text(json.dumps(sources), encoding="utf-8")
        status = subprocess.call([str(jdk4py.JAVA), "-jar", str(jython_jar()), "-c", COMPILE, str(batch)])

    print(f"Jython {VERSION}: {libraries} libraries, {len(sources) - libraries} embedded scripts checked")
    return status


if __name__ == "__main__":
    sys.exit(main())
