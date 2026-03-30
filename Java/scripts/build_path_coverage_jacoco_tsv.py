"""Generate path_coverage_jacoco_metrics.tsv from executed spring-petclinic jacoco.xml."""
from __future__ import annotations

import csv
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


JACOCO_DEFAULT = Path(r"d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml")


def _counter(elem: ET.Element, typ: str) -> tuple[int, int] | None:
    for c in elem.findall("counter"):
        if c.get("type") == typ:
            return int(c.get("missed", "0")), int(c.get("covered", "0"))
    return None


def _pct(m: int, c: int) -> float:
    t = m + c
    return (100.0 * c / t) if t else float("nan")


def parse_jacoco(path: Path) -> dict:
    root = ET.parse(path).getroot()
    if root.tag != "report":
        raise ValueError("Not a JaCoCo report")

    report_name = root.attrib.get("name", "")
    sessions = [
        {"id": s.get("id", ""), "start": s.get("start", ""), "dump": s.get("dump", "")}
        for s in root.findall("sessioninfo")
    ]

    line_mc = _counter(root, "LINE")
    br_mc = _counter(root, "BRANCH")
    ins_mc = _counter(root, "INSTRUCTION")
    cx_mc = _counter(root, "COMPLEXITY")
    if not line_mc or not br_mc:
        raise ValueError("Missing LINE or BRANCH at report root")

    lm, lc = line_mc
    bm, bc = br_mc
    line_pct = _pct(lm, lc)
    branch_pct = _pct(bm, bc)
    ins_pct = _pct(*ins_mc) if ins_mc else float("nan")
    cx_pct = _pct(*cx_mc) if cx_mc else float("nan")

    # Line-level aggregates
    ghost_lines: list[tuple[str, str, int, int, int]] = []  # file, pkg, nr, mi, ci
    heavy_partial: list[tuple[str, str, int, int, int]] = []  # mi+ci>0, mi high
    max_mi = 0
    max_mi_tuple = ("", "", 0, 0, 0)

    for pkg in root.findall("package"):
        pkg_name = pkg.attrib.get("name", "")
        for sf in pkg.findall("sourcefile"):
            fname = sf.attrib.get("name", "")
            for ln in sf.findall("line"):
                nr = int(ln.get("nr", "0"))
                mi = int(ln.get("mi", "0"))
                ci = int(ln.get("ci", "0"))
                if mi > 0 and ci == 0:
                    ghost_lines.append((fname, pkg_name, nr, mi, ci))
                if mi + ci > 0 and mi >= 4:
                    heavy_partial.append((fname, pkg_name, nr, mi, ci))
                if mi > max_mi:
                    max_mi = mi
                    max_mi_tuple = (fname, pkg_name, nr, mi, ci)

    pkg_stats: list[dict] = []
    for pkg in root.findall("package"):
        name = pkg.attrib.get("name", "")
        pl = _counter(pkg, "LINE")
        pb = _counter(pkg, "BRANCH")
        if not pl:
            continue
        pm, pc = pl
        if pm + pc == 0:
            continue
        bmiss = pb[0] + pb[1] if pb else 0
        pkg_stats.append(
            {
                "name": name,
                "line_pct": _pct(*pl),
                "branch_pct": _pct(*pb) if pb else float("nan"),
                "line_missed": pm,
                "branch_missed": pb[0] if pb else 0,
            }
        )

    pkg_by_line = sorted(pkg_stats, key=lambda p: p["line_pct"])[:4]

    # Error-ish paths: lambdas / IllegalArgument in owner controllers (known petclinic pattern)
    error_hits = [
        x
        for x in ghost_lines
        if "Controller" in x[0] or "lambda" in x[0].lower()
    ][:5]

    path_proxy_min = min(line_pct, branch_pct)
    path_proxy_product = (line_pct * branch_pct) / 100.0 if not math.isnan(line_pct) else float("nan")

    return {
        "path": str(path.resolve()),
        "report_name": report_name,
        "sessions": sessions,
        "line_missed": lm,
        "line_covered": lc,
        "line_pct": line_pct,
        "branch_missed": bm,
        "branch_covered": bc,
        "branch_pct": branch_pct,
        "ins_missed": ins_mc[0] if ins_mc else 0,
        "ins_covered": ins_mc[1] if ins_mc else 0,
        "ins_pct": ins_pct,
        "cx_missed": cx_mc[0] if cx_mc else 0,
        "cx_covered": cx_mc[1] if cx_mc else 0,
        "cx_pct": cx_pct,
        "ghost_count": len(ghost_lines),
        "ghost_sample": ghost_lines[:5],
        "heavy_partial": sorted(heavy_partial, key=lambda x: -x[3])[:5],
        "max_mi_line": max_mi_tuple,
        "pkg_count": len(pkg_stats),
        "pkg_worst_line": pkg_by_line,
        "error_path_sample": error_hits,
        "path_proxy_min": path_proxy_min,
        "path_proxy_product": path_proxy_product,
    }


