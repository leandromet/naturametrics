"""The settings baked into the pages at build time must match the live service's.

serve.py serves the site built in the image, so a value changed only in
cloudbuild.yaml would reach the server and not the pages.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_dockerfile_settings_match_cloudbuild():
    docker = dict(re.findall(r"\b(NM_\w+)=(\S+)", (ROOT / "Dockerfile").read_text()))
    build = dict(re.findall(r"\b(NM_\w+)=([^,\s\"']+)", (ROOT / "cloudbuild.yaml").read_text()))
    assert docker, "no page settings found in the Dockerfile"
    assert docker == {k: build.get(k) for k in docker}
