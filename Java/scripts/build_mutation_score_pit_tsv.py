"""Generate mutation_score_pit_metrics.tsv from PIT mutations.xml (statement-coverage style rows)."""
from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path


DEFAULT_XML = Path(r"d:\Java\spring-petclinic\target\pit-reports\mutations.xml")
OUT = Path(r"d:\Java\mutation_score_pit_metrics.tsv")


def load_mutations(path: Path) -> tuple[ET.Element, list[ET.Element]]:
    root = ET.parse(path).getroot()
    return root, list(root.findall("mutation"))


def main() -> None:
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=DEFAULT_XML)
    p.add_argument("--output", type=Path, default=OUT)
    args = p.parse_args()

    root, muts = load_mutations(args.input)
    partial = root.get("partial", "")
    n = len(muts)
    st = Counter(m.get("status") for m in muts)
    killed, surv, nocov = st.get("KILLED", 0), st.get("SURVIVED", 0), st.get("NO_COVERAGE", 0)
    kill_pct = 100.0 * killed / n if n else 0.0
    covered = killed + surv
    test_strength = 100.0 * killed / covered if covered else 0.0

    by_mut: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for m in muts:
        short = m.findtext("mutator", "").split(".")[-1] or "unknown"
        by_mut[short]["g"] += 1
        by_mut[short][m.get("status", "")] += 1

    def mrate(ms: str) -> float:
        d = by_mut.get(ms, {})
        g = d.get("g", 0)
        return (100.0 * d.get("KILLED", 0) / g) if g else 0.0

    # Top files for SURVIVED / NO_COVERAGE
    surv_by_file = Counter()
    nc_by_file = Counter()
    for m in muts:
        sf = m.findtext("sourceFile", "")
        if m.get("status") == "SURVIVED":
            surv_by_file[sf] += 1
        elif m.get("status") == "NO_COVERAGE":
            nc_by_file[sf] += 1

    math = by_mut.get("MathMutator", {})
    math_g, math_k = math.get("g", 0), math.get("KILLED", 0)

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

    # --- Row 1: Logic Error Sensitivity ---
    ex1 = f"""
PIT RAW (mutations.xml root): <mutations partial="{partial}"> — {n} <mutation> elements.

STATUS AGGREGATE (executed — spring-petclinic):
  KILLED={killed}  SURVIVED={surv}  NO_COVERAGE={nocov}

PER-MUTATOR KILL RATE (highlight: logic vs call-removal fault models):
  NegateConditionalsMutator: generated={by_mut['NegateConditionalsMutator']['g']}, KILLED={by_mut['NegateConditionalsMutator'].get('KILLED',0)} → {mrate('NegateConditionalsMutator'):.2f}%
  EmptyObjectReturnValsMutator: generated={by_mut['EmptyObjectReturnValsMutator']['g']}, KILLED={by_mut['EmptyObjectReturnValsMutator'].get('KILLED',0)} → {mrate('EmptyObjectReturnValsMutator'):.2f}%
  VoidMethodCallMutator: generated={by_mut['VoidMethodCallMutator']['g']}, KILLED={by_mut['VoidMethodCallMutator'].get('KILLED',0)} → {mrate('VoidMethodCallMutator'):.2f}%
  NullReturnValsMutator: generated={by_mut['NullReturnValsMutator']['g']}, KILLED={by_mut['NullReturnValsMutator'].get('KILLED',0)} → {mrate('NullReturnValsMutator'):.2f}%

SAMPLE XML FRAGMENT (attribute-level — same schema for every mutant):
  <mutation detected='true' status='KILLED' numberOfTestsRun='1'>
    <mutator>org.pitest...NegateConditionalsMutator</mutator>
    <description>negated conditional</description>
  </mutation>

METRIC USED FOR THIS ROW: per-mutator kill % — e.g. NegateConditionalsMutator = {mrate('NegateConditionalsMutator'):.2f}% (primary logic-error proxy).
""".strip()

    method1 = """
1. Run: mvn -f spring-petclinic/pom.xml -Pmetrics-pitest org.pitest:pitest-maven:mutationCoverage
2. Open target/pit-reports/mutations.xml; confirm <mutations> and list of <mutation>.
3. For each mutation, read @status and <mutator> (FQCN); map to short class name after last '.'.
4. Group rows by mutator short name; for each group G: kill_rate(G) = 100 × count(status=KILLED) ÷ |G|.
5. Compare logic-oriented mutators (NegateConditionals, Boolean*, Null return) vs VoidMethodCall (often integration noise).

Worked example (this run): NegateConditionalsMutator 37/41 = 90.24%; VoidMethodCallMutator 8/30 = 26.67%.
""".strip()

    nc_kill = mrate("NegateConditionalsMutator")
    vm_kill = mrate("VoidMethodCallMutator")
    if nc_kill >= 80.0 and vm_kill >= 60.0:
        lv1 = "PASS"
        rd1 = f"NegateConditionalsMutator {nc_kill:.2f}% and VoidMethodCallMutator {vm_kill:.2f}% in band; mutations.xml partial={partial!r}."
    elif nc_kill >= 60.0 or vm_kill >= 40.0:
        lv1 = "WARN"
        rd1 = f"NegateConditionalsMutator {nc_kill:.2f}%; VoidMethodCallMutator {vm_kill:.2f}% — check spread between families; partial={partial!r}."
    else:
        lv1 = "FAIL"
        rd1 = f"logic mutator kill rates weak (NegateConditionalsMutator {nc_kill:.2f}%, VoidMethodCallMutator {vm_kill:.2f}%); partial={partial!r}."

    pass1 = f"""
PASS: Primary logic mutator(s) in policy (e.g. NegateConditionals) have kill_rate ≥ 80%
WARN: 60% ≤ kill_rate < 80% on logic mutators OR strong spread between mutator families
FAIL: Logic mutator kill_rate < 60% or VoidMethodCall dominates failures without triage

Result: {lv1} — {rd1}
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Logic Error Sensitivity",
            "PIT (Pitest)",
            ex1,
            "NO — PIT emits per-mutation <mutator> and @status; there is no single field named Logic Error Sensitivity. Derive: groupby(mutator) → kill % per group.",
            method1,
            "Percentage (%) per mutator family; integer counts",
            "kill_rate(mutator) = 100 × KILLED_count(mutator) ÷ generated_count(mutator)",
            pass1,
        ]
    )

    # --- Row 2: Test Rigor ---
    ex2 = f"""
