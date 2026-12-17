"""Version consistency: one version everywhere, documented in the changelog."""
import re
from pathlib import Path

from psr_sim import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)


def test_package_xml_versions_match():
    for path in ("ros_ws/src/psr_hero/package.xml", "kit/exercises/package.xml"):
        text = (ROOT / path).read_text()
        assert f"<version>{__version__}</version>" in text, path


def test_changelog_has_the_version():
    assert f"## [{__version__}]" in (ROOT / "CHANGELOG.md").read_text()


def test_citation_has_the_version():
    assert f"version: {__version__}" in (ROOT / "CITATION.cff").read_text()


def test_no_reference_solutions_shipped():
    scripts = ROOT / "ros_ws" / "src" / "psr_hero" / "scripts"
    for game in ("ctf", "sumo", "soccer"):
        assert not (scripts / f"{game}_example.py").exists()
        assert (scripts / f"{game}_baseline.py").exists()
