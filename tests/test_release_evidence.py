"""The release evidence lists what is not finished."""
import release_evidence as release
import samd

DATA = samd.load()
SOUP = [{"id": "SOUP-900", "name": "Alpha", "version": "1.0"},
        {"id": "SOUP-901", "name": "Beta", "version": "2.0"},
        {"id": "SOUP-902", "name": "Gamma", "version": "3.0"}]
SBOM = {"components": [{"name": "alpha", "version": "1.0"}, {"name": "beta", "version": "2.1"},
                       {"name": "delta", "version": "4.0"}]}


def test_soup_list_is_compared_with_the_sbom():
    points = dict(release.soup_points(SOUP, SBOM))
    assert points.keys() == {"SOUP-901", "SOUP-902", "SBOM"}
    assert "version 2.1 is installed" in points["SOUP-901"]
    assert "not in the demonstration" in points["SOUP-902"]
    assert "delta 4.0" in points["SBOM"]


def test_open_points_contain_undecided_findings_and_issues():
    findings = [{"id": f"GAP-90{n}", "title": "A gap", "decision": decision}
                for n, decision in enumerate(["open", "accepted", "rejected", "closed"])]
    issues = [{"number": 7, "title": "An anomaly"}, {"number": 8, "title": "A PR", "pull_request": {}}]
    sources = [source for source, _ in release.open_points(DATA, findings, issues, {"components": []})]
    assert "GAP-900" in sources and "GAP-901" in sources and "Issue 7" in sources
    assert not {"GAP-902", "GAP-903", "Issue 8", "GitHub"} & set(sources)


def test_missing_issue_list_is_an_open_point():
    assert ["GitHub", "The open issues were not read."] in release.open_points(
        DATA, [], None, {"components": []})