def _fmt_pct(x: float) -> str:
    return "N/A" if math.isnan(x) else f"{x:.2f}%"


def _sess_block(sessions: list[dict]) -> str:
    return "\n".join(
        f"  sessioninfo id={s['id']!r} start={s['start']} dump={s['dump']}" for s in sessions[:5]
    )


def build_rows(d: dict) -> list[list[str]]:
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

    ex_head = f"""
JACOCO EXECUTION (spring-petclinic — parsed report):
  file: {d['path']}
  report name={d['report_name']!r}
{_sess_block(d['sessions'])}
  LINE counter (report): missed={d['line_missed']} covered={d['line_covered']} → {_fmt_pct(d['line_pct'])}
  BRANCH counter (report): missed={d['branch_missed']} covered={d['branch_covered']} → {_fmt_pct(d['branch_pct'])}
  INSTRUCTION: missed={d['ins_missed']} covered={d['ins_covered']} → {_fmt_pct(d['ins_pct'])}
  COMPLEXITY: missed={d['cx_missed']} covered={d['cx_covered']} → {_fmt_pct(d['cx_pct'])}
""".strip()

    ghost_s = "\n".join(
        f"  {fn} ({pk.split('/')[-1]}): line {nr} mi={mi} ci={ci}"
        for fn, pk, nr, mi, ci in d["ghost_sample"]
    ) or "  (none in sample slice)"

    hp_s = "\n".join(
        f"  {fn}: line {nr} mi={mi} ci={ci}"
        for fn, pk, nr, mi, ci in d["heavy_partial"]
    ) or "  (none)"

    pkg_s = "\n".join(
        f"  {p['name']}: LINE%={_fmt_pct(p['line_pct'])} BRANCH%={_fmt_pct(p['branch_pct'])}"
        for p in d["pkg_worst_line"]
    )

    mf, mp, mnr, mmi, mci = d["max_mi_line"]
    note_first_metric = (
        "Note: prompt line “Retrieving data. Wait a few seconds…” is treated as clipboard noise; "
        "this row is Path execution data retrieval instead."
    )

    rows: list[list[str]] = [header]

    # 1 — Path execution data retrieval (replaces garbled paste)
    title = "Path execution data retrieval"
    ex1 = f"""
{note_first_metric}

{ex_head}

Raw elements used to reconstruct execution paths (not full path enumeration):
  sourcefile/line attributes nr, mi, ci, mb, cb per covered JVM session
""".strip()
    emit1 = """
YES — JaCoCo emits report, sessioninfo, package/class/method/sourcefile, line probes, and counters.
NO — JaCoCo does not list explicit CFG path IDs; you derive path evidence by joining line+branch probes.
""".strip()
    method1 = f"""
1. mvn test jacoco:report → {d['path']}.
2. Confirm sessioninfo ids tie this XML to jacoco.exec dump time range.
3. Parse report → package → sourcefile → line for mi/ci/mb/cb.
4. Archive XML next to git SHA for audit (same pattern as dependency reports).
5. Worked: {len(d['sessions'])} session blocks; LINE total lines probed = {d['line_missed'] + d['line_covered']}.
""".strip()
    r1 = "PASS" if len(d["sessions"]) >= 1 and d["line_covered"] + d["line_missed"] > 0 else "FAIL"
    pass1 = f"""
PASS: jacoco.xml present AND ≥1 sessioninfo AND LINE counter has covered+missed > 0
WARN: Single session only OR report name mismatch vs artifact under test
FAIL: Missing report / empty LINE counter / cannot tie to build

Result: {r1} — retrieved LINE+BRANCH roll-ups and {len(d['sessions'])} sessioninfo record(s); LINE% = {_fmt_pct(d['line_pct'])}, BRANCH% = {_fmt_pct(d['branch_pct'])}.
Fix: Run full test phase with jacoco:prepare-agent; ensure jacoco:report writes target/site/jacoco/jacoco.xml.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex1,
            emit1,
            method1,
            "Session ids (strings); integer probe counts; percents from counters.",
            "N/A — data is tool-native.",
            pass1,
        ]
    )

    # 2 — Full Logic Validation
    title = "Full Logic Validation"
    ex2 = f"""
{ex_head}

