"""Build Windows x64 package after build_windows.ps1 and build_browser.py.

Put python-3.14.11-embed-amd64.zip in work/, install the requirements with
--target work/vendor --no-compile, and run this file on Windows.
"""
import base64
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
OUT = ROOT / "dist"
VERSION = "0.5.7"
CSC = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
APP = """app.py appearance.js bank.js bilingual.py grounding.py history.js index.html
lectures.json local_engine.py mt_files.json pcm.js providers.py provision.py question_bank.py
setup_local.py slide.py study.js ui.css ui.js""".split()
DEPS = """et_xmlfile-2.0.0 defusedxml-0.7.1 pillow-13.0.0 openpyxl-3.1.5
pypdfium2-5.15.2 xlrd-2.0.2""".split()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified(path, expected):
    if digest(path) != expected:
        raise ValueError("Unexpected SHA256: " + path.name)
    return ZipFile(path)


def pack(payload, launcher, vendor):
    with ZipFile(payload, "w", ZIP_DEFLATED, compresslevel=5) as z:
        def add(name, data):
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(name)
            z.writestr("Lyra-Beta/" + name, data)

        for name in ("LICENSE.md", "README.md", "THIRD_PARTY.md"):
            add(name, (ROOT / name).read_bytes())
        add("VERSION.txt", (VERSION + "\n").encode())
        add("Lyra.exe", launcher.read_bytes())
        for name in APP:
            data = (ROOT / "app" / name).read_bytes()
            if name == "index.html":
                data = data.replace(b"<body>", b"<body data-lite>")
            add("app/" + name, data)
        for name in ("SlideRead.exe", "Lyra.Study.exe"):
            add("app/desktop/" + name, (ROOT / "app/desktop" / name).read_bytes())
        with verified(WORK / "webview.nupkg",
                      "5ea526bbd728adda0da4d31219267e96460494a427e4894c4e09d9f320f4b9aa") as sdk:
            for entry in ("lib/net462/Microsoft.Web.WebView2.Core.dll",
                          "lib/net462/Microsoft.Web.WebView2.WinForms.dll",
                          "runtimes/win-x64/native/WebView2Loader.dll", "LICENSE.txt", "NOTICE.txt"):
                add("app/desktop/" + Path(entry).name, sdk.read(entry))
        with verified(WORK / "python-3.14.11-embed-amd64.zip",
                      "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964") as runtime:
            for name in runtime.namelist():
                if name != "python314._pth":
                    add("runtime/" + name, runtime.read(name))
            add("runtime/python314._pth", b"python314.zip\r\n.\r\n..\\app\r\n")
        for dep in DEPS:
            with (vendor / (dep + ".dist-info") / "RECORD").open(encoding="utf8") as fp:
                for name, signature, _ in csv.reader(fp):
                    if name.startswith(("../", "pypdfium2_cli/")) or name.endswith(("/RECORD", ".pyc", "/direct_url.json")):
                        continue
                    path = (vendor / name).resolve()
                    if not path.is_relative_to(vendor):
                        raise ValueError(name)
                    data = path.read_bytes()
                    checksum = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
                    if signature != "sha256=" + checksum:
                        raise ValueError("Wheel record mismatch: " + name)
                    add("app/vendor/" + name, data)
    with ZipFile(payload) as archive:
        if archive.testzip() or len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("Payload integrity check failed")


def build():
    OUT.mkdir(exist_ok=True)
    browser = OUT / f"Lyra-{VERSION}-Browser.zip"
    setup = OUT / f"Lyra-{VERSION}-win-x64-Setup.exe"
    csc = [str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/codepage:65001",
           "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll"]
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)
        launcher = path / "Lyra.exe"
        payload = path / "payload.zip"
        subprocess.run(csc + ["/out:" + str(launcher), str(ROOT / "tools/Portable.cs")], check=True)
        pack(payload, launcher, (WORK / "vendor").resolve())
        subprocess.run(csc + ["/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                              "/resource:" + str(payload) + ",bundle.zip", "/out:" + str(setup),
                              str(ROOT / "tools/LiteSetup.cs")], check=True)
    lines = [digest(f) + "  " + f.name for f in (browser, setup)]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", "ascii", newline="\n")
    print(*lines, sep="\n")


if __name__ == "__main__":
    build()