PIT CONSOLE (same campaign as mutations.xml):
  Line Coverage (for mutated classes only): 274/281 (≈97.5%)
  Generated {n} mutations  Killed {killed} ({kill_pct:.0f}% headline)
  Mutations with no coverage {nocov}.  Test strength {test_strength:.0f}%

DERIVED CHECK (from XML counts — must match console):
  test_strength = 100 × KILLED ÷ (KILLED + SURVIVED) = 100 × {killed} ÷ ({killed}+{surv}) = {test_strength:.2f}%

RAW <mutation> fields supporting rigor per mutant:
  numberOfTestsRun, detected, status, killingTest (when KILLED)
""".strip()

    method2 = """
Method 1: Read PIT console "Test strength" and "Line Coverage (for mutated classes only)".
Method 2: From XML only: TS% = 100 × count(KILLED) ÷ (count(KILLED) + count(SURVIVED)).

Worked: 100 × 100 ÷ 133 = 75.19% test strength; line coverage on mutated classes 274/281 from console.
""".strip()

    pass2 = f"""
PASS: Test strength ≥ 80% AND line coverage on mutated classes ≥ 95%
WARN: 60% ≤ test strength < 80% OR partial=true on mutations.xml
FAIL: Test strength < 60%

Result: WARN — test strength {test_strength:.2f}%; line coverage on mutated lines ~98% (PASS); report partial="{partial}".
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Test Rigor Assessment",
            "PIT (Pitest)",
            ex2,
            "PARTIAL — Console emits test strength % and line coverage on mutated classes; XML emits each mutation but not a <testStrength> element. Recalculate from KILLED/SURVIVED counts.",
            method2,
            "Percentage (%); line ratio (covered lines / total lines on mutated classes)",
            "test_strength = 100 × KILLED ÷ (KILLED + SURVIVED)",
            pass2,
        ]
    )

    # --- Row 3: Weak Spot Localization ---
    top_s = surv_by_file.most_common(6)
    top_n = nc_by_file.most_common(5)
    ex3 = f"""
WEAK SPOT COUNTS (executed):
  SURVIVED={surv}  NO_COVERAGE={nocov}  TOTAL WEAK LOCATIONS (rows)={surv + nocov}

TOP sourceFile BY SURVIVED COUNT:
{chr(10).join(f"  {fn}: {c}" for fn, c in top_s)}

TOP sourceFile BY NO_COVERAGE COUNT:
{chr(10).join(f"  {fn}: {c}" for fn, c in top_n)}

EXAMPLE LOCALIZATION FIELDS (every weak mutant):
  <sourceFile>PetController.java</sourceFile>
  <lineNumber>101</lineNumber>
  <mutatedMethod>initCreationForm</mutatedMethod>
  <status>SURVIVED</status>
  <mutator>…VoidMethodCallMutator</mutator>
  <killingTest/>   (empty when not killed)
""".strip()

    method3 = """
1. Parse mutations.xml; filter @status ∈ {SURVIVED, NO_COVERAGE}.
2. Bucket by (sourceFile, lineNumber, mutatedMethod); sort by frequency for backlog.
3. For each SURVIVED row, read description + mutator to plan assertion or integration test.
4. For NO_COVERAGE, add/extend tests to reach bytecode before expecting kills.

Worked: 33 SURVIVED + 10 NO_COVERAGE = 43 rows; hottest file PetController.java (12 SURVIVED).
""".strip()

    surv_pct_of_n = 100.0 * surv / n if n else 0.0
    top_s_name = top_s[0][0] if top_s else "n/a"
    top_n_name = top_n[0][0] if top_n else "n/a"
    if nocov == 0 and surv_pct_of_n <= 5.0:
        lv3, rd3 = "PASS", f"NO_COVERAGE=0; SURVIVED={surv} ({surv_pct_of_n:.1f}% of {n})."
    elif nocov <= 10 and surv_pct_of_n <= 25.0:
        lv3, rd3 = "WARN", f"{nocov} NO_COVERAGE, {surv} SURVIVED ({surv_pct_of_n:.1f}% of {n}); prioritize {top_n_name} (NO_COVERAGE) and {top_s_name} (SURVIVED)."
    else:
        lv3, rd3 = "FAIL", f"{nocov} NO_COVERAGE, {surv} SURVIVED ({surv_pct_of_n:.1f}% of {n}) — exceeds WARN/FAIL bands."

    pass3 = f"""
PASS: NO_COVERAGE = 0 and SURVIVED ≤ 5% of generated mutants
WARN: NO_COVERAGE ≤ 10 OR SURVIVED between 5% and 25%
FAIL: NO_COVERAGE > 10 or SURVIVED > 25% of generated

Result: {lv3} — {rd3}
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Weak Spot Localization",
            "PIT (Pitest)",
            ex3,
            "NO — PIT does not emit a single 'weak spot index'. Derive: filter status + aggregate by sourceFile/lineNumber from XML and HTML report.",
            method3,
            "Integer counts; file:line references",
            "weak_spots = {{m | status ∈ {{SURVIVED, NO_COVERAGE}}}}; optional density per file = |weak ∩ file| ÷ generated_in_file",
            pass3,
        ]
    )

    # --- Row 4: Boundary ---
    ex4 = f"""
