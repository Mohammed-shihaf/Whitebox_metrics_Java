"""Generate all_uses_coverage_metrics.tsv for All Uses Coverage (Java) from JaCoCo XML + repo validation notes."""
from __future__ import annotations

import argparse
import csv
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


DEFAULT_JACOCO_COMMONS = Path(r"d:\Java\commons-lang\target\site\jacoco\jacoco.xml")
DEFAULT_JACOCO_PET = Path(r"d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml")
OUT = Path(r"d:\Java\all_uses_coverage_metrics.tsv")


def root_counter(elem: ET.Element, typ: str) -> tuple[int, int] | None:
    for c in elem.findall("counter"):
        if c.get("type") == typ:
            return int(c.get("missed", "0")), int(c.get("covered", "0"))
    return None


def line_pct(m: int, c: int) -> float:
    t = m + c
    return (100.0 * c / t) if t else float("nan")


def desc_block(criteria: str, verdict: str, detail: str) -> str:
    return f"""{criteria.strip()}

Result: {verdict} — {detail}""".strip()


def collect_pilot_lines(root: ET.Element, pilot_name: str) -> list[tuple[int, int, int, int, int]]:
    out: list[tuple[int, int, int, int, int]] = []
    for sf in root.iter("sourcefile"):
        if sf.get("name") == pilot_name:
            for ln in sf.findall("line"):
                out.append(
                    (
                        int(ln.get("nr", 0)),
                        int(ln.get("mi", 0)),
                        int(ln.get("ci", 0)),
                        int(ln.get("mb", 0)),
                        int(ln.get("cb", 0)),
                    )
                )
            break
    return out


def pick_pilot_sourcefile(root: ET.Element, preferred: list[str]) -> str:
    names: set[str] = set()
    for sf in root.iter("sourcefile"):
        n = sf.get("name", "")
        if n:
            names.add(n)
    for p in preferred:
        if p in names:
            return p
    best, best_n = "", 0
    for sf in root.iter("sourcefile"):
        n = sf.get("name", "")
        k = len(sf.findall("line"))
        if k > best_n:
            best_n = k
            best = n
    return best or "unknown"


def method_line_worst(root: ET.Element) -> tuple[str, str, str, int, int]:
    """Return (pkg, class_name, method_name, line_missed, line_covered) with highest LINE missed."""
    best: tuple[str, str, str, int, int] = ("", "", "", 0, 0)
    high_miss = -1
    for pkg in root.findall("package"):
        pname = pkg.get("name", "")
        for cls in pkg.findall("class"):
            cname = cls.get("name", "")
            for meth in cls.findall("method"):
                mname = meth.get("name", "")
                lc = root_counter(meth, "LINE")
                if not lc:
                    continue
                miss, cov = lc
                if miss > high_miss:
                    high_miss = miss
                    best = (pname, cname, mname, miss, cov)
    return best


