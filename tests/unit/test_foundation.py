"""Checks that the Day 1 foundation stays intact."""

import re
import shutil
import subprocess
from importlib.metadata import version
from pathlib import Path

import pytest

import app

ROOT = Path(__file__).resolve().parents[2]

CATEGORIES = [
    "Quantity",
    "Unit price",
    "Currency",
    "Total value",
    "Date",
    "Missing required fields",
    "Product identifier/description",
    "Weight/package count",
]

LABELS = [
    "Documents compared",
    "Fields",
    "Clean example",
    "Mismatch example",
    "Deterministic vs contextual",
    "Missing data",
    "Possible false positives",
]


def discrepancy_sections() -> dict[str, str]:
    """Map each numbered heading in the definitions file to its body."""
    text = (ROOT / "docs" / "discrepancy-types.md").read_text(encoding="utf-8")
    parts = re.split(r"^## \d+\. (.+)$", text, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def is_ignored(path: str) -> bool:
    git = shutil.which("git")
    if git is None:
        pytest.fail("Git is required to run this test")
    result = subprocess.run([git, "check-ignore", "-q", path], cwd=ROOT, check=False)
    assert result.returncode in (0, 1), "git check-ignore failed"
    return result.returncode == 0


def test_package_version_matches_project_metadata() -> None:
    assert app.__version__ == version("tradeguard-intelligence")


def test_exactly_the_eight_categories_are_defined() -> None:
    assert list(discrepancy_sections()) == CATEGORIES


@pytest.mark.parametrize("category", CATEGORIES)
def test_category_is_fully_described(category: str) -> None:
    body = discrepancy_sections()[category]
    for label in LABELS:
        assert re.search(rf"^- \*\*{label}:\*\* \S", body, flags=re.MULTILINE), label


@pytest.mark.parametrize("path", [".env", ".env.local", "data/raw/file.csv"])
def test_private_files_are_ignored(path: str) -> None:
    assert is_ignored(path)


def test_env_example_can_be_committed() -> None:
    assert not is_ignored(".env.example")


def test_env_example_holds_only_placeholders_for_secrets() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    pairs = [line.split("=", 1) for line in lines if line and line[0] != "#"]
    secrets = {
        name: value
        for name, value in pairs
        if re.search("KEY|SECRET|TOKEN|PASSWORD", name)
    }
    assert secrets, "expected the database password placeholders"
    assert set(secrets.values()) == {"change-me"}
