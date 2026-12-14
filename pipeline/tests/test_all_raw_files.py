import json
from pathlib import Path

import pytest
import yaml

from normalize import normalize

# Runs the real mappings over every raw file, so a typo in a mapping or a
# change to normalize.py that breaks some objects (not just the hand-picked
# ones in the other tests) fails here, before the nightly run loads anything.

pipeline_dir = Path(__file__).parent.parent
raw_root = pipeline_dir.parent / "data" / "raw"

IMAGE_FIELDS = ["image_large", "image_small", "image_base"]


@pytest.mark.parametrize("museum", ["met", "princeton"])
def test_every_raw_file_normalizes_cleanly(museum):
    raw_paths = sorted((raw_root / museum).glob("*.json"))
    if not raw_paths:
        pytest.skip(f"no raw {museum} files; run harvest_{museum}.py first")

    mapping = yaml.safe_load((pipeline_dir / "mappings" / f"{museum}.yaml").read_text())

    problems = []
    for path in raw_paths:
        try:
            record = normalize(json.loads(path.read_text()), mapping)
        except Exception as err:
            problems.append(f"{path.name}: normalize raised {err!r}")
            continue

        # The file is named after the museum's ID, so the two must agree
        if record["id"] != f"{museum}-{path.stem}":
            problems.append(f"{path.name}: id is {record['id']!r}")
        if record.get("museum") != museum:
            problems.append(f"{path.name}: museum is {record.get('museum')!r}")

        # Every object needs a heading, and a link back to the source record
        if not record.get("title"):
            problems.append(f"{path.name}: no title")
        if not record.get("url"):
            problems.append(f"{path.name}: no source url")

        # Rights: only open-access objects may have image links
        if not record.get("public_domain"):
            for field in IMAGE_FIELDS:
                if record.get(field):
                    problems.append(f"{path.name}: {field} set but not public domain")

        # A missing value must give None, not the text "None" inside a link
        for field, value in record.items():
            if isinstance(value, str) and value.startswith("http") and "None" in value:
                problems.append(f"{path.name}: {field} contains 'None': {value}")

    # Show at most 20, so one broken mapping doesn't print thousands of lines
    assert not problems, f"{len(problems)} problems:\n" + "\n".join(problems[:20])
