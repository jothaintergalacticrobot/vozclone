# SPDX-License-Identifier: GPL-3.0-only
"""Capture installed distribution license evidence; never infer legal clearance."""

import argparse
import ctypes
import importlib.metadata as metadata
import json
import platform
from datetime import datetime, timezone
from pathlib import Path


def inventory():
    packages = []
    for distribution in metadata.distributions():
        info = distribution.metadata
        license_files = [str(file) for file in distribution.files or []
                         if "license" in str(file).lower() or "copying" in str(file).lower()]
        packages.append({"name": info["Name"], "version": distribution.version,
                         "expression": info.get("License-Expression"),
                         "legacy_license": (info.get("License") or "").splitlines()[:3],
                         "classifiers": [c for c in info.get_all("Classifier", []) if c.startswith("License")],
                         "license_files": license_files})
    native = []
    import av
    package = Path(av.__file__).parent
    for folder in (package / ".dylibs", package.parent / "av.libs"):
        for path in folder.glob("*avcodec*"):
            if path.suffix not in (".dylib", ".so", ".dll") and ".so." not in path.name:
                continue
            lib = ctypes.CDLL(str(path))
            lib.avcodec_license.restype = ctypes.c_char_p
            lib.avcodec_configuration.restype = ctypes.c_char_p
            native.append({"library": path.name, "license_reported": lib.avcodec_license().decode(),
                           "configuration": lib.avcodec_configuration().decode()})
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "platform": platform.system(),
            "architecture": platform.machine(), "packages": sorted(packages, key=lambda p: p["name"].lower()),
            "native": native,
            "scope": "Installed metadata and native library reports; not a legal compatibility certification."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(inventory(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
