"""Generate code_churn_metrics.tsv for Code Churn (Java) from git history + optional JaCoCo context."""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


OUT = Path(r"d:\Java\code_churn_metrics.tsv")
DEFAULT_REPO = Path(r"d:\Java\commons-lang")
DEFAULT_JACOCO = Path(r"d:\Java\commons-lang\target\site\jacoco\jacoco.xml")
PET_REPO = Path(r"d:\Java\spring-petclinic")
PET_JACOCO = Path(r"d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml")


def run_git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout}")
    return r.stdout


def parse_numstat(s: str) -> tuple[int, int, int, int]:
    """Returns files_touched, insertions, deletions, commit_blocks (non-empty numstat lines group)."""
    insertions = deletions = files = 0
    for line in s.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            files += 1
            insertions += int(parts[0])
            deletions += int(parts[1])
    return files, insertions, deletions, insertions + deletions


def root_line_pct_from_jacoco(path: Path) -> tuple[float | None, str]:
    if not path.is_file():
        return None, f"(no file at {path})"
    root = ET.parse(path).getroot()
    if root.tag != "report":
        return None, "invalid XML"
    for c in root.findall("counter"):
        if c.get("type") == "LINE":
            m, cv = int(c.get("missed", "0")), int(c.get("covered", "0"))
            t = m + cv
            return (100.0 * cv / t if t else None), f"LINE missed={m} covered={cv}"
    return None, "no LINE counter"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    ap.add_argument("--since", type=str, default="30 days ago", help='git log --since, e.g. "30 days ago"')
    ap.add_argument("--jacoco", type=Path, default=DEFAULT_JACOCO, help="Optional JaCoCo XML for coverage context")
    ap.add_argument("--output", type=Path, default=OUT)
    args = ap.parse_args()

    repo = args.repo.resolve()
    if not (repo / ".git").exists() and not (repo / ".git").is_file():
        raise SystemExit(f"Not a git checkout: {repo} (expected .git)")

    since = args.since
    # --- git aggregates ---
    log_oneline = run_git(repo, "log", f"--since={since}", "--oneline")
    commits = len([x for x in log_oneline.splitlines() if x.strip()])

    numstat = run_git(repo, "log", f"--since={since}", "--pretty=tformat:", "--numstat")
    files_touch, ins, dels, churn_lines = parse_numstat(numstat)
    net_lines = ins - dels

    authors_raw = run_git(repo, "log", f"--since={since}", "--format=%ae")
    authors = sorted(set(a.strip() for a in authors_raw.splitlines() if a.strip()))
    n_authors = len(authors)

    name_only = run_git(repo, "log", f"--since={since}", "--name-only", "--pretty=format:")
    path_counts: Counter[str] = Counter()
    for line in name_only.splitlines():
        p = line.strip()
        if p:
            path_counts[p] += 1
    top_changed = path_counts.most_common(8)
    unique_paths = len(path_counts)

    java_changed = sum(1 for p in path_counts if p.endswith(".java"))
    test_hits = [p for p in path_counts if re.search(r"(/test/|Test\.java|Tests\.java|IT\.java)", p, re.I)]

    # Simple composite churn score (documented proxy — tune per org)
    # numstat_rows = sum of per-file diff lines across all commits in window (same file may repeat)
    churn_score = commits + (churn_lines / 100.0) + unique_paths + 2 * java_changed

    line_pct, line_note = root_line_pct_from_jacoco(args.jacoco)

    pet_git = (PET_REPO / ".git").exists() or (PET_REPO / ".git").is_file()
    commons_git = (DEFAULT_REPO / ".git").exists() or (DEFAULT_REPO / ".git").is_file()

    validation = f"""
REPOSITORY VALIDATION (Code Churn — Java):
• Code churn metrics require a **git** history (commits, diffs), not JaCoCo XML. JaCoCo supplies **coverage on bytecode lines** for optional **impact / risk** overlays (e.g. changed lines vs covered lines via diff-coverage tools or manual join).

1) commons-lang ({DEFAULT_REPO}):
   • Git repo: {"YES" if commons_git else "NO"}
   • Java sources under src/main/java: {(DEFAULT_REPO / 'src/main/java').is_dir()}
   • Expected inputs: `git log`, `git diff --stat` / `--numstat` over a time window.

2) spring-petclinic ({PET_REPO}):
   • Git repo: {"YES" if pet_git else "NO"}
   • Java sources present: typical Maven layout under src/main/java.
   • Same git commands apply.

THIS TABLE uses repo: **{repo}**, window: **{since}**.
JaCoCo context file: {args.jacoco} → {line_note if line_pct is None else f"LINE%={line_pct:.2f}% ({line_note})"}.
""".strip()

    top_txt = "\n".join(f"  {p}: {cnt} commit(s) touching file" for p, cnt in top_changed)

    def desc_block(criteria: str, verdict: str, detail: str) -> str:
        return f"""{criteria.strip()}

Result: {verdict} — {detail}""".strip()

    # Verdicts (example policy)
    if churn_score <= 80:
        v1, d1 = "PASS", f"churn_score={churn_score:.2f} (low/medium activity band for this proxy)."
    elif churn_score <= 150:
        v1, d1 = "WARN", f"churn_score={churn_score:.2f} — increase verification on hot paths."
    else:
        v1, d1 = "FAIL", f"churn_score={churn_score:.2f} — treat as high churn; gate risky areas."

    cov_txt = f"{line_pct:.2f}%" if line_pct is not None else "N/A (no jacoco.xml)"
    if line_pct is not None and line_pct >= 90:
        v2, d2 = "PASS", f"project LINE%={cov_txt} supports strong regression signal; map to changed files in git window."
    elif line_pct is not None and line_pct >= 80:
        v2, d2 = "WARN", f"LINE%={cov_txt}; prioritize tests on files in top-churn list."
    else:
        v2, d2 = "WARN", f"LINE%={cov_txt} or missing — impact verification needs diff-scoped coverage or jacoco:report."

    hotspot = top_changed[0][1] if top_changed else 0
    if hotspot <= 3:
        v3, d3 = "PASS", f"max file revisit count={hotspot} in window."
    elif hotspot <= 6:
        v3, d3 = "WARN", f"max file revisit count={hotspot} — elevated fault exposure proxy."
    else:
        v3, d3 = "FAIL", f"max file revisit count={hotspot} — concentrate tests/review on hottest file."

    test_touch = len(test_hits)
    if test_touch >= 3 or (java_changed and test_touch / max(java_changed, 1) >= 0.15):
        v4, d4 = "PASS", f"{test_touch} test-related paths touched in window (suite drift signal)."
    elif java_changed > 0:
        v4, d4 = "WARN", f"production Java churn ({java_changed} files) with few test path touches ({test_touch}) — refresh suites."
    else:
        v4, d4 = "WARN", "little Java churn in window; verify suite still covers main."

    top_java = [p for p, _ in top_changed if p.endswith(".java")][:4]
    if len(top_java) >= 2 and hotspot >= 4:
        v5, d5 = "WARN", f"multiple hot Java paths: {', '.join(top_java[:2])}… max revisits={hotspot} — map dependents / API impact."
    else:
        v5, d5 = "PASS", "churn spread or low revisit depth — routine side-effect review sufficient."

    c1 = """
PASS: churn_score ≤ 80 (example proxy band)
WARN: 80 < churn_score ≤ 150
FAIL: churn_score > 150"""

    c2 = """
PASS: diff-scoped or project LINE% ≥ 90% with churn-to-test mapping documented
WARN: LINE% 80–90% or only aggregate coverage vs churn
FAIL: LINE% < 80% or no way to relate tests to changed lines"""

    c3 = """
PASS: max file touches ≤ 3 in window (stable files)
WARN: 4–6 touches
FAIL: >6 touches on one path without dedicated hardening"""

    c4 = """
PASS: tests or harness updated when production churn is high
WARN: prod churn without matching test path updates
FAIL: large prod diff with zero test movement"""

    c5 = """
PASS: shared/core churn reviewed for behavioral side effects
WARN: multiple hot spots in same package
FAIL: unstable public API churn without changelog/tests"""

    ex_common = f"""
{validation}

GIT WINDOW ({since}) — repo {repo}:
  commits: {commits}
  unique authors (email): {n_authors}
  numstat rows (file change events in log): {files_touch}
  unique paths changed (name-only): {unique_paths}
  lines inserted: {ins}  deleted: {dels}  total churn lines (ins+del): {churn_lines}  net: {net_lines}
  unique .java paths touched: {java_changed}
  composite churn_score (proxy): {churn_score:.4f} = commits + (churn_lines/100) + unique_paths + 2×java_changed

TOP PATHS BY COMMIT COUNT IN WINDOW:
{top_txt or "  (none)"}
""".strip()

    method_1 = f"""
Method 1 (Code Churn Score — this repo, window "{since}"):
  1) git -C {repo} log --since="{since}" --oneline → count lines → commits = {commits}.
  2) git log --since="{since}" --pretty=tformat: --numstat → sum insertions/deletions per file line → ins={ins}, del={dels}, churn_lines={churn_lines}.
  3) Count unique paths from `git log --name-only` → unique_paths = {unique_paths}.
  4) Count those ending in .java → java_changed = {java_changed}.
  5) churn_score = {commits} + ({churn_lines}/100) + {unique_paths} + 2×{java_changed} = {churn_score:.4f}.
Method 2: replace step 5 with org formula (e.g. normalized lines-per-commit, or Sonar churn metric).
Worked: churn_score={churn_score:.2f}.
""".strip()

    method_2 = f"""
Method 1 (Impact-Driven Verification — git + optional JaCoCo):
  1) Take top-churn paths from git (this window): e.g. {top_changed[0][0] if top_changed else 'n/a'} touched {top_changed[0][1] if top_changed else 0} time(s).
  2) Run tests with JaCoCo; open jacoco.xml → project LINE% = {cov_txt} ({line_note}).
  3) Ideal: diff-coverage plugin or `git diff base..HEAD` ∩ jacoco line table for **changed-line** % (not in vanilla jacoco.xml aggregate).
Method 2: require PR checklist mapping each hot file to test class names.
Worked: LINE% context {cov_txt}; hot file churn frequency {hotspot}.
""".strip()

    method_3 = f"""
Method 1 (Fault probability proxy — heuristic from churn density):
  1) max_commits_single_file = {hotspot} (max over paths in window).
  2) churn_lines_total = {churn_lines} across {files_touch} numstat rows.
  3) Optional risk_index = max_commits_single_file × (churn_lines / max(numstat_rows,1)) → {hotspot * (churn_lines / max(files_touch,1)):.2f} (example composite).
Method 2: Calibrate with defect history (post-release bugs) × file churn from issue tracker.
Worked: hotspot file commits={hotspot}; churn_lines={churn_lines}.
""".strip()

    method_4 = f"""
Method 1 (Validation suite updates signal):
  1) git log --name-only in window; filter paths matching **/test/** or *Test.java → {test_touch} paths touched.
  2) Compare to java_changed={java_changed} production Java files churned.
Method 2: CI check — if prod src/ changed without any test/ change in same PR, flag.
Worked: test_path_touches={test_touch}.
""".strip()

    method_5 = f"""
Method 1 (Side effect mapping):
  1) Identify packages from top-churn paths (e.g. org/apache/commons/lang3/...).
  2) Flag shared utilities vs leaf modules — this window top Java churn paths: {top_java}.
  3) Cross-check dependents via module graph or import search (manual/architecture tool).
Method 2: PIT/Sonar “changed code” + churn overlay.
Worked: top churn list drives candidate side-effect review set (see Example).
""".strip()

    header = [
        "Technique",
        "Metric Used",
        "Tool",
        "Example Metric Value",
        "Is Tool Emitting the Metric? (If not, how to calculate)",
        "Method for Calculation",
        "Units the Metric Emits",
        "If Not Using Tool — Formula to Calculate",
        "Description: How We Define Pass or Fail",
    ]

    rows: list[list[str]] = [
        [
            "Code Churn",
            "Code Churn Score",
            "Git (log, numstat) + documented composite proxy",
            ex_common,
            "NO — Git emits commits and per-commit stats; **churn_score** here is a **derived composite** from commit count, lines changed, files touched, and Java file count (see Method).",
            method_1,
            "Unitless score (proxy); integer commits; line counts",
            "churn_score = commits + (insertions+deletions)/100 + unique_paths_changed + 2 × unique_java_paths_changed (example; replace with org standard)",
            desc_block(c1, v1, d1),
        ],
        [
            "Code Churn",
            "Impact-Driven Verification",
            "Git + JaCoCo jacoco.xml (optional) + diff-coverage (recommended)",
            f"{ex_common}\n\nIMPACT OVERLAY: prioritize tests on paths with highest commit count in window; cross-check LINE%={cov_txt}.",
            "PARTIAL — Git gives **what** changed; JaCoCo gives **aggregate** LINE%; **changed-line** % needs diff-coverage or git∩line join.",
            method_2,
            "Percent (%); file path ranks",
            "changed_line_cov = covered_changed_lines ÷ total_changed_lines (from diff tool + coverage)",
            desc_block(c2, v2, d2),
        ],
        [
            "Code Churn",
            "Fault Probability Modeling",
            "Git history density + optional defect linkage (external)",
            f"{ex_common}\n\nHOTSPOT: highest single-file commit count in window = {hotspot}.",
            "NO — Derive proxies from churn frequency; true probability needs labeled defect data.",
            method_3,
            "Counts; unitless risk_index (example)",
            "risk_index = f(commits_per_file, churn_lines, historical_bugs) — team-calibrated",
            desc_block(c3, v3, d3),
        ],
        [
            "Code Churn",
            "Validation Suite Updates",
            "Git path analysis (test vs main)",
            f"{ex_common}\n\nTEST PATH TOUCHES IN WINDOW: {test_touch} paths matching **/test/** or *Test.java pattern.",
            "NO — Derive by filtering `git log --name-only` paths against test conventions.",
            method_4,
            "Integer path counts",
            "test_refresh_ratio = test_paths_touched ÷ prod_java_paths_touched (same window)",
            desc_block(c4, v4, d4),
        ],
        [
            "Code Churn",
            "Side Effect Mapping",
            "Git hotspots + architecture/import tools (manual)",
            f"{ex_common}\n\nSIDE-EFFECT CANDIDATES: shared libraries and frequently revisited files in Example list.",
            "NO — Map churned packages to dependents via build graph or static imports.",
            method_5,
            "File/package lists; qualitative risk flags",
            "side_effect_surface = union(dependents(high_churn_packages))",
            desc_block(c5, v5, d5),
        ],
    ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        w.writerow(header)
        w.writerows(rows)

    print(f"Wrote {len(rows)} rows to {args.output} (repo={repo}, since={since!r})")


if __name__ == "__main__":
    main()
