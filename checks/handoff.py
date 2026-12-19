"""Exercise the released CLI with a disposable delivery and recipient folder."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

cli = str(Path(sys.argv[1]).resolve())
env = dict(os.environ, SPLICEWARDEN_LANGUAGE="en", SPLICEWARDEN_OUTPUT="workspace")


def call(*args, success=True):
    r = subprocess.run([cli, *map(str, args)], env=env, capture_output=True, timeout=90)
    assert (r.returncode == 0) == success, (args[0], r.returncode, r.stderr)
    return r.stdout.decode("utf-8")


with tempfile.TemporaryDirectory() as temp:
    base = Path(temp).resolve()
    media = base / "Media test"
    media.mkdir()
    clip = media / "Дубль 01.mov"
    clip.write_bytes(b"reference")
    project = base / "Example.fcpxml"
    root = ET.Element("fcpxml")
    ET.SubElement(ET.SubElement(root, "resources"), "asset", id="r1", name=clip.name, src=clip.as_uri())
    ET.ElementTree(root).write(project, encoding="utf-8")
    original = project.read_bytes()
    report = base / "report.html"
    for expected in [1, 0, 1]:
        if expected == 0:
            clip.unlink()
        elif not clip.exists():
            clip.write_bytes(b"reference")
        result = json.loads(call(project, media))
        assert result["assessment"]["present"] == expected
        assert clip.name in result["html"]
        if not expected:
            assert "Missing from package" in result["html"]
            report.write_text(result["html"],encoding="utf-8")
    assert "Missing from package" in report.read_text(encoding="utf-8")
    assert project.read_bytes() == original
    copy = base / "Recipient"
    shutil.copytree(media, copy)
    manifest = base / "delivery.json"
    manifest.write_text(json.dumps({"version":1,"sha256":{clip.name: hashlib.sha256(clip.read_bytes()).hexdigest()}}),encoding="utf-8")
    assert "Verified 1" in call("-verify",manifest,copy)
    assert "Verified 1" in call("-compare",media,copy)
    receipt = base / "receipt.json"
    call("-receipt",manifest,copy,receipt)
    assert json.loads(call("-read-receipt",manifest,receipt))["files"] == 1
    for change in ("Changed","Missing","Added"):
        item = copy / clip.name
        if change == "Changed":
            item.write_bytes(b"alternate")
        elif change == "Missing":
            item.unlink()
        else:
            item.write_bytes(clip.read_bytes())
            (copy/"extra.mov").touch()
        for flag, source in [("-verify",manifest),("-compare",media)]:
            assert change + ": " in call(flag,source,copy,success=False)
    project.write_text("<fcpxml>",encoding="utf-8")
    call(project,media,success=False)
    assert call("-plan").strip()=="Free"
    dest = base / "new.json"
    call("-manifest",media,dest,success=False)
    assert not dest.exists()
    print("PASS: media present/missing/restored, Unicode, persisted HTML, unchanged input, manifest, SHA-256 differences, receipt, invalid XML, Free")
