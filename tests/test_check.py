"""End-to-end tests: build a small repository, run the CLI, read the report."""

from pathlib import Path

import pytest

from tracebind.cli import main

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "library-lending"
REVIEWED = 'reviewed_by: "@r", reviewed_at: 2026-12-01'


@pytest.fixture
def repo(tmp_path, capsys):
    return Repo(tmp_path, capsys)


class Repo:
    def __init__(self, root, capsys):
        self.root, self.capsys = root, capsys

    def write(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, str):
            content = content.encode()
        target.write_bytes(content)

    def artifact(self, id_, kind="requirement", status="draft", extra="", path=None):
        self.write(
            path or f"trace/{id_}.md",
            f"---\nid: {id_}\nkind: {kind}\ntitle: T\nstatus: {status}\n{extra}\n---\n",
        )

    def check(self):
        code = main(["check", str(self.root)])
        out, self.err = self.capsys.readouterr()
        self.out = out
        findings = [
            tuple(line.split(None, 3))
            for line in out.splitlines()
            if line.startswith(("ERROR ", "WARN "))
        ]
        return code, findings

    def rules(self):
        return [(f[0], f[1], f[2]) for f in self.check()[1]]


def test_example_matches_expected_report(capsys):
    assert main(["check", str(EXAMPLE)]) == 1
    expected = (EXAMPLE / "expected-report.txt").read_text().split("\n", 1)[1]
    assert capsys.readouterr().out == expected


def test_clean_repository_exits_zero(repo):
    repo.artifact("REQ-1", status="approved")
    repo.write("src/a.js", "// @trace implements REQ-1\n")
    repo.write("tests/a.sql", "-- @trace verifies REQ-1\n")
    assert repo.check() == (0, [])
    assert "1 requirement (1 approved) | verified 1/1 (100%)" in repo.out


def test_warnings_alone_exit_zero(repo):
    repo.artifact("FOO-1")
    assert repo.check()[0] == 0
    assert repo.rules() == [("WARN", "id-prefix", "FOO-1")]


def test_empty_repository_is_noted(repo):
    assert repo.check() == (0, [])
    assert "no artifact files matched" in repo.err
    assert "verified 0/0 (n/a)" in repo.out


@pytest.mark.parametrize(
    "content, message",
    [
        ("# No front matter\n", "does not start with"),
        ("---\nid: REQ-1\n", "no closing"),
        ("---\nid: [\n---\n", "invalid YAML"),
        ("---\nid: REQ-1\nid: REQ-2\n---\n", "duplicate key"),
        ("---\na: &x [1]\nb: *x\n---\n", "aliases are not supported"),
        ("---\n" + "[" * 5000 + "\n---\n", "invalid YAML"),
        ("---\n---\n", "is not of type 'object'"),
        (b"---\nid: \xff\n---\n", "not valid UTF-8"),
        ("---\nid: REQ-1\nkind: requirement\nstatus: draft\n---\n", "'title'"),
    ],
)
def test_malformed_artifact_is_a_schema_error(repo, content, message):
    repo.write("trace/bad.md", content)
    code, findings = repo.check()
    assert code == 1
    assert {f[1] for f in findings} == {"schema"}
    assert findings[0][2] == "trace/bad.md"
    assert message in repo.out


def test_bom_and_crlf_are_accepted(repo):
    text = "---\nid: REQ-1\nkind: requirement\ntitle: T\nstatus: draft\n---\n"
    repo.write("trace/a.md", b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode())
    assert repo.check() == (0, [])


def test_unique_id(repo):
    repo.artifact("REQ-1", path="trace/a.md")
    repo.artifact("REQ-1", path="trace/b.md")
    assert repo.rules() == [("ERROR", "unique-id", "REQ-1")]
    assert "trace/a.md, trace/b.md" in repo.out


def test_dangling_links_from_artifacts_and_tags(repo):
    repo.artifact("REQ-1", extra="links: [{rel: refines, to: GOAL-9}]")
    repo.write("src/a.py", "\n# @trace implements REQ-1, REQ-8\n")
    assert repo.rules() == [
        ("ERROR", "dangling-link", "REQ-1"),
        ("ERROR", "dangling-link", "src/a.py:2"),
    ]


def test_schema_error_does_not_cascade_into_dangling_links(repo):
    repo.artifact("GOAL-1", kind="goal", extra="owner: someone")
    repo.artifact("REQ-1", extra="links: [{rel: refines, to: GOAL-1}]")
    assert [r[1] for r in repo.rules()] == ["schema"]


def test_only_decisions_and_designs_can_satisfy(repo):
    repo.artifact("REQ-1", status="approved")
    repo.write("tests/t.py", "# @trace verifies REQ-1\n")
    link = "links: [{rel: satisfies, to: REQ-1}]"
    repo.artifact("RISK-1", kind="risk", extra=link)
    assert repo.rules() == [("WARN", "require-implementation", "REQ-1")]
    repo.artifact("DES-1", kind="design", extra=link)
    assert repo.rules() == []


