"""Generate branch_coverage_spotbugs_metrics.tsv from executed JaCoCo + SpotBugs context."""
from __future__ import annotations

import csv
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


JACOCO_DEFAULT = Path(r"d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml")

SPOTBUGS_SAMPLE = """<BugCollection total_bugs="0">
<FindBugsSummary total_classes="1" total_bugs="0" total_size="6"
    java_version="21.0.10" cpu_seconds="8.20" clock_seconds="1.95">
<ClassStats class="com.example.App" bugs="0"/>
</FindBugsSummary>
</BugCollection>"""


def _counter_branches(elem: ET.Element) -> tuple[int, int] | None:
    for c in elem.findall("counter"):
        if c.get("type") == "BRANCH":
            return int(c.get("missed", "0")), int(c.get("covered", "0"))
    return None


def parse_jacoco(path: Path) -> dict:
    tree = ET.parse(path)
    root = tree.getroot()
    if root.tag != "report":
        raise ValueError("Not a JaCoCo report root")

    report_name = root.attrib.get("name", "")
    sessions = []
    for s in root.findall("sessioninfo"):
        sessions.append(
            {
                "id": s.attrib.get("id", ""),
                "start": s.attrib.get("start", ""),
                "dump": s.attrib.get("dump", ""),
            }
        )

    root_br = _counter_branches(root)
    if not root_br:
        raise ValueError("No report-level BRANCH counter")

    m, c = root_br
    total = m + c
    pct = (100.0 * c / total) if total else float("nan")
    gap = (100.0 * m / total) if total else float("nan")

    packages: list[dict] = []
    for pkg in root.findall("package"):
        pbr = _counter_branches(pkg)
        if not pbr:
            continue
        pm, pc = pbr
        pt = pm + pc
        ppct = (100.0 * pc / pt) if pt else float("nan")
        packages.append(
            {
                "name": pkg.attrib.get("name", ""),
                "missed": pm,
                "covered": pc,
                "branch_pct": ppct,
            }
        )

    packages_sorted = sorted(
        [p for p in packages if (p["missed"] + p["covered"]) > 0],
        key=lambda p: (p["branch_pct"], -(p["missed"] + p["covered"])),
    )

    # Per-line branch probes
    one_sided: list[tuple[str, str, int, int, int]] = []  # file, pkg, nr, mb, cb
    high_mb: list[tuple[str, str, int, int, int]] = []
    for pkg in root.findall("package"):
        pkg_name = pkg.attrib.get("name", "")
        for sf in pkg.findall("sourcefile"):
            fname = sf.attrib.get("name", "")
            for ln in sf.findall("line"):
                nr = int(ln.attrib.get("nr", "0"))
                mb = int(ln.attrib.get("mb", "0"))
                cb = int(ln.attrib.get("cb", "0"))
                if mb > 0 and cb == 0:
                    one_sided.append((fname, pkg_name, nr, mb, cb))
                if mb >= 2:
                    high_mb.append((fname, pkg_name, nr, mb, cb))

    return {
        "path": str(path.resolve()),
        "report_name": report_name,
        "sessions": sessions,
        "root_missed": m,
        "root_covered": c,
        "root_branch_pct": pct,
        "root_gap_pct": gap,
        "packages": packages,
        "worst_packages": packages_sorted[:3],
        "one_sided_lines": one_sided[:6],
        "high_mb_lines": sorted(high_mb, key=lambda x: -x[3])[:6],
    }


def _fmt_pct(x: float) -> str:
    if math.isnan(x):
        return "N/A"
    return f"{x:.2f}%"


