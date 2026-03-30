"""Generate coverage_delta_jacoco_metrics.tsv (statement-coverage style) from JaCoCo XML."""
from __future__ import annotations

import argparse
import csv
import xml.etree.ElementTree as ET
from pathlib import Path


def counter(elem: ET.Element, typ: str) -> tuple[int, int] | None:
    for c in elem.findall("counter"):
        if c.get("type") == typ:
            return int(c.get("missed", "0")), int(c.get("covered", "0"))
    return None


def line_pct(m: int, c: int) -> float:
    t = m + c
    return (100.0 * c / t) if t else float("nan")


def parse_report(path: Path) -> dict:
    root = ET.parse(path).getroot()
    if root.tag != "report":
        raise ValueError("Not JaCoCo report")
    lm, lc = counter(root, "LINE") or (0, 0)
    bm, bc = counter(root, "BRANCH") or (0, 0)
    im, ic = counter(root, "INSTRUCTION") or (0, 0)
    mm, mc = counter(root, "METHOD") or (0, 0)
    clm, clc = counter(root, "CLASS") or (0, 0)
    cxm, cxc = counter(root, "COMPLEXITY") or (0, 0)
    sessions = len(root.findall("sessioninfo"))
    packages: list[tuple[str, float, int, int]] = []
    pkg_by_name: dict[str, tuple[int, int]] = {}
    for pkg in root.findall("package"):
        name = pkg.get("name", "")
        pl = counter(pkg, "LINE")
        if not pl:
            continue
        pm, pc = pl
        if pm + pc == 0:
            continue
        pkg_by_name[name] = (pm, pc)
        packages.append((name, line_pct(pm, pc), pm, pc))
    packages.sort(key=lambda x: x[1])
    return {
        "path": str(path.resolve()),
        "report_name": root.get("name", ""),
        "line_missed": lm,
        "line_covered": lc,
        "line_pct": line_pct(lm, lc),
        "branch_missed": bm,
        "branch_covered": bc,
        "branch_pct": line_pct(bm, bc),
        "ins_missed": im,
        "ins_covered": ic,
        "ins_pct": line_pct(im, ic),
        "method_missed": mm,
        "method_covered": mc,
        "method_pct": line_pct(mm, mc),
        "class_missed": clm,
        "class_covered": clc,
        "class_pct": line_pct(clm, clc),
        "cx_missed": cxm,
        "cx_covered": cxc,
        "cx_pct": line_pct(cxm, cxc),
        "sessions": sessions,
        "packages": packages,
        "pkg_by_name": pkg_by_name,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--new",
        type=Path,
        default=Path(r"d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml"),
        help="New (head) JaCoCo report",
    )
    ap.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="Baseline JaCoCo report (optional; if omitted, delta metrics are documented as needing a second run)",
    )
    ap.add_argument(
        "--output",
        type=Path,
        default=Path(r"d:\Java\coverage_delta_jacoco_metrics.tsv"),
    )
    ap.add_argument(
        "--diff-coverage-dir",
        type=Path,
        default=Path(r"d:\Java\spring-petclinic\target\site\diffCoverage"),
        help="If diff-coverage XML exists, summary lines are embedded in Example cells",
    )
    args = ap.parse_args()

    new = parse_report(args.new)
    baseline = parse_report(args.baseline) if args.baseline and args.baseline.is_file() else None

    if baseline:
        d_line = new["line_pct"] - baseline["line_pct"]
        d_branch = new["branch_pct"] - baseline["branch_pct"]
    else:
        d_line = float("nan")
        d_branch = float("nan")

    diff_cov_snippet = ""
    if args.diff_coverage_dir.is_dir():
        xmls = list(args.diff_coverage_dir.glob("*.xml"))
        if xmls:
            diff_cov_snippet = f"\nDIFF-COVERAGE ARTIFACT FOUND: {xmls[0]} (parse for line/branch ratios on changed code).\n"
        else:
            diff_cov_snippet = (
                f"\nDIFF-COVERAGE DIR EXISTS ({args.diff_coverage_dir}) but no XML yet — "
                "run mvn -Pmetrics-diff-coverage test diff-coverage:diffCoverage after code changes vs ref.\n"
            )
    else:
        diff_cov_snippet = "\nDIFF-COVERAGE OUTPUT DIR not present — no changed-line ratios captured this run.\n"

    pkg_delta_txt = ""
    if baseline:
        names = sorted(set(new["pkg_by_name"]) | set(baseline["pkg_by_name"]))
        lines_d = []
        for n in names:
            pm_n, pc_n = new["pkg_by_name"].get(n, (0, 0))
            pm_b, pc_b = baseline["pkg_by_name"].get(n, (0, 0))
            if pm_n + pc_n == 0 and pm_b + pc_b == 0:
                continue
            pct_n = line_pct(pm_n, pc_n) if pm_n + pc_n else float("nan")
            pct_b = line_pct(pm_b, pc_b) if pm_b + pc_b else float("nan")
            if pct_n == pct_n and pct_b == pct_b:
                lines_d.append(f"  {n}: LINE% baseline {pct_b:.2f}% → new {pct_n:.2f}% (Δ {pct_n - pct_b:+.2f} pp)")
        pkg_delta_txt = "\nPER-PACKAGE ΔLINE% (baseline vs new):\n" + "\n".join(lines_d[:12])
        if len(lines_d) > 12:
            pkg_delta_txt += f"\n  … ({len(lines_d) - 12} more packages)"

    def desc_block(criteria: str, verdict: str, detail: str) -> str:
        return f"""{criteria.strip()}

Result: {verdict} — {detail}""".strip()

    line_floor, branch_floor = 90.0, 80.0
    lp, bp = new["line_pct"], new["branch_pct"]
    has_bl = baseline is not None
    worst = new["packages"][0] if new["packages"] else ("n/a", float("nan"), 0, 0)
    best = new["packages"][-1] if new["packages"] else ("n/a", float("nan"), 0, 0)

    # Row 1 — Coverage Delta %
    if has_bl:
        if d_line < -2.0:
            v1, d1 = "FAIL", f"ΔLINE% = {d_line:+.2f} pp (below −2 pp FAIL band); new LINE% = {lp:.2f}%."
        elif d_line < 0 or lp < line_floor:
            v1, d1 = "WARN", (
                f"ΔLINE% = {d_line:+.2f} pp; new LINE% = {lp:.2f}% "
                f"({'meets' if lp >= line_floor else 'below'} {line_floor}% example floor); ΔBRANCH% = {d_branch:+.2f} pp."
            )
        elif lp >= line_floor:
            v1, d1 = "PASS", f"ΔLINE% = {d_line:+.2f} pp ≥ 0 and LINE% = {lp:.2f}% ≥ {line_floor}% (example policy)."
        else:
            v1, d1 = "WARN", f"ΔLINE% OK but LINE% = {lp:.2f}% under {line_floor}% floor."
    else:
        if lp >= line_floor:
            v1, d1 = "WARN", f"no --baseline — temporal ΔLINE% not scored; new LINE% = {lp:.2f}% meets {line_floor}% example floor (single-report only)."
        elif lp >= 85.0:
            v1, d1 = "WARN", f"no --baseline; new LINE% = {lp:.2f}% under {line_floor}% floor — add baseline to grade regression."
        else:
            v1, d1 = "FAIL", f"no --baseline; new LINE% = {lp:.2f}% in FAIL band vs {line_floor}% example floor."

    crit1 = """
PASS: ΔLINE% ≥ 0 and new LINE% meets team floor (e.g. ≥ 90%) on gated scope
WARN: −2 pp ≤ ΔLINE% < 0 OR new-code (diff) coverage 70–85% OR baseline XML missing so temporal Δ not scored
FAIL: ΔLINE% < −2 pp or new-code coverage < policy minimum OR new LINE% clearly under floor with no remediation plan"""

    pass1 = desc_block(crit1, v1, d1)

    # Row 2 — Discovery proxy (whole-project LINE%)
    if lp >= 85.0:
        v2, d2 = "PASS", f"whole-project LINE% proxy = {lp:.2f}% (treated as ≥ 85% discovery proxy band)."
    elif lp >= 70.0:
        v2, d2 = "WARN", f"LINE% = {lp:.2f}% in 70–85% WARN band; lowest package {worst[0] if new['packages'] else 'n/a'} at {worst[1]:.2f}%."
    else:
        v2, d2 = "FAIL", f"LINE% = {lp:.2f}% under 70% proxy FAIL threshold."

    crit2 = """
PASS: changed-line coverage ≥ 85% (proxy: whole-project LINE% ≥ 85% when diff plugin not run)
WARN: 70% ≤ proxy LINE% < 85%
FAIL: proxy LINE% < 70%"""

    pass2 = desc_block(crit2, v2, d2)

    # Row 3 — Deployment readiness
    sess_ok = new["sessions"] >= 1
    gate_line = lp >= line_floor
    gate_branch = bp >= branch_floor
    delta_ok = (not has_bl) or (d_line >= 0.0)
    if gate_line and gate_branch and delta_ok and sess_ok:
        v3 = "PASS"
        d3 = f"LINE% = {lp:.2f}%, BRANCH% = {bp:.2f}%, {new['sessions']} sessioninfo record(s); {'ΔLINE% = ' + f'{d_line:+.2f} pp' if has_bl else 'no baseline (single-report gate only)' }."
    elif (not gate_line or not gate_branch) and lp >= 85.0 and bp >= 75.0:
        v3, d3 = "WARN", f"near policy floor — LINE% = {lp:.2f}% (target ≥{line_floor}%), BRANCH% = {bp:.2f}% (target ≥{branch_floor}%); sessions = {new['sessions']}."
    else:
        v3 = "FAIL"
        parts = []
        if not gate_line:
            parts.append(f"LINE% {lp:.2f}% < {line_floor}%")
        if not gate_branch:
            parts.append(f"BRANCH% {bp:.2f}% < {branch_floor}%")
        if has_bl and not delta_ok:
            parts.append(f"ΔLINE% {d_line:+.2f} pp < 0")
        if not sess_ok:
            parts.append("no sessioninfo in report")
        d3 = "; ".join(parts) + "."

    crit3 = """
PASS: all gates green (LINE% and BRANCH% meet minima, optional ΔLINE% ≥ 0 vs baseline, report has sessioninfo)
WARN: one metric near floor or baseline missing so only single-report gate evaluated
FAIL: below minimum LINE/BRANCH floor, regression vs baseline, or broken report metadata"""

    pass3 = desc_block(crit3, v3, d3)

    # Row 4 — Ripple (package spread vs mean)
    pkgs = new["packages"]
    if pkgs:
        mean_pkg = sum(p[1] for p in pkgs) / len(pkgs)
        laggers = [p for p in pkgs if p[1] < mean_pkg - 10.0]
        worst_n, worst_p = pkgs[0][0], pkgs[0][1]
    else:
        mean_pkg, laggers, worst_n, worst_p = float("nan"), [], "n/a", float("nan")

    if not pkgs:
        v4, d4 = "WARN", "no package-level LINE data in report."
    elif len(laggers) == 0:
        v4, d4 = "PASS", f"no package >10 pp below mean package LINE% ({mean_pkg:.2f}%); weakest = {worst_n} at {worst_p:.2f}%."
    elif len(laggers) <= 2:
        v4, d4 = "WARN", f"{len(laggers)} package(s) >10 pp below mean ({mean_pkg:.2f}%): {', '.join(x[0] for x in laggers[:4])}."
    else:
        v4, d4 = "FAIL", f"{len(laggers)} packages lag >10 pp below mean LINE% {mean_pkg:.2f}% — hotspot concentration."

    crit4 = """
PASS: no business-critical package >10 pp below team average (proxy: mean of package LINE% in this report)
WARN: one or two packages lag >10 pp below mean without CRITICAL waiver
FAIL: many packages lag or CRITICAL package below floor"""

    pass4 = desc_block(crit4, v4, d4)

    # Row 5 — Fresh logic proxy (owner package LINE%)
    owner_pct = next((p[1] for p in new["packages"] if "owner" in p[0]), lp)
    if owner_pct >= 90.0:
        v5, d5 = "PASS", f"owner (or project) LINE% proxy = {owner_pct:.2f}% ≥ 90% example target."
    elif owner_pct >= 80.0:
        v5, d5 = "WARN", f"proxy LINE% = {owner_pct:.2f}% in 80–90% band — strengthen tests on changed controller paths."
    else:
        v5, d5 = "FAIL", f"proxy LINE% = {owner_pct:.2f}% under 80%; git-diff ∩ line coverage not measured — this is a single-report stand-in."

    crit5 = """
PASS: ≥ 90% on new/changed lines (proxy: representative package LINE% ≥ 90% when diff not available)
WARN: 80% ≤ proxy < 90%
FAIL: proxy < 80%"""

    pass5 = desc_block(crit5, v5, d5)

    # Row 6 — Structural health
    if lp >= line_floor and bp >= branch_floor:
        v6, d6 = "PASS", f"LINE% = {lp:.2f}% ≥ {line_floor}% and BRANCH% = {bp:.2f}% ≥ {branch_floor}% (example policy)."
    elif lp >= 85.0 and bp >= 75.0:
        v6, d6 = "WARN", f"close to floor — LINE% = {lp:.2f}%, BRANCH% = {bp:.2f}%; METHOD% = {new['method_pct']:.2f}%, CLASS% = {new['class_pct']:.2f}%."
    else:
        v6, d6 = "FAIL", f"LINE% = {lp:.2f}% or BRANCH% = {bp:.2f}% below example structural floors ({line_floor}% / {branch_floor}%)."

    crit6 = """
PASS: root LINE% ≥ 90% and BRANCH% ≥ 80% (example policy) with stable METHOD/CLASS counters
WARN: within ~5 pp of either floor on LINE or BRANCH
FAIL: clearly below structural floors"""

    pass6 = desc_block(crit6, v6, d6)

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

    rows: list[list[str]] = []

    # 1 Coverage Delta %
    ex1 = f"""
JACoCo XML (executed — new report): {new['path']}
  <report name="{new['report_name']}">
  Root <counter type="LINE" missed="{new['line_missed']}" covered="{new['line_covered']}"/>
  → LINE% = 100 × {new['line_covered']} / ({new['line_missed']}+{new['line_covered']}) = {new['line_pct']:.4f}%

BASELINE / DELTA:
  {"Second report provided: baseline LINE% = " + f"{baseline['line_pct']:.4f}%" + f" → ΔLINE% = {d_line:+.4f} pp (percentage points)" if baseline else "No --baseline file passed to this generator — temporal ΔLINE% not computed in this run."}

DIFF-COVERAGE PLUGIN (io.github.surpsg:diff-coverage-maven-plugin, profile **metrics-diff-coverage** on spring-petclinic):
  Run: mvn -Pmetrics-diff-coverage test diff-coverage:diffCoverage
  Typical console tail when there is no git diff vs ref: "| Total | no diff |"
  With local commits vs base, plugin reports line/branch/instruction ratios on **changed** lines only.

ALTERNATIVE (Gradle): gw-kit/delta-coverage-plugin — same idea (JaCoCo exec + git diff).
{diff_cov_snippet.strip()}
""".strip()

    method1 = """
Method 1 (two JaCoCo runs): Check out baseline commit → mvn test jacoco:report → save jacoco.xml as baseline;
  merge PR → mvn test jacoco:report → new.xml. Parse root LINE counters on both; ΔLINE% = LINE%_new − LINE%_baseline.

Method 2 (changed lines only): Configure diff-coverage-maven-plugin with jacoco.exec + git diff range; read plugin summary for % covered on changed lines.

Worked (if baseline == new file): ΔLINE% = 0.00 pp.
""".strip()

    rows.append(
        [
            "Coverage Delta",
            "Coverage Delta %",
            "JaCoCo XML + optional baseline XML; OR diff-coverage-maven-plugin / gw-kit delta-coverage (Gradle)",
            ex1,
            "PARTIAL — JaCoCo emits LINE missed/covered per scope, not “delta %”. Derive Δ by comparing two reports or use a diff-scoped plugin.",
            method1,
            "Percentage (%); percentage points (pp) for deltas",
            "ΔLINE% = 100×C_new/(M_new+C_new) − 100×C_base/(M_base+C_base)",
            pass1,
        ]
    )

    # 2 Discovery Power Assessment
    ex2 = f"""
FULL-PROJECT DISCOVERY PROXY (from single JaCoCo report — executed):
  Root LINE coverage = {new['line_pct']:.4f}% (executed lines in this test campaign)

PACKAGE SPREAD (structural “where tests reach” — same report):
  Lowest LINE%: {worst[0]} → {worst[1]:.2f}% (missed {worst[2]}, covered {worst[3]})
  Highest LINE%: {best[0]} → {best[1]:.2f}%

TRUE “discovery on **changed** lines” requires git diff ∩ line hits — use diff-coverage plugin output, not native jacoco.xml field.
""".strip()

    rows.append(
        [
            "Coverage Delta",
            "Discovery Power Assessment",
            "JaCoCo + Git + diff-coverage plugin (recommended); JaCoCo alone for whole-project LINE%",
            ex2,
            "NO — “discovery on new code” needs diff + coverage intersection. JaCoCo XML gives execution on built classes only.",
            "1. Run tests with jacoco agent. 2. Run diff-coverage with baseRef..headRef. 3. Read % of changed lines with ci>0 / total changed lines.\n\nWorked proxy (single report): root LINE% = {:.2f}%.".format(
                new["line_pct"]
            ),
            "Percentage (%); ratio on changed lines when using diff-coverage",
            "changed_line_coverage = covered_changed ÷ total_changed (from plugin)",
            pass2,
        ]
    )

    # 3 Deployment Readiness Guard
    ex3 = f"""
GATE INPUTS (executed from new jacoco.xml root):
  LINE% = {new['line_pct']:.2f}%   BRANCH% = {new['branch_pct']:.2f}%
  INSTRUCTION% = {new['ins_pct']:.2f}%   METHOD% = {new['method_pct']:.2f}%

Typical CI gate: fail build if new report LINE% < threshold OR if ΔLINE% vs main < 0 (when baseline supplied).
{"  ΔLINE% vs baseline = " + f"{d_line:+.2f} pp; ΔBRANCH% = {d_branch:+.2f} pp" if baseline else "  No baseline — temporal deltas not computed."}

sessioninfo (audit): {new['sessions']} <sessioninfo> element(s) in this report for traceability.
""".strip()

    rows.append(
        [
            "Coverage Delta",
            "Deployment Readiness Guard",
            "JaCoCo (jacoco:check thresholds) + CI comparing XML or Sonar new-code metrics",
            ex3,
            "PARTIAL — jacoco:check can enforce min LINE%; “delta vs main” is CI logic comparing two reports or Sonar.",
            "1. Parse root counters. 2. Compare to jacoco:check limits in pom. 3. Optionally fail if ΔLINE% negative vs stored baseline.",
            "Boolean pass/fail in CI; percentages as inputs",
            "pass = (LINE% ≥ min) ∧ (BRANCH% ≥ min_branch) ∧ (optional ΔLINE% ≥ 0)",
            pass3,
        ]
    )

    # 4 Ripple Effect Mapping
    pkg_lines = "\n".join(
        f"  {name}: LINE%={pct:.2f}% (missed {pm}, covered {pc})"
        for name, pct, pm, pc in new["packages"]
    )
    ex4 = f"""
PACKAGE-LEVEL RIPPLE (same build — executed):
{pkg_lines}

Interpretation: **system** package lower LINE% than **model**/**vet** indicates where untested paths cluster (“ripple” from shared config / error paths).
Cross-commit ripple: compare same package counters between baseline.xml and new.xml (not run here unless --baseline).
{pkg_delta_txt}
""".strip()

    rows.append(
        [
            "Coverage Delta",
            "Ripple Effect Mapping",
            "JaCoCo package counters in jacoco.xml",
            ex4,
            "NO — Ripple map is derived by diffing package LINE% across reports or ranking packages in one report.",
            "Method 1: Single report — sort packages by LINE% ascending (hotspots). Method 2: Two reports — ΔLINE% per package = pct_new − pct_base.",
            "Percentage (%) per package; pp for deltas",
            "ΔLINE%_pkg = LINE%_new(pkg) − LINE%_baseline(pkg)",
            pass4,
        ]
    )

    # 5 Fresh Logic Proofing
    ex5 = """
FRESH LOGIC (new/changed code) is **not** a native JaCoCo XML aggregate.

Pipeline: git diff --name-only base…head → intersect sourcefile lines with jacoco line elements where ci>0.

Tooling: diff-coverage-maven-plugin, Sonar “Coverage on New Code”, or Codecov PR diff.

This workspace single-report proxy: owner package LINE% = {:.2f}% (many controller changes land here in typical PRs).
""".strip().format(
        next((p[1] for p in new["packages"] if "owner" in p[0]), new["line_pct"])
    )

    rows.append(
        [
            "Coverage Delta",
            "Fresh Logic Proofing",
            "Git + JaCoCo line table + diff-coverage / Sonar",
            ex5,
            "NO — Derive from diff ∩ per-line ci/mi in jacoco.xml (or plugin that does this join).",
            "1. List changed lines from git. 2. For each (file,line), read <line nr> ci/mi from jacoco.xml. 3. fresh_proof = count(ci>0 on changed) ÷ count(changed lines).",
            "Percentage (%) on changed lines",
            "fresh_coverage = |{changed lines with ci>0}| ÷ |changed lines|",
            pass5,
        ]
    )

    # 6 Structural Health Benchmarking
    ex6 = f"""
STRUCTURAL COUNTERS (report root — executed):
  INSTRUCTION: missed={new['ins_missed']} covered={new['ins_covered']} → INSTRUCTION% = {new['ins_pct']:.4f}%
  LINE: missed={new['line_missed']} covered={new['line_covered']} → LINE% = {new['line_pct']:.4f}%
  BRANCH: missed={new['branch_missed']} covered={new['branch_covered']} → BRANCH% = {new['branch_pct']:.4f}%
  METHOD: missed={new['method_missed']} covered={new['method_covered']} → METHOD% = {new['method_pct']:.4f}%
  CLASS: missed={new['class_missed']} covered={new['class_covered']} → CLASS% = {new['class_pct']:.4f}%
  COMPLEXITY: missed={new['cx_missed']} covered={new['cx_covered']} → coverage ratio = {new['cx_pct']:.4f}% (JaCoCo complexity counter)

Benchmark: compare METHOD/CLASS/INSTRUCTION ratios between releases using two XMLs; single snapshot establishes current structural baseline.

Repository validation: spring-petclinic contains instrumentable Java + tests — suitable for JaCoCo and delta workflows.
""".strip()

    rows.append(
        [
            "Coverage Delta",
            "Structural Health Benchmarking",
            "JaCoCo jacoco.xml (root + package counters)",
            ex6,
            "YES — INSTRUCTION, LINE, BRANCH, METHOD, CLASS counters exist on <report> and <package>.",
            "1. Read root counters. 2. Compute LINE%, BRANCH%. 3. Compare to prior release XML for benchmark trend.",
            "Percentages; integer instruction/line counts",
            "LINE% = 100 × C/(M+C) per scope",
            pass6,
        ]
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        w.writerow(header)
        for row in rows:
            w.writerow(row)

    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
