"""Authoring standards for the fork-only TARS skills in docker/tars/skills/.

tests/skills/test_authoring_standards.py covers skills/ and optional-skills/ only; these
skills ship to the gateway by scripts/tars_setup.ps1 and need the same bar.
"""
import re
from pathlib import Path

import pytest
import hermes_yaml as yaml

from agent.skill_utils import SKILL_PROMPT_DESC_LIMIT

REPO = Path(__file__).resolve().parents[2]
TARS_SKILLS = REPO / "docker" / "tars" / "skills"
SECTIONS = ("When to Use", "Prerequisites", "Procedure", "Pitfalls", "Verification")
ASSET_REF = re.compile(r"`(?:[\w./-]*/)?((?:scripts|references|templates)/[\w./-]+)`")


def _skills():
    return sorted(TARS_SKILLS.glob("*/SKILL.md"))


def _load(p: Path):
    content = p.read_text(encoding="utf-8")
    assert content.startswith("---"), f"{p}: SKILL.md must start with ---"
    end = re.search(r"\n---\s*\n", content[3:])
    assert end, f"{p}: unclosed frontmatter"
    return yaml.safe_load(content[3 : end.start() + 3]), content


def _params():
    return [pytest.param(p, id=p.parent.name) for p in _skills()]


def test_tars_skills_exist():
    assert _skills()


@pytest.mark.parametrize("p", _params())
def test_frontmatter_and_description(p):
    fm, _ = _load(p)
    for field in ("name", "description", "version", "author", "license", "platforms"):
        assert field in fm, f"{p.parent.name}: missing {field}"
    assert fm["name"] == p.parent.name
    assert (fm.get("metadata") or {}).get("hermes", {}).get("tags")
    desc = str(fm["description"])
    assert len(desc) <= SKILL_PROMPT_DESC_LIMIT, f"{p.parent.name}: description {len(desc)} chars"
    assert desc.rstrip().endswith(".")


@pytest.mark.parametrize("p", _params())
def test_related_skills_resolve(p):
    fm, _ = _load(p)
    known = {s.parent.name for tree in ("skills", "optional-skills") for s in (REPO / tree).glob("**/SKILL.md")}
    known |= {s.parent.name for s in _skills()}
    related = (fm.get("metadata") or {}).get("hermes", {}).get("related_skills") or []
    assert not [r for r in related if r not in known]


@pytest.mark.parametrize("p", _params())
def test_modern_sections_in_order(p):
    _, content = _load(p)
    heads = re.findall(r"^##\s+(.+?)\s*$", content, re.M)
    positions = []
    for section in SECTIONS:
        hits = [i for i, h in enumerate(heads) if h.startswith(section)]
        assert hits, f"{p.parent.name}: missing ## {section}"
        positions.append(hits[0])
    assert positions == sorted(positions), f"{p.parent.name}: sections out of order: {heads}"


@pytest.mark.parametrize("p", _params())
def test_referenced_assets_ship_with_the_skill(p):
    _, content = _load(p)
    missing = [ref for ref in ASSET_REF.findall(content) if not (p.parent / ref).exists()]
    assert not missing, f"{p.parent.name}: referenced but not shipped: {missing}"


@pytest.mark.parametrize("p", _params())
def test_container_paths_are_gated_to_linux(p):
    fm, content = _load(p)
    if "/opt/data/" in content:
        assert fm["platforms"] == ["linux"], f"{p.parent.name}: uses /opt/data/ but platforms={fm['platforms']}"