def main() -> None:
    ap = argparse.ArgumentParser(description="Build All Uses Coverage metrics TSV from JaCoCo XML.")
    ap.add_argument(
        "--jacoco",
        type=Path,
        default=None,
        help="Path to jacoco.xml (defaults: commons-lang if present, else spring-petclinic)",
    )
    ap.add_argument("--output", type=Path, default=OUT)
    ap.add_argument(
        "--pilot-sourcefile",
        type=str,
        default="",
        help="e.g. NamedEntity.java or StringUtils.java — auto-picked if omitted",
    )
    args = ap.parse_args()

    jacoco_path = args.jacoco
    if jacoco_path is None:
        jacoco_path = DEFAULT_JACOCO_COMMONS if DEFAULT_JACOCO_COMMONS.is_file() else DEFAULT_JACOCO_PET

    pet_src_named_entity = Path(r"d:\Java\spring-petclinic\src\main\java\org\springframework\samples\petclinic\model\NamedEntity.java")
    commons_root = Path(r"d:\Java\commons-lang\src\main\java")
    pet_report_exists = DEFAULT_JACOCO_PET.is_file()
    commons_report_exists = DEFAULT_JACOCO_COMMONS.is_file()

    validation_block = f"""
REPOSITORY / ARTIFACT VALIDATION (All Uses Coverage — Java):
1) spring-petclinic (d:\\Java\\spring-petclinic):
   • Source suitable: YES for **pilot** data-flow examples — e.g. NamedEntity.java defines field `name` and **uses** it in getName/setName/toString (including a null branch on the use of getName()).
   • Expected for metrics: compiled `.class` + **jacoco.xml** after `mvn test jacoco:report` (line probes: nr,mi,ci,mb,cb; counters at report/package/class/method).
   • jacoco.xml present in workspace: {"YES — " + str(DEFAULT_JACOCO_PET) if pet_report_exists else "NO — run Maven with JaCoCo to generate target/site/jacoco/jacoco.xml"}.
   • NamedEntity.java on disk: {"YES — " + str(pet_src_named_entity) if pet_src_named_entity.is_file() else "MISSING"}.

2) commons-lang (d:\\Java\\commons-lang):
   • Source tree: {"YES — " + str(commons_root) if commons_root.is_dir() else "not found at expected path"}.
   • jacoco.xml: {"YES — " + str(DEFAULT_JACOCO_COMMONS) if commons_report_exists else "NO"}.

TRUE All-Uses % needs a **static use set U** (def→use pairs or use sites) from ASM-DefUse / Spoon / ba-dua, then join with execution. JaCoCo XML does **not** enumerate uses; it instruments **lines/branches/instructions** only — tables below use JaCoCo as **execution witness** plus explicit proxies.
""".strip()

    if not jacoco_path.is_file():
        raise SystemExit(
            f"Missing JaCoCo report: {jacoco_path}\n"
            "Run: mvn test jacoco:report (commons-lang or spring-petclinic) so line/counter elements exist."
        )

    tree = ET.parse(jacoco_path)
    root = tree.getroot()
    report_name = root.get("name", "")
    lm, lc = root_counter(root, "LINE") or (0, 0)
    bm, bc = root_counter(root, "BRANCH") or (0, 0)
    im, ic = root_counter(root, "INSTRUCTION") or (0, 0)
    root_line_pct = line_pct(lm, lc)
    root_branch_pct = line_pct(bm, bc)
    root_ins_pct = line_pct(im, ic)
    total_exec_lines = lm + lc

    sessions = [
        (s.get("id", ""), s.get("start", ""), s.get("dump", ""))
        for s in root.findall("sessioninfo")
    ]

    preferred = []
    if args.pilot_sourcefile:
        preferred.append(args.pilot_sourcefile)
    preferred.extend(
        [
            "NamedEntity.java",
            "StringUtils.java",
            "CharSequenceUtils.java",
            "ObjectUtils.java",
        ]
    )
    pilot_name = pick_pilot_sourcefile(root, preferred)
    pilot_lines = collect_pilot_lines(root, pilot_name)
    pilot_txt = "\n".join(
        f"  line {nr}: mi={mi} ci={ci} mb={mb} cb={cb}" for nr, mi, ci, mb, cb in pilot_lines[:25]
    )
    if len(pilot_lines) > 25:
        pilot_txt += f"\n  … ({len(pilot_lines) - 25} more lines)"

    ghost_by_pkg: dict[str, int] = defaultdict(int)
    ghost_total = 0
    branch_lines_total = 0
    branch_balanced = 0
    one_sided = 0
    high_mi_partial = 0
    for pkg in root.findall("package"):
        pname = pkg.get("name", "")
        for sf in pkg.findall("sourcefile"):
            for ln in sf.findall("line"):
                mi = int(ln.get("mi", "0"))
                ci = int(ln.get("ci", "0"))
                mb = int(ln.get("mb", "0"))
                cb = int(ln.get("cb", "0"))
                if mi > 0 and ci == 0:
                    ghost_total += 1
                    ghost_by_pkg[pname] += 1
                if mb + cb > 0:
                    branch_lines_total += 1
                    if mb == 0 and cb > 0:
                        branch_balanced += 1
                    if mb > 0 and cb == 0:
                        one_sided += 1
                if mi >= 4 and ci > 0:
                    high_mi_partial += 1

    branch_proxy = (
        (100.0 * branch_balanced / branch_lines_total) if branch_lines_total else float("nan")
    )
    wpkg, wcls, wmname, wmiss, wcov = method_line_worst(root)
    short_cls = wcls.split("/")[-1] if "/" in wcls else wcls

    # All-Uses proxy: line coverage as lower bound on "any use on line executed" (weak)
    all_uses_proxy = root_line_pct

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

    # --- Row verdicts (policy examples) ---
    c1 = """
PASS: Execution witness shows high LINE% on data-transform paths AND session-bound XML
WARN: LINE% acceptable but heavy INSTRUCTION misses on data-heavy methods OR single session only
FAIL: Cannot load jacoco.xml / zero executable lines / no sessioninfo"""

    if root_line_pct >= 90 and len(sessions) >= 1 and total_exec_lines > 0:
        v1, d1 = "PASS", f"LINE%={root_line_pct:.2f}%, {len(sessions)} session(s), executable lines={total_exec_lines}; pilot {pilot_name} excerpt in Example."
    elif root_line_pct >= 80:
        v1, d1 = "WARN", f"LINE%={root_line_pct:.2f}% — review INSTRUCTION misses on hot methods."
    else:
        v1, d1 = "FAIL", f"LINE%={root_line_pct:.2f}% below example gate or report thin."

    c2 = """
PASS: BRANCH% meets floor AND pilot branch lines show mb=0 where dual outcomes required
WARN: BRANCH% near floor OR isolated mb>0 on guards influencing data uses
FAIL: Critical predicates one-sided (mb>0, cb=0) on data-dependent branches"""

    pilot_branchy = [x for x in pilot_lines if x[3] + x[4] > 0]
    pilot_mb_ok = all(x[3] == 0 for x in pilot_branchy) if pilot_branchy else True
    if root_branch_pct >= 80 and pilot_mb_ok:
        v2, d2 = "PASS", f"BRANCH%={root_branch_pct:.2f}%; pilot {pilot_name} branch lines balanced (mb=0 where probed)."
    elif root_branch_pct >= 70:
        v2, d2 = "WARN", f"BRANCH%={root_branch_pct:.2f}%; inspect mb/cb on guards affecting uses."
    else:
        v2, d2 = "FAIL", f"BRANCH%={root_branch_pct:.2f}% or pilot shows persistent mb>0."

    c3 = """
PASS: Path proxy ≥85% of branch-instrumented lines fully hit (mb=0, cb>0)
WARN: 70–85% OR legacy debt documented
FAIL: <70% — many decision paths not witnessed"""

    if branch_proxy >= 85:
        v3, d3 = "PASS", f"path correlation proxy={branch_proxy:.2f}% ({branch_balanced}/{branch_lines_total} lines)."
    elif branch_proxy >= 70:
        v3, d3 = "WARN", f"proxy={branch_proxy:.2f}% in mid band."
    else:
        v3, d3 = "FAIL", f"proxy={branch_proxy:.2f}% — weak branch path witness."

    c4 = """
PASS: min(LINE%, BRANCH%) ≥ example dual threshold (e.g. 88/78) on gated scope
WARN: one dimension lags with remediation plan
FAIL: both LINE and BRANCH weak on scope under test"""

    dual = min(root_line_pct, root_branch_pct)
    if dual >= 88:
        v4, d4 = "PASS", f"min(LINE%,BRANCH%)={dual:.2f}%."
    elif dual >= 75:
        v4, d4 = "WARN", f"min(LINE%,BRANCH%)={dual:.2f}%."
    else:
        v4, d4 = "FAIL", f"min(LINE%,BRANCH%)={dual:.2f}%."

    c5 = """
PASS: ghost lines ≤ policy cap (e.g. ≤15) on production scope
WARN: moderate ghosts OR clustered in legacy package
FAIL: large ghost count on hot modules"""

    if ghost_total <= 15:
        v5, d5 = "PASS", f"ghost lines (mi>0,ci=0)={ghost_total}."
    elif ghost_total <= 40:
        v5, d5 = "WARN", f"ghost lines={ghost_total}."
    else:
        v5, d5 = "FAIL", f"ghost lines={ghost_total}."

    c6 = """
PASS: one-sided branch lines (mb>0,cb=0) = 0 on CRITICAL guards
WARN: ≤5 project-wide on non-critical code
FAIL: many one-sided lines OR CRITICAL comparator never flips"""

    if one_sided == 0:
        v6, d6 = "PASS", "no mb>0,cb=0 lines in this report."
    elif one_sided <= 5:
        v6, d6 = "WARN", f"{one_sided} one-sided branch line(s)."
    else:
        v6, d6 = "FAIL", f"{one_sided} one-sided branch line(s)."

    c7 = """
PASS: worst method LINE missed ≤ policy (e.g. ≤8) after exclusions OR covered call graph to pilot
WARN: single heavy method with misses but isolated
FAIL: callee-heavy methods dominate misses without IT coverage"""

    if wmiss <= 8:
        v7, d7 = "PASS", f"worst method LINE missed={wmiss} ({short_cls}.{wmname})."
    elif wmiss <= 20:
        v7, d7 = "WARN", f"worst method LINE missed={wmiss} ({short_cls}.{wmname})."
    else:
        v7, d7 = "FAIL", f"worst method LINE missed={wmiss} — strengthen inter-procedural tests."

    c8 = """
PASS: 0 ghost lines on modules tagged CRITICAL for use-witness
WARN: bounded ghosts with backlog
FAIL: ghost rate high on API surface"""

    gr = (100.0 * ghost_total / total_exec_lines) if total_exec_lines else 0.0
    if ghost_total == 0:
        v8, d8 = "PASS", "0 ghost lines — every probed executable line got ≥1 hit in this run."
    elif gr <= 8.0:
        v8, d8 = "WARN", f"ghost rate={gr:.2f}% ({ghost_total} lines)."
    else:
        v8, d8 = "FAIL", f"ghost rate={gr:.2f}% — likely unexecuted **use sites** on those lines (proxy)."

    c9 = """
PASS: ≥1 sessioninfo, report name set, root counters self-consistent
WARN: single session or missing optional metadata
FAIL: no sessioninfo / empty LINE counter"""

    if len(sessions) >= 1 and report_name and total_exec_lines > 0:
        v9, d9 = "PASS", f"report={report_name!r}, sessions={len(sessions)}, LINE total={total_exec_lines}."
    else:
        v9, d9 = "FAIL", "audit metadata incomplete."

    c10 = """
PASS: formal AllUses% ≥ 90% once |U| from static DU and witnesses joined
WARN: 75–90% OR only JaCoCo LINE% proxy reported
FAIL: <75% OR proxy abused as formal All-Uses without |U|"""

    if all_uses_proxy >= 90:
        v10, d10 = "WARN", f"JaCoCo LINE%={all_uses_proxy:.2f}% is **not** formal All-Uses% — obtain |U| from static tool; proxy suggests strong line witness."
    elif all_uses_proxy >= 75:
        v10, d10 = "WARN", f"LINE% proxy={all_uses_proxy:.2f}%; still require static use enumeration for true AllUses%."
    else:
        v10, d10 = "FAIL", f"LINE% proxy={all_uses_proxy:.2f}% low; formal All-Uses unknown without |U|."

    ex_common = f"""
{validation_block}

JACOCO REPORT USED: {jacoco_path.resolve()}
  report name="{report_name}"
  Root counters (example types): LINE missed={lm} covered={lc} → {root_line_pct:.4f}%
    BRANCH missed={bm} covered={bc} → {root_branch_pct:.4f}%
    INSTRUCTION missed={im} covered={ic} → {root_ins_pct:.4f}%

SESSIONINFO (sample):
{chr(10).join(f'  id="{a}" start="{b}" dump="{c}"' for a, b, c in sessions[:3])}

PILOT SOURCEFILE: {pilot_name} — per-line probes (nr, mi, ci, mb, cb):
{pilot_txt or "  (no line elements — unexpected)"}

AGGREGATES FOR PROXIES:
  Ghost lines (mi>0, ci=0): {ghost_total}  |  Branch lines (mb+cb>0): {branch_lines_total}
  Branch-balanced lines (mb=0, cb>0): {branch_balanced}  |  One-sided (mb>0, cb=0): {one_sided}
  High mi partial lines (mi≥4, ci>0): {high_mi_partial}
""".strip()

    ex_ref = f"""
(Same jacoco.xml as row “Data Processing Validation”: {jacoco_path.resolve()}; report="{report_name}".)

ROLL-UPS: LINE%={root_line_pct:.2f}%  BRANCH%={root_branch_pct:.2f}%  INSTRUCTION%={root_ins_pct:.2f}%
PILOT {pilot_name}: {len(pilot_lines)} instrumented lines in XML  |  Ghost lines: {ghost_total}
Branch proxy: {branch_proxy:.2f}% balanced of {branch_lines_total} branch-instrumented lines
Worst method LINE missed: {wmiss} ({short_cls}.{wmname})
""".strip()

    sess0 = sessions[0] if sessions else ("", "", "")
    dump_span_s = (int(sess0[2]) - int(sess0[1])) / 1000.0 if len(sess0) >= 3 and sess0[1].isdigit() and sess0[2].isdigit() else 0.0
    pilot_sample_branch = next((x for x in pilot_lines if x[3] + x[4] > 0), None)
    if pilot_sample_branch:
        psb_txt = f"pilot {pilot_name} line {pilot_sample_branch[0]}: mb={pilot_sample_branch[3]} cb={pilot_sample_branch[4]}"
    else:
        psb_txt = f"pilot {pilot_name}: no branch probes in sampled lines"

    method_calc_1 = f"""
Method 1 (primary — this repo run):
  1) Open {jacoco_path.resolve()} and locate <report name="…">.
  2) Read <counter type="LINE" missed="{lm}" covered="{lc}"/> → executable lines = {lm}+{lc} = {total_exec_lines}.
  3) LINE% = 100 × {lc} ÷ ({lm}+{lc}) = {root_line_pct:.4f}% (this build: {root_line_pct:.2f}%).
  4) Read <counter type="INSTRUCTION" missed="{im}" covered="{ic}"/> → INSTRUCTION% = 100 × {ic} ÷ ({im}+{ic}) = {root_ins_pct:.4f}%.
  5) Read <sessioninfo id="…" start="…" dump="…"/> — this report has {len(sessions)} session block(s); first id={sess0[0]!r}, dump−start ≈ {dump_span_s:.1f}s.
Method 2 (formal data-flow validation): export use sites |U| from ASM-DefUse/Spoon/ba-dua on the same bytecode revision; mark a use witnessed only if your policy’s probes (line/branch) are satisfied in this XML.
Worked (this jacoco.xml): LINE%={root_line_pct:.2f}%, INSTRUCTION%={root_ins_pct:.2f}%, sessions={len(sessions)}.
""".strip()

    method_calc_2 = f"""
Method 1 (project BRANCH roll-up — this repo):
  1) At report root read <counter type="BRANCH" missed="{bm}" covered="{bc}"/>.
  2) BRANCH% = 100 × {bc} ÷ ({bm}+{bc}) = {root_branch_pct:.4f}% (this build: {root_branch_pct:.2f}%).
Method 2 (guard / logic influence on uses):
  1) Map a source predicate to <line nr="…" mb="…" cb="…"/> under package/class/sourcefile.
  2) Example from this report: {psb_txt} — interpret mb as missed branch outcomes, cb as covered outcomes on that line.
Worked (this jacoco.xml): BRANCH%={root_branch_pct:.2f}%; {psb_txt}.
""".strip()

    method_calc_3 = f"""
Method 1 (JaCoCo path proxy used in this table — full XML scan):
  1) For every <line> under package/sourcefile, if mb+cb>0 count as branch-instrumented line → this repo: {branch_lines_total} lines.
  2) If mb=0 and cb>0 count as “all recorded branch sides covered” → {branch_balanced} lines.
  3) Proxy% = 100 × {branch_balanced} ÷ {branch_lines_total} = {branch_proxy:.4f}% (rounded {branch_proxy:.2f}%).
Method 2 (strict path correlation): build path set P from CFG tool; for each path require mapped lines/branches satisfied in jacoco.xml; path_corr% = satisfied_paths ÷ |P| (not computed in this generator).
Worked (this jacoco.xml): {branch_balanced}/{branch_lines_total} = {branch_proxy:.2f}%.
""".strip()

    method_calc_4 = f"""
Method 1 (dual witness — this repo):
  1) LINE% from root = {root_line_pct:.4f}% (missed {lm}, covered {lc}).
  2) BRANCH% from root = {root_branch_pct:.4f}% (missed {bm}, covered {bc}).
  3) INSTRUCTION% from root = {root_ins_pct:.4f}% (missed {im}, covered {ic}).
  4) Composite used in policy example: min(LINE%, BRANCH%) = min({root_line_pct:.2f}%, {root_branch_pct:.2f}%) = {dual:.2f}%.
Method 2 (per-package): repeat step 1–2 on each <package> counter type LINE/BRANCH; gate packages below floor individually.
Worked (this jacoco.xml): min(LINE%,BRANCH%)={dual:.2f}%.
""".strip()

    method_calc_5 = f"""
Method 1 (ghost lines — this repo XML scan):
  1) Count <line> where mi>0 and ci=0 → ghost_total = {ghost_total}.
  2) Executable line pool from root LINE counter: {lm}+{lc} = {total_exec_lines}.
  3) Ghost rate = 100 × {ghost_total} ÷ {total_exec_lines} = {gr:.4f}% (rounded {gr:.2f}%).
Method 2 (use-level gaps): intersect ghost line set with static use→line map; gap_uses = |{{uses whose line is ghost}}|.
Method 3 (heavy partial): count lines with mi≥4 and ci>0 → this repo: {high_mi_partial} lines (possible partial instruction coverage on those lines).
Worked (this jacoco.xml): ghosts={ghost_total}, ghost_rate={gr:.2f}%, high_mi_partial={high_mi_partial}.
""".strip()

    method_calc_6 = f"""
Method 1 (one-sided branch lines — this repo):
  1) Scan all <line> elements; count where mb>0 and cb=0 → one_sided = {one_sided}.
  2) Optional: restrict scan to CRITICAL sourcefiles per policy (not done here — project-wide count).
Method 2 (per guard): for line nr L read mb,cb; FAIL if policy requires dual outcomes and mb>0 with cb=0.
Worked (this jacoco.xml): one_sided branch lines = {one_sided}.
""".strip()

    method_calc_7 = f"""
Method 1 (worst method by LINE missed — this repo):
  1) Iterate every <method> under <class> under <package>.
  2) Read <counter type="LINE" missed="M" covered="C"/> on each method; track maximum M.
  3) This build: maximum LINE missed = {wmiss} on method {wmname!r} in class {short_cls!r} (package {wpkg!r}), with LINE covered = {wcov} on that method.
Method 2 (remediation): add tests from public/API entrypoints that invoke call chains reaching {short_cls}.{wmname}; re-run jacoco:report and diff M.
Worked (this jacoco.xml): worst hotspot {short_cls}.{wmname} LINE missed={wmiss}, covered={wcov}.
""".strip()

    method_calc_8 = f"""
Method 1 (ghost lines only — JaCoCo, this repo):
  1) ghost_lines = {ghost_total} (mi>0, ci=0 project-wide as scanned from XML).
  2) ghost_rate = 100 × {ghost_total} ÷ {total_exec_lines} = {gr:.2f}%.
Method 2 (ghost **uses** — requires extra tool):
  1) Static DU export: list each use u with (class, line).
  2) ghost_uses = count of u where line(u) appears as ghost in step 1.
Worked JaCoCo-only (this XML): {ghost_total} ghost lines; rate {gr:.2f}%. Formal ghost-use count needs DU join (not in jacoco.xml).
""".strip()

    method_calc_9 = f"""
Method 1 (XML fields — this repo):
  1) Count <sessioninfo> elements → {len(sessions)}.
  2) Read report @name → {report_name!r}.
  3) Verify root LINE missed+covered = {lm}+{lc} = {total_exec_lines} > 0.
  4) First session: id={sess0[0]!r}, start={sess0[1]}, dump={sess0[2]} (epoch ms).
Method 2 (CI integrity): sha256sum jacoco.xml; store with git SHA and JaCoCo plugin version from the build that produced target/site/jacoco/.
Worked (this jacoco.xml): {len(sessions)} session(s); report name present; LINE total {total_exec_lines}.
""".strip()

    method_calc_10 = f"""
Method 1 (formal All-Uses % — not emitted by JaCoCo):
  1) Static tool produces finite use set U (count |U|).
  2) For each use u, map to required probes (lines/branches) in bytecode.
  3) Mark u witnessed if this run’s jacoco.xml satisfies those probes (or use per-test exec merge).
  4) AllUses% = 100 × (witnessed count) ÷ |U|.
Method 2 (this repo **proxy only** — do not equate with AllUses%):
  LINE% from root = 100 × {lc} ÷ ({lm}+{lc}) = {root_line_pct:.4f}% — reported here as execution witness strength, **not** |U|-relative coverage.
Worked: formal AllUses% **not computed** without |U|; LINE% proxy = {root_line_pct:.2f}%.
""".strip()

    rows: list[list[str]] = []

    rows.append(
        [
            "All Uses Coverage",
            "Data Processing Validation",
            "JaCoCo jacoco.xml (execution) + static DU / ba-dua for true use sets",
            ex_common,
            "PARTIAL — JaCoCo validates **execution on bytecode lines**, not a labeled “data processing” metric. Formal validation pairs static defs/uses with runtime hits.",
            method_calc_1,
            "Percentages; integer probes; session timestamps",
            "processing_ok = policy(LINE%, INSTRUCTION%, session count, static DU agreement)",
            desc_block(c1, v1, d1),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Logic Influence Assessment",
            "JaCoCo BRANCH + line mb/cb",
            f"""
{ex_ref}

FOCUS: predicates that gate whether a **use** of a value runs (branch outcomes); pilot branch lines listed in row 1.
""".strip(),
            "NO — “logic influence” is derived: mb/cb on lines that control data-flow paths.",
            method_calc_2,
            "Branch integers per line; BRANCH% rollup",
            "influence_ok(line) = policy on mb,cb for guards that affect uses",
            desc_block(c2, v2, d2),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Path Correlation Mapping",
            "JaCoCo line + branch probes (CFG path proxy)",
            f"""
{ex_ref}

INTERPRETATION: sequences of ci>0 lines + balanced branches approximate **correlated paths** to use sites; not full path enumeration.
""".strip(),
            "NO — explicit path IDs absent; correlate static path set with probe satisfaction.",
            method_calc_3,
            "Path counts; satisfaction ratio",
            "path_corr% = |paths with all probes hit| ÷ |P|",
            desc_block(c3, v3, d3),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Comprehensive Data Proofing",
            "JaCoCo LINE + BRANCH + INSTRUCTION rollups",
            f"""
{ex_ref}

“Comprehensive proof” proxy: combine LINE% and BRANCH% on scope — dual witness that data-bearing statements and decisions were exercised.
""".strip(),
            "PARTIAL — Proof is team policy combining counters; JaCoCo does not know “data” vs “control” abstractly.",
            method_calc_4,
            "Percents; optional package table",
            "proof_score = f(LINE%, BRANCH%, INSTRUCTION%)",
            desc_block(c4, v4, d4),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Data Flow Gap Analysis",
            "JaCoCo ghost lines + high-mi partial lines",
            f"""
{ex_ref}

GAPS: lines never hit (ghost) or partially hit (high mi with some ci) imply **possible** missed uses on those lines (high_mi_partial={high_mi_partial}).
""".strip(),
            "YES — mi,ci per line are native; rank by mi and ghost status.",
            method_calc_5,
            "Line counts; mi integers",
            "gap_lines = |{{lines: ghost ∨ heavy partial}} ∩ uses_scope|",
            desc_block(c5, v5, d5),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Ambiguity Resolution",
            "JaCoCo branch probes mb/cb",
            f"""
{ex_ref}

AMBIGUITY PROXY: both branch outcomes exercised (cb>0, mb→0) reduces ambiguity about which **use** path ran; one_sided={one_sided}.
""".strip(),
            "PARTIAL — Resolved ambiguity needs spec + tests; JaCoCo shows probe balance only.",
            method_calc_6,
            "Counts of one-sided vs balanced lines",
            "ambiguous_ok = NOT (mb>0 ∧ cb=0) on required guards",
            desc_block(c6, v6, d6),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Inter-procedural Tracking",
            "JaCoCo method/class LINE counters + call-stack tests (manual/IT)",
            f"""
{ex_ref}

INTER-PROCEDURAL: JaCoCo aggregates per method — example worst LINE misses:
  package={wpkg!r} method={wmname!r} LINE missed={wmiss} covered={wcov}
""".strip(),
            "NO — No dynamic call-graph edge coverage in jacoco.xml; use method counters + integration tests.",
            method_calc_7,
            "LINE missed/covered per method",
            "track_ok = callee LINE gaps cleared for CRITICAL call edges",
            desc_block(c7, v7, d7),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Ghost Use Identification",
            "JaCoCo ghost lines (mi>0, ci=0) + static use map",
            f"""
{ex_ref}

GHOST **USE** (strict): requires static map of use sites → lines; ghost line ∩ use site = unexecuted use.
This report lists **ghost lines** project-wide: {ghost_total}
""".strip(),
            "PARTIAL — JaCoCo gives ghost **lines**; “ghost use” needs static use→line binding.",
            method_calc_8,
            "Integer ghost use count (after join)",
            "|{{uses on lines with mi>0,ci=0}}|",
            desc_block(c8, v8, d8),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "Data Integrity Audit",
            "JaCoCo sessioninfo + report metadata + CI SHA (external)",
            f"""
{ex_ref}

AUDIT: sessioninfo ties XML to jacoco.exec dump window; pair with git SHA in CI for integrity.
Sessions in XML: {len(sessions)}
""".strip(),
            "YES — sessioninfo id/start/dump; full chain is CI policy.",
            method_calc_9,
            "Strings; epoch ms",
            "integrity_ok = (hash match) ∧ (session matches pipeline)",
            desc_block(c9, v9, d9),
        ]
    )

    rows.append(
        [
            "All Uses Coverage",
            "All-Uses Coverage %",
            "Static DU / ba-dua (|U|) + JaCoCo execution witness",
            f"""
{ex_ref}

FORMULA (conceptual): AllUses% = 100 × |{{uses in U witnessed by tests}}| ÷ |U|.
JACOCO **ONLY** LOWER BOUND: executing a line does not prove every distinct **use** on that bytecode line was witnessed — you still need U from static analysis.

PROXY REPORTED THIS RUN: LINE% = {root_line_pct:.4f}% (weak stand-in until |U| exported).
""".strip(),
            "NO — JaCoCo does not emit All-Uses %; compute after exporting U and join rules.",
            method_calc_10,
            "Percentage (%)",
            "AllUses% = 100 × |witnessed uses| ÷ |U|",
            desc_block(c10, v10, d10),
        ]
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        w.writerow(header)
        w.writerows(rows)

    print(f"Wrote {len(rows)} rows to {args.output} (pilot={pilot_name}, jacoco={jacoco_path})")


if __name__ == "__main__":
    main()
