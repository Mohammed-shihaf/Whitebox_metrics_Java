# Full metrics tool stack (`d:\Java`)

When a technique’s metrics are **not** fully covered by a single tool, the pipeline **runs every tool** that supplies a missing signal. This file is the single map: **technique → tools → artifacts → generator scripts**.

---

## Coverage Delta (Java)

| Layer | Tool | Output | Used for |
|-------|------|--------|----------|
| Execution + line/branch | **JaCoCo** (`jacoco-maven-plugin`) | `target/site/jacoco/jacoco.xml`, `target/jacoco.exec` | Coverage Delta % (two reports), Deployment Readiness (thresholds), Structural Health (root/package counters), Ripple (package LINE%) |
| Changed-line / PR scope | **diff-coverage-maven-plugin** (`io.github.surpsg`, profile **`metrics-diff-coverage`**) | Console table; `target/site/diffCoverage/` when the diff is non-empty | Discovery Power, Fresh Logic Proofing, PR-scoped delta |
| Two-report line regression (Cobertura XML) | **`tools.coverage.delta.CoberturaLineDelta`** (`mvn -pl coverage_delta exec:java`) | Stdout: `covered_lines old→new (delta)` | Optional second format when Cobertura XML exists |
| History / churn context | **Git** + optional **JGit** (`git_churn` module) | TSV: touches per path | Ripple Effect (files touched often) |

**Run (spring-petclinic):**

```text
mvn -f d:\Java\spring-petclinic\pom.xml test jacoco:report
mvn -f d:\Java\spring-petclinic\pom.xml -Pmetrics-diff-coverage test diff-coverage:diffCoverage
```

Override diff base: `-Ddiff.ref=origin/main`

**Regenerate TSV:** `py -3 d:\Java\scripts\build_coverage_delta_tsv.py --new path\to\jacoco.xml [--baseline path\to\baseline.xml]`

---

## Mutation Score (Java)

| Tool | Output |
|------|--------|
| **PIT** (`metrics-pitest` profile) | `target/pit-reports/mutations.xml` |
| **JaCoCo** (same test run) | Line coverage on mutated classes (PIT console); optional `jacoco.xml` for static companion |

**Run:** `mvn -f d:\Java\spring-petclinic\pom.xml -Pmetrics-pitest org.pitest:pitest-maven:mutationCoverage`

**Regenerate TSV:** `py -3 d:\Java\scripts\build_mutation_score_pit_tsv.py`

---

## Path / branch / statement coverage (Java)

| Tool | Role |
|------|------|
| **JaCoCo** | Primary execution coverage (`jacoco.xml`) |
| **SpotBugs** | Static findings paired in narrative TSVs (not line coverage) |

**Scripts:** `scripts/build_path_coverage_jacoco_tsv.py`, `build_branch_coverage_spotbugs_tsv.py`, `build_statement_coverage_spotbugs_tsv.py`

---

## All Definition Coverage (data-flow style)

| Tool | Role |
|------|------|
| **ba-dua** / Baduino | DUA coverage (`coverage.xml`) when installed |
| **asm-defuse** | Static def-use graph (`defuse` module demos) |

**TSV:** `d:\Java\all_definition_coverage_metrics.tsv` — `py -3 d:\Java\scripts\build_all_definition_coverage_tsv.py`

---

## One-shot runner

`d:\Java\scripts\run_full_metrics_stack.ps1` runs JaCoCo report, diff-coverage, optional PIT, then regenerates **coverage delta** and **mutation score** TSVs. Pass `-SkipPit` to skip mutation (long).

---

## Principle

**Use all tools that are required** so each row in `*_metrics.tsv` can point to a **real artifact** or a **documented gap** (e.g. Cobertura XML not produced by default—use JaCoCo XML deltas or diff-coverage instead).