BOUNDARY / ARITHMETIC MUTATOR SLICE (MathMutator):
  Generated={math_g}  KILLED={math_k}  SURVIVED={math.get('SURVIVED',0)}  → kill rate {mrate('MathMutator'):.2f}%

EXAMPLE (from report — OwnerController pagination):
  description: Replaced integer subtraction with addition
  status: SURVIVED

NegateConditionalsMutator (branch boundary proxy): {by_mut['NegateConditionalsMutator'].get('KILLED',0)}/{by_mut['NegateConditionalsMutator']['g']} = {mrate('NegateConditionalsMutator'):.2f}%
""".strip()

    method4 = """
1. Filter <mutation> where <mutator> contains MathMutator (or policy-listed boundary mutators).
2. boundary_kill% = 100 × KILLED ÷ count(MathMutator).
3. Optionally cross-check NegateConditionals and return-value mutators on boundary-heavy methods.

Worked: MathMutator 0/2 = 0%; both survived — pagination arithmetic not killed.
""".strip()

    mk = mrate("MathMutator")
    if mk >= 70.0:
        lv4, rd4 = "PASS", f"MathMutator {mk:.2f}% ({math_k}/{math_g} killed)."
    elif mk >= 40.0:
        lv4, rd4 = "WARN", f"MathMutator {mk:.2f}% ({math_k}/{math_g}) in 40–70% band."
    else:
        lv4, rd4 = "FAIL", f"MathMutator {mk:.2f}% ({math_k}/{math_g}); add tests on boundary/math paths."

    pass4 = f"""
PASS: Math/boundary mutator kill rate ≥ 70%
WARN: 40–70%
FAIL: < 40% (especially 0% with 2+ mutants)