@pytest.mark.parametrize("origin", ["ai-assisted", "ai-generated"])
@pytest.mark.parametrize(
    "review, status, blocked",
    [
        ("", "approved", True),
        (', reviewed_by: "@r"', "approved", True),
        (', reviewed_by: " ", reviewed_at: 2026-12-01', "approved", True),
        (', reviewed_by: "@r", reviewed_at: 2026-13-01', "approved", True),
        (f", {REVIEWED}", "approved", False),
        ("", "draft", False),
    ],
)
def test_ai_review_gate(repo, origin, review, status, blocked):
    repo.artifact(
        "GOAL-1", "goal", status, f"provenance: {{origin: {origin}{review}}}"
    )
    assert ("ERROR", "ai-review-gate", "GOAL-1") in repo.rules() or not blocked
    if not blocked:
        assert repo.rules() == []


def test_stale_link(repo):
    repo.artifact("GOAL-1", kind="goal", status="deprecated")
    repo.artifact("REQ-1", extra="links: [{rel: refines, to: GOAL-1}]")
    assert repo.rules() == [("WARN", "stale-link", "REQ-1")]


def test_supersede(repo):
    repo.artifact("ADR-1", kind="decision", status="superseded")
    assert repo.rules() == [("WARN", "supersede-consistency", "ADR-1")]
    repo.artifact(
        "ADR-2", kind="decision", extra="links: [{rel: supersedes, to: ADR-1}]"
    )
    assert repo.rules() == []


def test_config_overrides(repo):
    repo.write(
        "tracebind.yaml",
        "version: 0.1\n"
        "artifacts: [docs/*.md]\n"
        "exclude: [docs/README.md, src/vendor]\n"
        "prefixes: {requirement: STORY}\n"
        "rules: {require-verification: off, require-implementation: error}\n",
    )
    repo.artifact("STORY-1", status="approved", path="docs/s.md")
    repo.artifact("STORY-2", path="docs/nested/ignored.md")
    repo.write("docs/README.md", "not an artifact")
    repo.write("src/vendor/lib/x.py", "# @trace implements STORY-1\n")
    assert repo.rules() == [("ERROR", "require-implementation", "STORY-1")]


@pytest.mark.parametrize(
    "config, message",
    [
        ("version: '9'\n", "version"),
        ("version: '0.1'\nrules: {nope: error}\n", "nope"),
        ("version: '0.1'\ncode: ['../**']\n", "inside the repository"),
        ("version: '0.1'\ncode: ['/etc/*']\n", "inside the repository"),
        ("", "object"),
    ],
)
def test_bad_config_exits_two(repo, config, message):
    repo.write("tracebind.yaml", config)
    assert repo.check()[0] == 2
    assert message in repo.err
    assert repo.out == ""


def test_missing_directory_exits_two(tmp_path, capsys):
    assert main(["check", str(tmp_path / "missing")]) == 2
    assert "missing" in capsys.readouterr().err


def test_symlinks_are_not_followed(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "x.md").write_text("secret")
    repo.artifact("REQ-1")
    try:
        (repo.root / "trace" / "file.md").symlink_to(outside / "x.md")
        (repo.root / "trace" / "dir").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symbolic links are not available")
    assert repo.check() == (0, [])


def test_binary_files_are_not_scanned(repo):
    repo.write("src/a.pyc", b"\0\0 @trace implements REQ-9\n")
    assert repo.check() == (0, [])


def test_control_characters_are_escaped(repo):
    repo.write("trace/a.md", '---\nid: "x\\n::error::\\e[31m"\n---\n')
    repo.check()
    assert "\x1b" not in repo.out
    assert "\n::error::" not in repo.out


def test_ids_sort_naturally_and_gaps_never_round_to_100(repo):
    for n in range(1, 301):
        repo.artifact(f"REQ-{n}", status="approved")
    ids = ", ".join(f"REQ-{n}" for n in range(1, 301) if n not in (2, 10))
    repo.write("tests/t.py", f"# @trace verifies {ids}\n")
    verification = [r for r in repo.rules() if r[1] == "require-verification"]
    assert [r[2] for r in verification] == ["REQ-2", "REQ-10"]
    assert "verified 298/300 (99%)" in repo.out


def test_very_long_id_number_is_reported(repo):
    # Python 3.11+ refuses int() on strings of more than 4300 digits.
    long_id = "REQ-" + "1" * 5000
    for id_ in (long_id, "REQ-2"):
        repo.artifact(id_, status="approved", path=f"trace/{len(id_)}.md")
    subjects = [r[2] for r in repo.rules() if r[1] == "require-verification"]
    assert subjects == ["REQ-2", long_id]