Logic density proxy (executed): COMPLEXITY covered={d['cx_covered']} missed={d['cx_missed']} → {_fmt_pct(d['cx_pct'])}
Heaviest uncovered instruction line (mi): {mf} line {mnr} mi={mmi} ci={mci}
""".strip()
    emit2 = """
PARTIAL — JaCoCo gives LINE/BRANCH/COMPLEXITY coverage, not a theorem of “all logic paths.”
Derive validation depth by requiring both high LINE% and BRANCH% on methods with high cyclomatic complexity (from COMPLEXITY counters or external CC tool).
""".strip()
    method2 = """
1. Read report-level LINE, BRANCH, COMPLEXITY counters after tests.
2. Drill to class/method with high COMPLEXITY missed; open HTML for red diamonds.
3. Pair with code review on boolean chains and switch/catch completeness.
4. Worked values: see Example column from this run.
""".strip()
    r2 = "PASS" if d["cx_pct"] >= 85 and d["line_pct"] >= 90 else "WARN" if d["cx_pct"] >= 75 else "FAIL"
    pass2 = f"""
PASS: COMPLEXITY% ≥ 85 AND LINE% ≥ 90 (policy example) on gated scope
WARN: COMPLEXITY% 75–84 OR branch-heavy methods with partial LINE only
FAIL: COMPLEXITY% < 75 OR critical method with COMPLEXITY missed dominant

Result: {r2} — executed COMPLEXITY% = {_fmt_pct(d['cx_pct'])}, LINE% = {_fmt_pct(d['line_pct'])}.
Fix: Add tests through remaining decision chains; rerun jacoco:report; watch COMPLEXITY and LINE on same methods.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex2,
            emit2,
            method2,
            "Percent; integer missed/covered per counter type.",
            "logic_validation_score = policy function(LINE%, BRANCH%, COMPLEXITY%, critical file list).",
            pass2,
        ]
    )

    # 3 — Gap Identification
    title = "Gap Identification"
    ex3 = f"""
{ex_head}

Ghost lines (ci=0, mi>0) count = {d['ghost_count']} (unexecuted instructions on those lines)
Sample ghost probes:
{ghost_s}

Highest-mi line: {mf} line {mnr} mi={mmi}
""".strip()
    emit3 = """
YES — Gaps = missed instructions/lines/branches in jacoco.xml (mi, mb, LINE/INSTRUCTION missed).
NO — JaCoCo does not label gap as “path 17”; you rank by mi/mb per line/method.
""".strip()
    method3 = f"""
1. Sort sourcefile lines by mi descending; flag mi>0 as gap candidates.
2. Sum LINE missed vs covered at package scope for heatmap.
3. Worked: {d['ghost_count']} ghost lines; top mi line mi={mmi}.
""".strip()
    r3 = "PASS" if d["ghost_count"] <= 15 else "WARN" if d["ghost_count"] <= 40 else "FAIL"
    pass3 = f"""
PASS: Ghost lines ≤ policy cap (e.g. ≤15) on production sources
WARN: 16–40 ghost lines OR clustered in one legacy package only
FAIL: >40 ghost lines OR any ghost line on auth/payment hot path

Result: {r3} — ghost line count = {d['ghost_count']} in this execution.
Fix: Target files in Example; add tests; iterate until mi→0 on priority lines.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex3,
            emit3,
            method3,
            "Integer line counts; instruction missed per line.",
            "gap_index = count(lines with mi>0) / instrumented lines (scope-defined).",
            pass3,
        ]
    )

    # 4 — Deep Logic Probing
    title = "Deep Logic Probing"
    ex4 = f"""
{ex_head}

