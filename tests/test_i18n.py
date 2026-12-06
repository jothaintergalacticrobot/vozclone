# SPDX-License-Identifier: GPL-3.0-only
"""La interfaz tiene tres idiomas: toda cadena inglesa debe tener su versión catalana."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

I18N = Path(__file__).resolve().parents[1] / "src/vozclone/web/static/i18n.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js no está instalado")

SCRIPT = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const block = (n) => eval('(' + src.match(new RegExp('const ' + n + ' = (\\{[\\s\\S]*?\\n\\});'))[1] + ')');
const EN = block('EN'), CA = block('CA');
const missing = Object.keys(EN).filter((k) => !(k in CA) && !(k.trim() in CA));
console.log(JSON.stringify({ missing, en: Object.keys(EN).length, ca: Object.keys(CA).length }));
"""


def test_every_english_string_has_a_catalan_translation():
    out = subprocess.run(["node", "-e", SCRIPT, str(I18N)], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    assert data["missing"] == [] and data["ca"] >= data["en"]


def test_i18n_file_is_valid_javascript():
    subprocess.run(["node", "--check", str(I18N)], check=True)