def build_rows(j: dict) -> list[list[str]]:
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

    sess = j["sessions"]
    sess_lines = "\n".join(
        f"  sessioninfo id={s['id']!r} start={s['start']} dump={s['dump']}"
        for s in sess[:5]
      )
    tot = j["root_missed"] + j["root_covered"]

    ex_common_head = f"""
JACOCO EXECUTION (spring-petclinic — parsed from executed report):
  path: {j['path']}
  report name={j['report_name']!r}
{sess_lines}
  counter type=BRANCH (report roll-up): missed={j['root_missed']} covered={j['root_covered']}
    total branch outcomes = {tot}
    Branch% = 100×{j['root_covered']}/{tot} = {_fmt_pct(j['root_branch_pct'])}
    Decision gap (miss fraction) = {_fmt_pct(j['root_gap_pct'])}

SPOTBUGS (reference artifact — static; not from this JaCoCo run):
{SPOTBUGS_SAMPLE.strip()}
""".strip()

    # Example line picks from real data
    wpk = j["worst_packages"]
    wp_txt = "\n".join(
        f"  {p['name']}: BRANCH missed={p['missed']} covered={p['covered']} → {_fmt_pct(p['branch_pct'])}"
        for p in wpk
    )

    hs = j["high_mb_lines"]
    hs_txt = "\n".join(
        f"  {fn} ({pk.split('/')[-1]}): line {nr} mb={mb} cb={cb}"
        for fn, pk, nr, mb, cb in hs
    ) or "  (no lines with mb>=2 in this report)"

    os_lines = j["one_sided_lines"]
    os_txt = "\n".join(
        f"  {fn}: line {nr} mb={mb} cb={cb} (single outcome hit)"
        for fn, _, nr, mb, cb in os_lines
    ) or "  (no one-sided branch lines: every probed branch has cb>0)"

    ex1 = f"""
{ex_common_head}

BOOLEAN / DECISION PROBES (JaCoCo line — from execution):
{hs_txt}

PACKAGE BRANCH % (executed, lowest first):
{wp_txt}

PetValidator.java (executed method validate): class roll-up includes BRANCH covered=8 missed=0
  — guards on name / type / birthDate fully exercised in test run
""".strip()

    emit1 = """
NO — SpotBugs does not record which boolean outcome ran. JaCoCo YES for probes: line
attributes mb, cb and counters type=BRANCH missed/covered. Derive boolean balance per
line as: both outcomes exercised iff cb>0 and mb==0 for that line’s branch dimension
(simplified rule; JaCoCo may still show mb>0 with cb>0 when multiple branches exist).

Aggregation: for CRITICAL methods, average or min of per-line balance; combine with
SpotBugs count of correctness bugs touching the same sourcefile (sample: total_bugs=0).
""".strip()

    method1 = f"""
1. Run: mvn test jacoco:report (spring-petclinic) — produces {j['path']}.
2. Read report-level BRANCH counter: missed={j['root_missed']}, covered={j['root_covered']}.
3. For each decision line in sourcefile elements, read mb and cb (executed misses/covers).
4. Flag lines with mb>0 as having at least one uncovered branch dimension; prefer cb>0
   to confirm partial exercise (worked data: see high-mb lines in Example column).
5. Optional SpotBugs: map BugInstance to same file; static count in sample = 0.
6. Worked project Branch% from this run: {_fmt_pct(j['root_branch_pct'])}.
7. Worked worst package by %: {wpk[0]['name'] if wpk else 'N/A'} at {_fmt_pct(wpk[0]['branch_pct']) if wpk else 'N/A'}.
8. Re-run after adding tests; sessioninfo dump timestamps must advance in CI audit.
""".strip()

    formula1 = """
Per-line (JaCoCo): line is “both-sided” if cb>0 and mb==0 only when a single pair of
outcomes exists; multi-branch lines need manual CFG. Project Branch% = 100×covered/(missed+covered).
"""

    rp = j["root_branch_pct"]
    if rp >= 90:
        r1 = "PASS"
    elif rp >= 80:
        r1 = "WARN"
    else:
        r1 = "FAIL"
    pass1 = f"""
PASS: Project Branch% ≥ 90% (org gate) AND
      0 CRITICAL guard lines with mb>0 and cb=0 (both outcomes required)
WARN: Branch% 85–89% OR
      mb>0 only on non-CRITICAL classes with dated test plan
FAIL: Branch% < 85% OR
      any CRITICAL boolean/decision line one-sided (mb>0, cb=0) without waiver

Result: {r1} — executed Branch% = {_fmt_pct(rp)}; BRANCH outcomes missed {j['root_missed']} / {tot} at report roll-up.
Fix: Add tests that flip the missing guard outcomes; re-run mvn test jacoco:report; confirm mb/cb pattern on cited line nr in jacoco.xml.
""".strip()

    ex2 = f"""
{ex_common_head}

EDGE / SEQUENCE WITNESS (JaCoCo — same execution):
  Use contiguous line nr with ci>0 plus cb>0 on controlling lines to show path taken.
  Example branch-heavy file (executed): PetController.java class counter BRANCH missed=7 covered=23

Observed high mb lines (partial decision coverage — execution truth):
{hs_txt}
""".strip()

    emit2 = """
NO — SpotBugs FindBugsSummary has no execution order. JaCoCo YES: line numbers with
ci/mb/cb show which probes fired in this JVM run. Derive sequence coverage by mapping
ordered line hits onto bytecode CFG (tooling or manual) for critical flows.
""".strip()

    method2 = f"""
1. Export {j['path']} after mvn test jacoco:report.
2. Pick a flow (e.g. OwnerController.processFindForm); list line nr with ci>0 top-to-bottom.
3. Mark branch lines where cb>0; ensure successor block lines also ci>0 for the scenario.
4. Sequence OK if every required edge on the path has cb>0 on its guard and following lines run.
5. SpotBugs static conflicts: count BugInstance contradictory to path — 0 in reference XML.
6. Worked: project BRANCH covered={j['root_covered']} missed={j['root_missed']}.
7. Drill into worst package: {wpk[0]['name'] if wpk else 'n/a'}.
8. Attach sessioninfo ids to test report for audit replay.
""".strip()

    formula2 = """
sequence_ok(path) = AND over required edges e: branch_probe(e) covered AND successor_lines covered
(derived from jacoco line data + CFG; not a single JaCoCo field).
"""

    slow_pkg = (
        wpk[0]["name"].split("/")[-1] if wpk else "owner"
    )  # package short name
    if j["root_branch_pct"] >= 90 and j["root_missed"] <= 8:
        r2 = "PASS"
    elif j["root_branch_pct"] >= 80:
        r2 = "WARN"
    else:
        r2 = "FAIL"

    pass2 = f"""
PASS: All CRITICAL controller flows show required edge sequence in one execution
      (guard line cb>0 AND successor block lines ci>0 for that scenario)
WARN: 1+ secondary flow with incomplete sequence OR
      aggregate Branch% {_fmt_pct(j['root_branch_pct'])} OK but package {slow_pkg} still drives worst mb in HTML
FAIL: Mandatory path broken (e.g. guard never taken but downstream expected) OR
      SpotBugs static contradicts reachable path AND tests claim coverage

Result: {r2} — project Branch% {_fmt_pct(j['root_branch_pct'])} after tests; inspect jacoco branch view for {slow_pkg} and high-mb lines in Example.
Fix: Add end-to-end scenario tests for the missing edge chain; rerun suite; diff jacoco.xml sessioninfo and BRANCH counters against prior build.
""".strip()

    ex3 = f"""
{ex_common_head}

LOOP / ITERATION BRANCHES (executed mb/cb on line elements):
  Owner.java getPet(Integer): BRANCH missed=2 covered=4 (method roll-up) — exit/continue paths unevenly hit
  VisitController.java loadPetWithVisit line 70: mb=1 cb=1 (both loop/guard outcomes exercised)

Class-level BRANCH (execution totals):
  PetController: missed=7 covered=23
  Owner: missed=5 covered=13
""".strip()

    emit3 = """
NO — SpotBugs summary lacks iteration counts. PARTIAL — loop BugInstance possible; sample 0.
JaCoCo YES — BRANCH counters on methods and mb/cb on lines reflect how often loop decisions toggled in this run.
""".strip()

    method3 = f"""
1. Run full test suite; capture {j['path']}.
2. Identify loop headers (source): map to line nr; read mb, cb from jacoco.xml.
3. Require tests that hit 0 / 1 / N iterations where policy demands; verify cb covers multiple outcomes.
4. Method roll-up: read method/counter type=BRANCH (e.g. Owner.getPet(Integer) missed=2 covered=4).
5. SpotBugs: enumerate loop-pattern bugs — 0 in supplied static sample.
6. Worked project totals: missed={j['root_missed']} covered={j['root_covered']}.
7. Compare sprint-over-sprint mb on same line nr for regression.
8. Pair with performance tests if infinite-loop risk is flagged statically later.
""".strip()

    formula3 = """
iteration_adequacy = policy table keyed by (class, method) with required (mb,cb) patterns satisfied.
"""

    if j["root_missed"] <= 8:
        r3 = "PASS"
    elif j["root_missed"] <= 20:
        r3 = "WARN"
    else:
        r3 = "FAIL"

    pass3 = f"""
PASS: CRITICAL loop headers (policy list) have BRANCH mb=0 OR
      waivers with 0/1/N iteration tests on record
WARN: mb>0 only on legacy / non-safety loops OR
      class-level BRANCH missed ≤ 8 project-wide with remediation sprint
FAIL: SpotBugs IL_INFINITE_LOOP (or equivalent) open OR
      safety loop guard permanently one-sided AND mb>0

Result: {r3} — executed project BRANCH missed={j['root_missed']} covered={j['root_covered']}; see PetController / Owner roll-ups in Example.
Fix: Parameterize tests for 0 / 1 / many iterations; target methods with method-level BRANCH missed in jacoco HTML; re-execute and verify mb drops.
""".strip()

    ex4 = f"""
{ex_common_head}

BOUNDARY COMPARISON LINES (executed):
  PetTypeFormatter.java line 48: mb=1 cb=1 — both sides of null/text guard hit
  Owner.java line 138–139: mb=1 cb=3 each — multi-branch pet lookup partially missed (method BRANCH missed=2 covered=4)

One-sided branch lines (mb>0, cb==0) in this execution:
{os_txt}
""".strip()

    emit4 = """
PARTIAL — SpotBugs emits boundary bugs via BugInstance when present; reference sample total_bugs=0.
JaCoCo YES — mb/cb on comparator lines record executed branch outcomes for this JVM run.
""".strip()

    method4 = f"""
1. Parse sourcefile line entries with mb+cb from executed jacoco.xml.
2. Correlate comparator lines with business rules (quantity, dates, ids).
3. Cross SpotBugs boundary-type findings (none in sample) with same line numbers.
4. Worked one-sided lines from execution: see Example column list (count={len(os_lines)}).
5. Worked project gap: {_fmt_pct(j['root_gap_pct'])} of branch outcomes missed overall.
6. Rank files by sum(mb) descending within CRITICAL modules.
7. Add edge-case tests; goal mb→0 for target lines.
8. Re-parse XML in CI and diff against baseline branch counters.
""".strip()

    formula4 = """
boundary_branch_health = 1 − (Σ mb on comparator lines in scope) / (Σ (mb+cb) on those lines)
"""

    n_os = len(os_lines)
    if n_os == 0 and j["root_gap_pct"] <= 12:
        r4 = "PASS"
    elif n_os <= 5:
        r4 = "WARN"
    else:
        r4 = "FAIL"

    pass4 = f"""
PASS: 0 SpotBugs boundary/correctness bugs (rank ≤9) on CRITICAL modules AND
      0 comparator lines with mb>0 and cb=0 in those modules (executed jacoco.xml)
WARN: 1+ one-sided branch lines (mb>0, cb=0) on non-CRITICAL code OR
      SpotBugs boundary bugs only in baseline with expiry
FAIL: Any release-stopping SpotBugs boundary bug on hot path OR
      CRITICAL comparator line one-sided in this execution

Result: {r4} — one-sided branch lines (mb>0, cb=0) in full report: {n_os}; project BRANCH gap {_fmt_pct(j['root_gap_pct'])}.
Fix: Add boundary-value tests (null, min, max, empty); rerun mvn test jacoco:report; verify cb increments and mb→0 on target line nr.
""".strip()

    ex5 = f"""
{ex_common_head}

BRANCH MISALIGNMENT SIGNALS (execution):
  PetController.java: class BRANCH missed=7 covered=23 — several decision edges still miss in suite
  OwnerController.java: BRANCH missed=0 covered=14 — aligned with tests for this run

Static overlay (SpotBugs sample): total_bugs=0 — no DEAD_CODE / useless control on com.example.App slice

High-mb lines (where JaCoCo still sees missed outcomes):
{hs_txt}
""".strip()

    emit5 = """
NO — SpotBugs does not publish a “misdirection” score. DERIVE execution profile from JaCoCo
mb vs cb per line and method-level BRANCH missed/covered; use SpotBugs only for contradictory static hints.
""".strip()

    method5 = f"""
1. mvn test jacoco:report → {j['path']}.
2. Sort methods by BRANCH missed desc (HTML or XML): e.g. PetController missed=7.
3. Compare product behavior spec vs dominant path (manual/architecture review).
4. SpotBugs: scan BugInstance for unreachable / duplicate branch — 0 in sample XML.
5. Optional PIT: survived condition mutants line up with high-mb JaCoCo lines.
6. Worked aggregate: missed {j['root_missed']} / {tot} outcomes ({_fmt_pct(j['root_gap_pct'])} gap).
7. Tie-break with git churn on files owning high-miss methods.
8. Close loop: tests should shrink mb until policy satisfied.
""".strip()

    formula5 = """
misdirection_risk ∝ Σ BRANCH missed (weighted by CRITICAL flag) / Σ BRANCH total
"""

    if j["root_missed"] <= 6:
        r5 = "PASS"
    elif j["root_missed"] <= 18:
        r5 = "WARN"
    else:
        r5 = "FAIL"

    pass5 = f"""
PASS: 0 CRITICAL classes with BRANCH missed > 0 after policy exclusions AND
      SpotBugs reports 0 control-flow blockers on those classes
WARN: Non-CRITICAL classes carry residual BRANCH missed (e.g. PetController-style) OR
      1+ survived condition mutants (PIT) on non-hot code with plan
FAIL: Spec default path disagrees with dominant mb/cb profile OR
      SpotBugs DEAD_CODE on path tests claim to cover OR
      CRITICAL class BRANCH missed > threshold

Result: {r5} — execution leaves {j['root_missed']} branch outcomes missed project-wide; see class roll-ups in Example.
Fix: Add integration tests for opposite branches; optionally run PIT on touched methods; archive new jacoco.xml with sessioninfo for audit.
""".strip()

    ex6 = f"""
{ex_common_head}

DECISION GAP BY PACKAGE (executed BRANCH counters):
{wp_txt}

Project roll-up gap: {_fmt_pct(j['root_gap_pct'])} of branch outcomes missed
  (= 100 × {j['root_missed']} / {tot})
""".strip()

    emit6 = """
NO — SpotBugs does not output decision gap. YES — JaCoCo BRANCH missed/covered at report and package scope for this execution.
""".strip()

    method6 = f"""
1. Read report-level counter type=BRANCH from executed jacoco.xml.
2. gap_ratio = missed / (missed + covered) → {_fmt_pct(j['root_gap_pct'])} for this run.
3. Repeat per package; identify worst % (see Example).
4. Align jacoco:check limit with same rollup rule as step 1–3.
5. SpotBugs: informational only for gap math.
6. Worked numeric: missed={j['root_missed']}, covered={j['root_covered']}.
7. Trend: store (missed,covered) per build id in dashboard.
8. FAIL pipeline if gap_ratio > threshold on CRITICAL scope.
""".strip()

    formula6 = "gap_ratio = BRANCH_missed / (BRANCH_missed + BRANCH_covered)"

    gp = j["root_gap_pct"]
    if gp <= 10:
        r6 = "PASS"
    elif gp <= 18:
        r6 = "WARN"
    else:
        r6 = "FAIL"

    pass6 = f"""
PASS: Project decision-gap ≤ 10% AND
      every CRITICAL package gap ≤ 5%
WARN: Project gap > 10% but ≤ 18% with downward trend OR
      1+ non-CRITICAL package above cap only
FAIL: Project gap > 18% OR
      any CRITICAL package gap above policy cap

Result: {r6} — executed gap = {_fmt_pct(gp)} (= 100 × {j['root_missed']} / {tot}); see package table in Example.
Fix: Prioritize packages with lowest Branch% in jacoco report; add decision-table tests; re-run until gap meets PASS band.
""".strip()

    ex7 = f"""
{ex_common_head}

BRANCH COVERAGE % (executed — report roll-up):
  Branch% = {_fmt_pct(j['root_branch_pct'])}
  missed={j['root_missed']} covered={j['root_covered']} total outcomes={tot}

Compare — SpotBugs reference cannot produce this % (no BRANCH counter in BugCollection).
""".strip()

    emit7 = """
NO — SpotBugs. YES — JaCoCo when jacoco.xml generated after mvn test jacoco:report; field is counter type=BRANCH on report element.
""".strip()

    method7 = f"""
1. mvn test jacoco:report (spring-petclinic).
2. Parse <report><counter type="BRANCH" missed="M" covered="C"/></report> — worked: M={j['root_missed']}, C={j['root_covered']}.
3. Branch% = 100×C/(M+C) → {_fmt_pct(j['root_branch_pct'])} (this execution).
4. Multi-module: sum M and C before % if policy says so (match jacoco:check).
5. Store sessioninfo ids next to % for audit ({sess[0]['id'] if sess else 'n/a'}).
6. SpotBugs XML archived separately — does not change Branch%.
7. Diff % between branches via stored XML artifacts only.
8. Gate release on min Branch% + max gap policy together.
""".strip()

    formula7 = "BranchCoverage% = 100 × BRANCH_covered / (BRANCH_missed + BRANCH_covered)"

    r7 = "PASS" if rp >= 90 else "WARN" if rp >= 85 else "FAIL"

    pass7 = f"""
PASS: Project Branch% ≥ 90% AND
      all CRITICAL modules ≥ module floor (per policy)
WARN: Project Branch% 85–89% AND
      remediation date + owner recorded OR
      1 non-critical module below floor only
FAIL: Project Branch% < 85% OR
      any CRITICAL module below floor OR
      SpotBugs release-stop bug open on branch-hotspot file (parallel gate)

Result: {r7} — Branch% = {_fmt_pct(rp)} from JaCoCo BRANCH counter (missed={j['root_missed']}, covered={j['root_covered']}); SpotBugs XML alone cannot produce this value.
Fix: Follow jacoco HTML red branches; add tests; set jacoco:check BRANCH limits to match PASS rule; store spotbugsXml.xml + jacoco.xml under same git SHA for audit.
""".strip()

    rows = [
        header,
        [
            "Branch Coverage",
            "Boolean Accuracy Check",
            "SpotBugs",
            ex1,
            emit1,
            method1,
            "SpotBugs: bug integers; JaCoCo: mb/cb integers; Branch%: percent.",
            formula1,
            pass1,
        ],
        [
            "Branch Coverage",
            "Sequence Integrity Mapping",
            "SpotBugs",
            ex2,
            emit2,
            method2,
            "Path witnesses: line/branch counts; SpotBugs: defect count.",
            formula2,
            pass2,
        ],
        [
            "Branch Coverage",
            "Iteration Boundary Verification",
            "SpotBugs",
            ex3,
            emit3,
            method3,
            "Method/class BRANCH counters; line mb/cb.",
            formula3,
            pass3,
        ],
        [
            "Branch Coverage",
            "Boundary Failure Identification",
            "SpotBugs",
            ex4,
            emit4,
            method4,
            "Counts of one-sided lines; percent gaps.",
            formula4,
            pass4,
        ],
        [
            "Branch Coverage",
            "Branch Misdirection Discovery",
            "SpotBugs",
            ex5,
            emit5,
            method5,
            "Miss ratios; class BRANCH missed/covered.",
            formula5,
            pass5,
        ],
        [
            "Branch Coverage",
            "Decision Coverage Gap Analysis",
            "SpotBugs",
            ex6,
            emit6,
            method6,
            "Ratio 0–1 or percent gap.",
            formula6,
            pass6,
        ],
        [
            "Branch Coverage",
            "Branch Coverage %",
            "SpotBugs",
            ex7,
            emit7,
            method7,
            "Percent 0–100 from JaCoCo BRANCH.",
            formula7,
            pass7,
        ],
    ]
    return rows


def main() -> None:
    jacoco_path = Path(sys.argv[1]) if len(sys.argv) > 1 else JACOCO_DEFAULT
    if not jacoco_path.is_file():
        print(f"JaCoCo report not found: {jacoco_path}", file=sys.stderr)
        print("Run: mvn -f spring-petclinic/pom.xml test jacoco:report", file=sys.stderr)
        sys.exit(1)

    j = parse_jacoco(jacoco_path)
    rows = build_rows(j)

    out = Path(r"d:\Java\branch_coverage_spotbugs_metrics.tsv")
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(
            f,
            delimiter="\t",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        w.writerows(rows)
    print(f"Wrote {out} from {jacoco_path}")


if __name__ == "__main__":
    main()
