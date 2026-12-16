"""Startet die Deno-Tests für die Mail-Funktion "neue-bewertung" (tests/neue_bewertung_test.ts).

Braucht Deno (https://deno.com). Auf GitHub wird es automatisch installiert,
lokal wird der Test übersprungen, falls Deno fehlt.
"""
import os
import shutil
import subprocess

import pytest

from conftest import ORDNER


def test_mail_bei_neuer_bewertung():
    deno = shutil.which("deno")
    if not deno:
        if os.environ.get("CI"):
            pytest.fail("Deno fehlt auf GitHub, siehe .github/workflows/tests.yml")
        pytest.skip("Deno ist nicht installiert")
    erg = subprocess.run([deno, "test", "--allow-env", "--no-check=remote", "tests/neue_bewertung_test.ts"],
                         capture_output=True, text=True, cwd=ORDNER, timeout=120)
    assert erg.returncode == 0, erg.stdout + erg.stderr