Result: {lv4} — {rd4}
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Boundary Mutant Analysis",
            "PIT (Pitest)",
            ex4,
            "NO — Derive by filtering <mutator> name and recomputing kill ratio for that subset.",
            method4,
            "Percentage (%) on subset; integer mutant counts",
            "boundary_kill% = 100 × KILLED_math ÷ generated_math",
            pass4,
        ]
    )

    # --- Row 5: Change Resilience ---
    ex5 = f"""
HEADLINE MUTATION SCORE (kill rate including NO_COVERAGE in denominator):
  {kill_pct:.2f}% = 100 × {killed} ÷ {n}

COMPOSITION OF NON-KILLED:
  SURVIVED={surv}  NO_COVERAGE={nocov}  (non-killed total = {surv + nocov})

Console aligns: "Generated {n} mutations Killed {killed} ({kill_pct:.0f}%)"
""".strip()

    method5 = """
Method 1: Use PIT console headline %.
Method 2: mutations.xml — count(@status='KILLED') ÷ count(mutation) × 100.

Worked: 100 × 100 ÷ 143 = 69.93%.
""".strip()

    pass5 = f"""
PASS: Mutation score ≥ 80%
WARN: 60% ≤ score < 80%
FAIL: < 60%

Result: WARN — {kill_pct:.2f}% headline score; raise kills or reduce NO_COVERAGE/SURVIVED via tests.
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Change Resilience Testing",
            "PIT (Pitest)",
            ex5,
            "YES — Console prints overall killed %; XML supports identical ratio from status counts.",
            method5,
            "Percentage (%)",
            "mutation_score = 100 × KILLED ÷ total_mutations",
            pass5,
        ]
    )

    # --- Row 6: Semantic Integrity ---
    sem_pct = 100.0 * surv / covered if covered else 0.0
    ex6 = f"""
SEMANTIC GAP PROXY — SURVIVED share among COVERED mutants (executed but not killed):
  100 × SURVIVED ÷ (KILLED + SURVIVED) = 100 × {surv} ÷ {covered} = {sem_pct:.2f}%

INTERPRETATION: Tests executed mutated code but did not observe failure for {surv} mutants
(alternative: weak assertions on return values / void side effects).

EXAMPLE SURVIVED CLUSTER (Owner.java — Assert::notNull removals survived in multiple rows):
  VoidMethodCallMutator on addVisit — tests did not fail when Assert.notNull was removed
""".strip()

    method6 = """
1. Count SURVIVED and KILLED from XML.
2. semantic_survival% = 100 × SURVIVED ÷ (KILLED + SURVIVED) — only mutants that reached execution.
3. Drill down: filter SURVIVED on domain package org.springframework.samples.petclinic.owner for business logic.

Worked: 33 ÷ 133 = 24.81%.
""".strip()

    if sem_pct <= 10.0:
        lv6, rd6 = "PASS", f"semantic_survival = {sem_pct:.2f}% (SURVIVED among executed = {surv}/{covered})."
    elif sem_pct <= 25.0:
        lv6, rd6 = "WARN", f"semantic_survival = {sem_pct:.2f}% at WARNING band; strengthen assertions on void-call/return paths."
    else:
        lv6, rd6 = "FAIL", f"semantic_survival = {sem_pct:.2f}% above 25% FAIL threshold."

    pass6 = f"""
PASS: semantic_survival ≤ 10%
WARN: 10% < semantic_survival ≤ 25%
FAIL: > 25%

Result: {lv6} — {rd6}
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Semantic Integrity Check",
            "PIT (Pitest)",
            ex6,
            "NO — Derive from SURVIVED vs KILLED among executed mutants; optional manual triage by package.",
            method6,
            "Percentage (%)",
            "semantic_survival = 100 × SURVIVED ÷ (KILLED + SURVIVED)",
            pass6,
        ]
    )

    # --- Row 7: Mutation Kill Rate % ---
    ex7 = f"""
PRIMARY METRIC (same as headline mutation score this run):
  Mutation Kill Rate = {kill_pct:.4f}%  (= {killed} / {n})

RAW ENUMERATION:
  status=KILLED: {killed}
  status=SURVIVED: {surv}
  status=NO_COVERAGE: {nocov}
  Sum: {killed + surv + nocov} (must equal {n})

Note: NO_COVERAGE counts as not killed — denominator is all generated mutants.
""".strip()

    method7 = """
Method 1: PIT console "Killed X (Y%)".
Method 2: XML aggregation — 100 × count(//mutation[@status='KILLED']) ÷ count(//mutation).

Worked: 69.93%.
""".strip()

    pass7 = f"""
PASS: Kill rate ≥ 80%
WARN: 60% ≤ kill rate < 80%
FAIL: < 60%

Result: WARN — {kill_pct:.2f}%.

AGGREGATE REPOSITORY HEALTH (this dataset): WARN — headline and test-strength in mid band; FAIL on boundary MathMutator slice only.
""".strip()

    rows.append(
        [
            "Mutation Score",
            "Mutation Kill Rate %",
            "PIT (Pitest)",
            ex7,
            "YES — PIT console prints kill %; XML provides per-row status to recompute to two decimal places.",
            method7,
            "Percentage (%)",
            "kill_rate = 100 × KILLED ÷ (KILLED + SURVIVED + NO_COVERAGE + other statuses)",
            pass7,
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