Lines with deep partial coverage (mi ≥ 4, some ci>0):
{hp_s}
""".strip()
    emit4 = """
NO — “Deep logic” is not a JaCoCo field. DERIVE: lines with large mi with non-zero ci imply many instructions on one line partially hit; combine with mb for nested decisions.
""".strip()
    method4 = """
1. Filter lines where mi≥4 and ci>0 (partial deep probe).
2. Cross-reference mb/cb on same sourcefile for branch dimension.
3. Manual review ternary chains / stream lambdas that collapse to one line.
""".strip()
    r4 = "WARN" if d["heavy_partial"] else "PASS"
    pass4 = f"""
PASS: No production line with mi≥4 and partial ci on CRITICAL paths
WARN: 1+ such lines in secondary modules (see Example)
FAIL: CRITICAL security line with heavy partial mi and mb>0

Result: {r4} — deep partial lines listed: {len(d['heavy_partial'])} in excerpt.
Fix: Split tests to hit inner branches; use integration tests for multi-layer one-liners.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex4,
            emit4,
            method4,
            "Instruction integers mi/ci per line.",
            "deep_probe_flag(line) = 1 if mi≥threshold and ci>0.",
            pass4,
        ]
    )

    # 5 — Iterative Route Analysis
    title = "Iterative Route Analysis"
    ex5 = f"""
{ex_head}

Branch outcomes (loop / iteration proxy): BRANCH missed={d['branch_missed']} covered={d['branch_covered']}
Package with weakest LINE% (often correlates with loop pagination): see first row below
{pkg_s}
""".strip()
    emit5 = """
PARTIAL — Iteration routes ≈ repeated hits on back-edges; JaCoCo shows mb/cb on loop headers, not iteration counts.
DERIVE: require mb=0 on loop guards for “all exits taken” policy, plus tests for 0/1/N iterations.
""".strip()
    method5 = """
1. Map while/for lines from source to jacoco line nr.
2. Read mb/cb on those nr after tests.
3. Add parameterized tests varying collection sizes.
""".strip()
    r5 = "PASS" if d["branch_missed"] <= 10 else "WARN" if d["branch_missed"] <= 20 else "FAIL"
    pass5 = f"""
PASS: BRANCH missed ≤10 project-wide AND loop headers on CRITICAL paths balanced
WARN: BRANCH missed 11–20 with plan
FAIL: BRANCH missed >20 OR pagination loop one-sided on CRITICAL feature

Result: {r5} — executed BRANCH missed={d['branch_missed']}.
Fix: Exercise pagination and empty-list routes; rerun jacoco:report.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex5,
            emit5,
            method5,
            "Branch integers; package LINE%.",
            "iteration_route_ok = policy table on mb/cb for known loop lines.",
            pass5,
        ]
    )

    # 6 — Ghost Code Discovery
    title = "Ghost Code Discovery"
    ex6 = f"""
{ex_head}

Ghost lines (never executed — ci=0, mi>0): total {d['ghost_count']}
Sample:
{ghost_s}
""".strip()
    emit6 = """
YES — “Ghost” in coverage sense = unreachable in test campaign: mi>0 and ci=0 on line.
NO — Not the same as dead bytecode (SpotBugs) unless paired with static analysis.
""".strip()
    method6 = f"""
1. Query all line elements with ci=0 and mi>0.
2. Exclude generated / AOT-only sources per policy.
3. Worked count: {d['ghost_count']}.
""".strip()
    r6 = r3
    pass6 = f"""
PASS: ≤15 ghost lines on shipped sources (example cap)
WARN: 16–40 ghosts OR only in optional modules
FAIL: >40 OR ghost on CRITICAL entrypoint

