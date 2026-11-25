"""Downloads DPy from Zenodo and installs the executable in tools/DPy/.

Usage: uv run scripts/install_dpy.py
"""

import io
import platform
import stat
import urllib.request
import zipfile
from pathlib import Path

URL = "https://zenodo.org/api/records/14283946/files/rep_package_DPy.zip/content"
INNER_ZIPS = {
    "Windows": "DPy/DPy-windows-v0.0.7.exe.zip",
    "Linux": "DPy/DPy-ubuntu-v0.0.7.zip",
    "Darwin": "DPy/DPy-macos-v0.0.7.zip",
}
DEST = Path(__file__).resolve().parents[1] / "tools" / "DPy"


def main() -> None:
    inner_name = INNER_ZIPS[platform.system()]
    print(f"Downloading {URL} (~108 MB)...")
    with urllib.request.urlopen(URL) as resp:
        package = zipfile.ZipFile(io.BytesIO(resp.read()))

    inner = zipfile.ZipFile(io.BytesIO(package.read(inner_name)))
    DEST.mkdir(parents=True, exist_ok=True)
    for member in inner.infolist():
        name = Path(member.filename).name
        if member.is_dir() or name not in ("DPy", "DPy.exe"):
            continue
        exe = DEST / name
        exe.write_bytes(inner.read(member))
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
        print(f"DPy installed at {exe}")
        return
    raise RuntimeError(f"Executable not found in {inner_name}")


if __name__ == "__main__":
    main()
