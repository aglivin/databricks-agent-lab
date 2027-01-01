import importlib.util
import json
import re
import xml.etree.ElementTree as ET
from itertools import combinations
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIAGRAMS = ROOT / "docs" / "diagrams"
SPECS = sorted((DIAGRAMS / "specs").glob("*.json"))
SVGS = sorted((ROOT / "docs").rglob("*.svg"))
READMES = [ROOT / "README.md", ROOT / "01-build-test-deploy-agent" / "README.md"]
STYLE = json.loads((DIAGRAMS / "style.json").read_text())
PHONE_WIDTH = 370
REPO_LINK = re.compile(r"^(?:blob|tree)/main/([^#?]+)(?:#(.+))?$")

module_spec = importlib.util.spec_from_file_location("build", DIAGRAMS / "build.py")
build = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(build)


def anchors(path: Path) -> set[str]:
    titles = re.findall(r"^#{1,6} (.+)$", path.read_text(), flags=re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}


def assert_target(path: Path, anchor: str | None) -> None:
    assert path.exists(), path
    if anchor:
        assert anchor in anchors(path), f"{path}#{anchor}"


def test_there_are_three_diagrams_and_a_banner():
    assert [spec.stem for spec in SPECS] == ["agent", "databricks", "evaluation"]
    assert (ROOT / "docs" / "assets" / "banner.svg") in SVGS


@pytest.mark.parametrize("svg", SVGS, ids=lambda path: path.name)
def test_svg_parses(svg):
    assert ET.parse(svg).getroot().tag.endswith("svg")


@pytest.mark.parametrize("svg", SVGS, ids=lambda path: path.name)
def test_svg_links_open_in_the_top_window(svg):
    content = svg.read_text()
    assert "_blank" not in content
    assert content.count("<a href=") == content.count('target="_top"')


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_boxes_do_not_overlap(path):
    for first, second in combinations(json.loads(path.read_text())["nodes"], 2):
        apart = (
            first["x"] + first["w"] <= second["x"]
            or second["x"] + second["w"] <= first["x"]
            or first["y"] + first["h"] <= second["y"]
            or second["y"] + second["h"] <= first["y"]
        )
        assert apart, f"{first['id']} overlaps {second['id']}"


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_subtitles_stay_readable_on_a_phone(path):
    width = json.loads(path.read_text())["width"]
    assert STYLE["fonts"]["subtitle"] * PHONE_WIDTH / width >= 11


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_diagram_links_exist_in_the_repo(path):
    for node in json.loads(path.read_text())["nodes"]:
        match = REPO_LINK.match(node["href"])
        assert match, node["href"]
        assert_target(ROOT / match[1], match[2])


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_text_fits_boxes_and_boxes_fit_the_card(path):
    spec = json.loads(path.read_text())
    for node in spec["nodes"]:
        fitted = build.fit_node(node, STYLE)
        assert fitted["w"] == node["w"], node["id"]
        assert fitted["title_size"] == STYLE["fonts"]["title"], node["id"]
        assert fitted["sub_size"] == STYLE["fonts"]["subtitle"], node["id"]
        assert node["x"] + node["w"] <= spec["width"], node["id"]
        assert node["y"] + node["h"] <= spec["height"], node["id"]


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_committed_svg_matches_its_spec(path):
    expected = build.build(json.loads(path.read_text()), STYLE)
    assert (DIAGRAMS / f"{path.stem}.svg").read_text() == expected


def test_banner_text_fits():
    root = ET.parse(ROOT / "docs" / "assets" / "banner.svg").getroot()
    width = float(root.get("viewBox").split()[2])
    for text in root.iter("{http://www.w3.org/2000/svg}text"):
        length = STYLE["fonts"]["char_width"] * float(text.get("font-size")) * len(text.text)
        assert float(text.get("x")) + length <= width, text.text


@pytest.mark.parametrize("readme", READMES, ids=lambda path: path.parent.name)
def test_readme_relative_links_exist(readme):
    links = re.findall(r"\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\"", readme.read_text())
    for link in (first or second for first, second in links):
        if link.startswith("http"):
            continue
        target, _, anchor = link.partition("#")
        path = (readme.parent / target.split("?")[0]).resolve() if target else readme
        assert_target(path, anchor or None)