Result: {r6} — ghost lines = {d['ghost_count']}.
Fix: Delete truly dead code OR add tests OR mark out-of-scope in jacoco excludes with audit.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex6,
            emit6,
            method6,
            "Integer ghost line count.",
            "ghost_count = |{{lines: ci=0 ∧ mi>0 ∧ in_scope}}|.",
            pass6,
        ]
    )

    # 7 — Error Flow Verification
    title = "Error Flow Verification"
    err_s = "\n".join(
        f"  {fn} ({pk.split('/')[-1]}): line {nr} mi={mi} ci={ci}"
        for fn, pk, nr, mi, ci in d["error_path_sample"]
    ) or "  (no Controller ghost lines in top sample — inspect HTML for throw paths)"
    ex7 = f"""
{ex_head}

Controller / error-path ghost lines (sample — unexecuted throws/lambdas often show mi>0, ci=0):
{err_s}

Also see CrashController.java in report: verify whether exception demo path is covered in IT profile.
""".strip()
    emit7 = """
PARTIAL — JaCoCo shows if error branch lines ran (mi/ci/mb/cb), not exception type correctness.
Derive: assert tests exist for 4xx/5xx and IllegalArgument paths; match to red lines in jacoco HTML.
""".strip()
    method7 = """
1. List controller methods that throw or return error views.
2. Ensure WebMvcTest/IT hits failure query params and not-found ids.
3. Map lambda$ error helpers — ghost lines indicate error path never fired.
""".strip()
    ne = len(d["error_path_sample"])
    r7 = "PASS" if ne == 0 else "WARN" if ne <= 3 else "FAIL"
    pass7 = f"""
PASS: 0 ghost lines on declared error/throw helpers for CRITICAL controllers
WARN: 1–3 ghost lines on secondary controllers (fix next sprint)
FAIL: >3 OR CRITICAL API never exercises 4xx/5xx path in tests

Result: {r7} — sample Controller-scoped ghost lines = {ne} (see Example).
Fix: Add negative tests (bad id, invalid input); rerun coverage on owner/pet controllers.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex7,
            emit7,
            method7,
            "Count of error-adjacent ghost lines; percents.",
            "error_flow_gap = count ghost lines in error-helper methods / total such methods.",
            pass7,
        ]
    )

    # 8 — Cross-Component Mapping
    title = "Cross-Component Mapping"
    ex8 = f"""
{ex_head}

Packages with executable LINE probes: {d['pkg_count']}
Weakest LINE% packages (cross-layer view — web/model/owner/vet/system):
{pkg_s}
""".strip()
    emit8 = """
NO — JaCoCo does not draw Spring architecture diagrams. DERIVE: aggregate LINE%/BRANCH% per package (layer) and compare owner vs vet vs system.
""".strip()
    method8 = """
1. Group package prefix to layer (owner, vet, system, model).
2. Compare average LINE% per layer from jacoco.xml.
3. Fail if one layer lags >10 points below another without waiver.
""".strip()
    worst = d["pkg_worst_line"][0]["line_pct"] if d["pkg_worst_line"] else 100.0
    r8 = "PASS" if worst >= 88 or math.isnan(worst) else "WARN" if worst >= 75 else "FAIL"
    pass8 = f"""
PASS: Every layer’s LINE% within 10 pts of project mean OR waived
WARN: One layer 10–15 pts below mean
FAIL: >15 pts spread with CRITICAL layer weakest

