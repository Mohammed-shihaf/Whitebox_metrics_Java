"""Generate statement_coverage_spotbugs_metrics.tsv with multiline example + pass/fail cells."""
import csv
from pathlib import Path


def main() -> None:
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

    ex1 = """
NO PER-TEST FIELDS IN SPOTBUGS XML (BugCollection / FindBugsSummary):
  FindBugsSummary: total_classes=47 total_bugs=12 total_size=12400 java_version=21.0.3 cpu_seconds=14.2
    ClassStats: com.acme.billing.InvoiceService bugs=2
    No attributes: coveredLines, missedLines, or owningTestMethod

CRITICAL SIGNAL MISSING (cannot answer "which test covers line 88?"):
  InvoiceService.java line 88: business logic with 2 SpotBugs findings
    SpotBugs gives type/priority only — zero test attribution
    To derive: JaCoCo per-test .exec merge + Surefire test name

PARTIAL CI ARTIFACT (example companion JaCoCo — not from SpotBugs):
  target/site/jacoco/jacoco.xml: InvoiceService LINE covered=142 missed=18
  Per-test report (when enabled): payOverdue_should_charge_fee → +16 lines

UP-TO-DATE SUMMARY ONLY (12 / 47 classes lack per-test JaCoCo in this pipeline):
  dto/*, util/*: per-test XML published from CI
  billing/*: aggregate LINE only — gaps unknown per test
""".strip()

    pass1 = """
PASS: 0 classes in CRITICAL module list without per-test LINE attribution
      AND SpotBugs high-priority count = 0 on those paths
WARN: SpotBugs <= medium findings on hot classes OR per-test JaCoCo missing
      for 1+ tier-2 packages only (policy allows aggregate)
FAIL: Any security/critical class lacks test-to-line proof OR SpotBugs
      priority-1 on a path with no demonstrated exercising test

Result: FAIL — InvoiceService line 88 has NP/null-pattern SpotBugs noise and
pipeline has no per-test JaCoCo slice; cannot prove payOverdue covers it.
Fix: Add jacoco per-test execution dump; map .exec to test name; SpotBugs
stays a separate static gate (no XML merge required).
""".strip()

    ex2 = """
HIGH (SpotBugs static — dead / suspicious store):
  DEAD_LOCAL_STORE (or DLS): com.acme.legacy.LegacyParser.java line 204
    priority=Medium confidence=0.85
    Referenced in SpotBugs baseline: accepted with waiver ticket AUTH-4412

MEDIUM (execution truth — JaCoCo LINE on same line):
  LegacyParser.java:204 LINE mi=1 ci=0 in jacoco.xml after full IT suite
    Interpretation: path never executed in tests OR truly dead code
    SpotBugs cannot distinguish "untested" vs "unreachable" alone

CLEAR (both tools agree runtime path exists):
  OrderController.java line 56: SpotBugs bugs=0 ClassStats clean
    LINE ci>0 for that source line in JaCoCo

LOW STATIC NOISE (SpotBugs summary):
  total_bugs=27 total_classes=47 — majority Experimental / rank 20+
""".strip()

    pass2 = """
PASS: 0 HIGH SpotBugs dead-code categories on maintained modules AND matching
      JaCoCo lines show ci>0 OR waived with architects on record
WARN: SpotBugs HIGH on legacy module with JaCoCo mi=0 on that line (stale) —
      OR HIGH static + mi>0 (unclear) requiring human triage
FAIL: SpotBugs indicates definite dead or unused logic on payment path AND
      JaCoCo shows systematic mi>0 on same region (untested + risky)

Result: WARN — LegacyParser:204 is flagged static; JaCoCo shows missed LINE;
could be obsolete parser or missing integration test.
Fix: Delete dead code + drop baseline waiver OR add IT hitting LegacyParser
and re-run JaCoCo; resolve SpotBugs in the same PR.
""".strip()

    ex3 = """
CRITICAL GAPS (JaCoCo LINE missed — SpotBugs silent on "gap"):
  com.acme.auth.TokenValidator: 86 / 120 lines missed (71.7% gap)
    Hot cluster: validateRefreshToken lines 41-68 (all mi>0)
    SpotBugs total_bugs=3 here — none are coverage counters

MODERATE GAPS (acceptable module, watch trend):
  com.acme.util.Formatters: 9 / 220 lines missed (4.1%)
    0 SpotBugs findings — gap is execution-only signal

SPOTBUGS-ONLY PICTURE (misleading if used alone):
  FindBugsSummary: total_bugs=12 — reports defects, not missed lines
    Cannot list "top uncovered methods" without jacoco.xml

WELL COVERED OVERALL (aggregate LINE):
  Project: 18420 / 20100 lines → 91.6% (JaCoCo report element)
""".strip()

    pass3 = """
PASS: All modules tagged CRITICAL have LINE gap ratio below policy
      (missed/(missed+covered) <= 10%) AND no open SpotBugs priority-1 there
WARN: One secondary module over gap threshold OR SpotBugs medium-only noise
FAIL: Any CRITICAL module over gap threshold OR auth path with clustered mi>0
      and active SpotBugs correctness bugs

Result: FAIL — TokenValidator has 71.7% missed lines; SpotBugs does not surface
the coverage hole; gate must use JaCoCo sourcefile/line mi.
Fix: Add tests on validateRefreshToken; fail build on CRITICAL-package LINE
gap > cap in jacoco:check.
""".strip()

    ex4 = """
HIGH SPOTBUGS (surface correctness / null contract):
  NP_NULL_ON_SOME_PATH: com.acme.pay.PaymentGateway.java line 112
    category=CORRECTNESS rank=9

LINE COVERAGE "surface" (JaCoCo — not in SpotBugs):
  pay module LINE: 1860 / 2110 → 88.2% (policy min 85%)
    SpotBugs bug count alone does not prove lines executed

MODERATE / LOW SPOTBUGS (noise budget):
  18 / 22 findings Experimental or rank >= 15
    Example: DM_STRING_CTOR on test fixtures — excluded by filter

CLEAN PATH STILL RISKY IF UNTESTED:
  SettlementService: SpotBugs bugs=0 but LINE 54% missed in jacoco.xml
    Shows why both signals matter
""".strip()

    pass4 = """
PASS: SpotBugs priority-1/2 = 0 on release branches AND LINE% >= org minimum
      on payment/security modules
WARN: SpotBugs medium non-experimental findings OR LINE% 2-5 points under
      goal without CRITICAL module breach
FAIL: Any priority-1 SpotBugs OR LINE% below hard gate on CRITICAL module OR
      "clean" SpotBugs with catastrophic JaCoCo miss in the same area

Result: FAIL — PaymentGateway NP issue open; LINE% on pay submodule 74%
while SpotBugs summary looked quiet in another package.
Fix: Fix null contract; add tests until pay submodule meets LINE gate;
tune SpotBugs rank include/exclude to match policy.
""".strip()

    ex5 = """
BELOW HARD GATE (JaCoCo LINE% — SpotBugs does not emit this):
  reactor build: LINE covered=18420 missed=1680 → 91.6%
    policy: 93.0% → FAIL margin 1.4 points
    source: target/site/jacoco/jacoco.xml counter type=LINE

MODULE OUTLIER (drags aggregate):
  legacy-batch: LINE 478 / 766 → 62.4% missed

AT OR ABOVE POLICY (38 / 42 modules pass local threshold):
  api, domain, inventory, … (LINE% >= 93% each)

SPOTBUGS ORTHOGONAL SNAPSHOT (same build):
  FindBugsSummary: total_bugs=7 total_classes=47
    No element reports 91.6% — must read JaCoCo for statement/line%
""".strip()

    pass5 = """
PASS: jacoco.xml LINE% >= global policy AND no CRITICAL module under its
      local threshold AND SpotBugs priority-1 = 0
WARN: LINE% meets global but 1+ non-critical module below local cap OR
      SpotBugs medium count above noise budget
FAIL: LINE% below policy OR any CRITICAL module below module gate OR
      SpotBugs blocker/release-stop findings open

Result: FAIL — aggregate 91.6% vs 93.0% policy; legacy-batch 62.4%.
Fix: Raise batch-module coverage or exclude with signed waiver; use
jacoco:check with limits; SpotBugs remains a second quality gate.
""".strip()

    method1 = """
1. Run SpotBugs (e.g. mvn spotbugs:spotbugs / spotbugs:check) and open spotbugsXml.xml
   or the SARIF/XML output.
2. Parse BugCollection → FindBugsSummary and ClassStats; confirm there are no
   elements that bind a source line to a JUnit/TestNG test name or execution id.
3. Run the full test suite with JaCoCo onPreparing agent (jacoco:prepare-agent)
   so jacoco.exec (or per-task .exec) records line probes.
4. For per-test granularity: either (a) configure the build to dump execution
   data per Surefire/Failsafe test (forked JVM + destfile pattern), or (b) run
   tests in CI with a collector that labels each .exec, then merge with
   jacoco:merge.
5. Run jacoco:report (or report-aggregate) and parse target/site/jacoco/jacoco.xml:
   traverse package → class → sourcefile → line; read LINE counters ci (covered)
   and mi (missed) per line where present.
6. If per-test .exec files exist: for each test T, merge T’s probes with class
   bytecode line table; build the set of (sourcefile, lineNr) touched by T.
7. TCG_line_level = for each line of interest, |{ tests T : line ∈ T }|; lines
   with TCG_line_level = 0 after a full run are uncovered (JaCoCo), not derivable
   from SpotBugs XML alone.
8. Optional rollup: TCG_class_fraction = (#lines with ci>0) / (#instrumented lines)
   per class; compare to policy for CRITICAL packages only.
""".strip()

    method2 = """
1. Run SpotBugs; enumerate each BugInstance with fields: category, type, priority,
   rank, classname, SourceLine (sourcepath, start/end).
2. Build static_unreachable_candidates = BugInstance where type ∈ policy dead-code
   or suspicious-store set (e.g. DLS_DEAD_LOCAL_STORE, URF_UNREAD_FIELD — exact
   set is team-defined).
3. Run all tests with JaCoCo; generate jacoco.xml for the same build/revision.
4. For each candidate (sourcepath, line): locate matching <line> under the same
   <sourcefile> in jacoco.xml; read LINE mi and ci.
5. Classify each candidate:
   • mi>0, ci=0 → not executed in this test campaign (needs test or dead removal).
   • ci>0 → executed at least once; triage SpotBugs (false positive, different
     path, or baseline waiver).
   • line absent from jacoco (no probe) → out of scope or not instrumented;
     exclude from URI metric or expand includes.
6. URI_static_only = count(BugInstance in static_unreachable_candidates) —
   SpotBugs-native slice.
7. URI_exec_correlated = count where step 5 yields mi>0 on the same line —
   strongest combined signal for “unreachable or never exercised.”
8. Report both counts; do not treat SpotBugs total_bugs as a substitute for mi/ci.
""".strip()

    method3 = """
1. Run the full unit+integration suite with JaCoCo; produce jacoco.xml for the
   scope you gate on (single module or report-aggregate root).
2. For each package element (or per-module report): read all LINE counters;
   accumulate M_pkg = Σ missed, C_pkg = Σ covered (from <counter type="LINE">
   and/or rolled-up line rows — use the same aggregation rule every build).
3. Compute gap_ratio_pkg = M_pkg / (M_pkg + C_pkg); if denominator is 0, skip or
   flag as “no executable lines.”
4. List lines or methods with mi>0: sort by mi descending within CRITICAL paths
   (auth, payment, crypto) for fix prioritization.
5. Optional delta: run step 1–2 on base branch and feature branch; compute
   ΔM_pkg = M_pkg(feature) − M_pkg(base) gated lines only — catches new gaps.
6. Run SpotBugs in parallel; for each package record bug count and max rank —
   use only as a defect overlay, not as coverage gap size.
7. CGA_hotspot_score = w1 * gap_ratio_pkg + w2 * normalized(M_pkg) with weights
   from policy (e.g. w1=0.6, w2=0.4) for ranking dashboards.
8. Emit PASS/WARN/Fail by comparing gap_ratio_pkg and M_pkg to thresholds per
   tier (CRITICAL vs standard packages).
""".strip()

    method4 = """
1. Run SpotBugs; export full bug list with rank/priority and Deprecated/Experimental
   filters applied exactly as in CI (exclude test sources if policy requires).
2. Bucket open findings: P12 = count(rank 1–2 or team-defined release-stoppers),
   Pmid = count(rank 3–9 non-experimental), Pnoise = remainder per baselines.
3. Run JaCoCo report; for each logical module (Maven module or package prefix),
   read counter type=LINE → M_mod, C_mod; SLCI_LINE_mod = 100*C_mod/(M_mod+C_mod).
4. Build a joint table: module, SLCI_LINE_mod, P12_mod, Pmid_mod (bugs whose
   classname starts with module prefix).
5. Surface rule (example): SLCI_CRIT = min(SLCI_LINE_mod over CRITICAL modules);
   SPOT_CRIT = max(P12_mod) over same modules — gate fails if SLCI_CRIT < L_min
   OR SPOT_CRIT > 0.
6. Secondary: global SpotBugs FindBugsSummary total_bugs vs trend (week-over-week);
   JaCoCo global LINE% from top-level report counter.
7. SLCI_score = policy function of (SLCI_LINE_mod lattice, P12, Pmid) — document
   the function in your quality gate README for auditors.
8. Do not infer execution from SpotBugs alone; do not infer correctness from
   LINE% alone — both steps 2 and 3 are required for this metric row.
""".strip()

    method5 = """
1. Execute tests with JaCoCo agent attached (prepare-agent + surefire argLine
   includes jacocoagent.jar destfile=…).
2. Run jacoco:report for each module or jacoco:report-aggregate at reactor root;
   resolve the canonical jacoco.xml path CI publishes.
3. Locate the scope element matching your gate: project-wide <report name="…">,
   or specific <package name="com.acme…"> / <class name="…"/>.
4. Read <counter type="LINE" missed="M" covered="C"/>; if multiple counters exist
   at nested levels, use team rule: either innermost class sum or outer package
   rollup — must match jacoco:check configuration.
5. Compute LINE_pct = 100 * C / (M + C); if M+C = 0, report NA not 100%.
6. For multi-module reactors: compute each module’s LINE_pct, then optional
   weighted aggregate = Σ C_i / Σ (M_i + C_i) × 100 (matches overall line pool).
7. Run SpotBugs separately; record total_bugs and priority-1 count — does not
   change LINE_pct; use as parallel gate only.
8. Compare LINE_pct to global minimum and to any stricter module caps; fail build
   in jacoco:check when counter limits are breached (limits mirror steps 4–6).
""".strip()

    rows = [
        header,
        [
            "Statement Coverage",
            "Test Case Granularity",
            "SpotBugs",
            ex1,
            "NO — SpotBugs never emits per-test line coverage. Derive: JaCoCo per-test execution files merged by test name, or CI per-test report.",
            method1,
            "SpotBugs: counts (bugs, classes, time). JaCoCo: LINE covered/missed, optionally per test.",
            "Per-test LINE attribution = intersection of executed lines from that test's exec data with global source map; not computable from SpotBugs XML.",
            pass1,
        ],
        [
            "Statement Coverage",
            "Unreachable Logic Identification",
            "SpotBugs",
            ex2,
            "Partial — SpotBugs may emit dead-store/unused patterns; JaCoCo LINE mi>0 shows not executed in this run.",
            method2,
            "SpotBugs: bug categories + ranks. JaCoCo: binary per line executed in run.",
            "Unreachable-in-run approximated by mi>0; true unreachable needs CFG — use SpotBugs + human review.",
            pass2,
        ],
        [
            "Statement Coverage",
            "Coverage Gap Analysis",
            "SpotBugs",
            ex3,
            "NO — gaps are JaCoCo missed LINE (and optionally branch). SpotBugs lists defects, not coverage debt.",
            method3,
            "Gap: line counts or % (JaCoCo). SpotBugs: defect counts only.",
            "Package gap ratio = sum(mi)/(sum(mi)+sum(ci)) for LINE counters in scope.",
            pass3,
        ],
        [
            "Statement Coverage",
            "Surface-Level Correctness",
            "SpotBugs",
            ex4,
            "Partial — SpotBugs flags likely correctness bugs; surface execution needs JaCoCo LINE%.",
            method4,
            "SpotBugs: severities/ranks. JaCoCo: LINE%.",
            "No single formula: gate LINE% AND max open SpotBugs priority per policy.",
            pass4,
        ],
        [
            "Statement Coverage",
            "Statement Coverage %",
            "SpotBugs",
            ex5,
            "NO — statement/line % comes from JaCoCo (LINE counter), not SpotBugs.",
            method5,
            "JaCoCo: 0-100% for LINE. SpotBugs: N/A for coverage.",
            "LINE% = 100 * covered / (missed + covered) from jacoco.xml for chosen scope.",
            pass5,
        ],
    ]

    path = Path(r"d:\Java\statement_coverage_spotbugs_metrics.tsv")
    # utf-8-sig writes UTF-8 BOM — helps Excel on Windows detect encoding for TSV.
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(
            f,
            delimiter="\t",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\n",
        )
        w.writerows(rows)
    print(f"Wrote {path} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
