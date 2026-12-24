import json
from pathlib import Path

CELLS = json.loads(Path("train.ipynb").read_text())["cells"]
CODE = "\n".join("".join(cell["source"]) for cell in CELLS if cell["cell_type"] == "code")


def test_training_never_opens_the_test_set():
    assert "train" in CODE and "validation" in CODE
    assert "test_set" not in CODE and "alerts.json" not in CODE and "answers/" not in CODE