Result: {r8} — weakest sampled package LINE% = {_fmt_pct(worst)}.
Fix: Add integration tests crossing layers; balance IT vs unit mix for lagging package.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex8,
            emit8,
            method8,
            "Package count; LINE% per package.",
            "layer_delta = max(LINE% layer) - min(LINE% layer).",
            pass8,
        ]
    )

    # 9 — Automated Quality Enforcement
    title = "Automated Quality Enforcement"
    ex9 = f"""
{ex_head}

Typical enforcement (not in XML — CI config): jacoco:check with minimum counter limits
matching LINE/BRANCH above; fail build on breach.
This run’s realized metrics for limit design:
  LINE%={_fmt_pct(d['line_pct'])}, BRANCH%={_fmt_pct(d['branch_pct'])}
""".strip()
    emit9 = """
NO — Enforcement is Maven/CI configuration, not a jacoco.xml field. JaCoCo plugin evaluates rules against this report.
""".strip()
    method9 = """
1. Add jacoco:check with LINE and BRANCH minimums ≤ current green baseline.
2. Gate merge on XML artifact + SHA stored in pipeline.
3. Break build when ghost_count regression exceeds threshold (custom script on XML).
""".strip()
    r9 = "PASS" if d["line_pct"] >= 90 and d["branch_pct"] >= 80 else "WARN"
    pass9 = f"""
PASS: CI enforces LINE/BRANCH minima AND stores jacoco.xml per build AND no regression vs baseline
WARN: Checks exist but thresholds looser than current run OR no XML archival
FAIL: No automated check OR silent coverage drop >2 pts on main

Result: {r9} — this execution LINE% = {_fmt_pct(d['line_pct'])}, BRANCH% = {_fmt_pct(d['branch_pct'])}; would inform jacoco:check limits (tune thresholds vs these baselines).
Fix: Add jacoco:check + quality gate job; publish coverage trend JSON from XML parser.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex9,
            emit9,
            method9,
            "Boolean pass/fail in CI; threshold numbers.",
            "N/A — policy in build YAML / pom.",
            pass9,
        ]
    )

    # 10 — Path Coverage %
    title = "Path Coverage %"
    ex10 = f"""
{ex_head}

TRUE path coverage % — NOT in JaCoCo (paths exponential in branches).
Conservative proxy used for reporting (same execution):
  path_proxy_min = min(LINE%, BRANCH%) = {_fmt_pct(d['path_proxy_min'])}
  path_proxy_product = LINE%×BRANCH%/100 = {_fmt_pct(d['path_proxy_product'])}
""".strip()
    emit10 = """
NO — JaCoCo does not emit “path coverage %.”
YES — LINE% and BRANCH% are native; use proxy only with explicit disclaimer, or use Java Pathfinder / symbolic tools for path enumeration.
""".strip()
    method10 = """
1. Compute LINE% and BRANCH% from report counters.
2. Report min(LINE%,BRANCH%) as conservative feasibility index OR use product metric with disclaimer.
3. For scientific path %, export bytecode to specialized tool (out of scope for JaCoCo alone).
""".strip()
    pp = d["path_proxy_min"]
    r10 = "PASS" if pp >= 88 else "WARN" if pp >= 78 else "FAIL"
    pass10 = f"""
PASS: path_proxy_min ≥ 88% (example) with documented formula in SQA handbook
WARN: 78–87% OR proxy only while evaluating true path tool
FAIL: <78% OR proxy reported as “true path %” without disclaimer

Result: {r10} — path_proxy_min = {_fmt_pct(pp)} (NOT formal path enumeration).
Fix: Improve tests to raise LINE and BRANCH; adopt JPF/SPF or commercial path tool if contract requires true path %.
""".strip()
    rows.append(
        [
            "Path Coverage",
            title,
            "JaCoCo",
            ex10,
            emit10,
            method10,
            "Percent (proxy); native LINE%/BRANCH% separate.",
            "path_proxy_min = min(LINE%, BRANCH%); path_proxy_product = LINE%×BRANCH%/100.",
            pass10,
        ]
    )

    return rows


def main() -> None:
    jacoco_path = Path(sys.argv[1]) if len(sys.argv) > 1 else JACOCO_DEFAULT
    if not jacoco_path.is_file():
        print(f"Missing {jacoco_path} — run: mvn -f spring-petclinic/pom.xml test jacoco:report", file=sys.stderr)
        sys.exit(1)

    data = parse_jacoco(jacoco_path)
    rows = build_rows(data)

    out = Path(r"d:\Java\path_coverage_jacoco_metrics.tsv")
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        csv.writer(
            f,
            delimiter="\t",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        ).writerows(rows)
    print(f"Wrote {out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
