# Mutation Score (Java) — PIT (Pitest) metrics analyst sheet

**Technique:** Mutation Score  
**Language:** Java  
**Tool:** **PIT** (`pitest-maven` / `org.pitest:pitest-maven:mutationCoverage`)  
**Repository used:** `d:\Java\spring-petclinic` (path commonly written *spring-petclinic*).

**Important:** The prompt’s example of **JaCoCo** `jacoco.xml` (`counter type="LINE"`, `mi`, `ci`, …) is **line/branch coverage**, not mutation testing. **Mutation Score** metrics are taken from **PIT** outputs: primarily **`target/pit-reports/mutations.xml`** and the **console summary** after `mutationCoverage`.

---

## 1. Repository validation

### What code must exist?

Mutation testing requires:

- **Production bytecode** PIT can mutate (typically `target/classes` after compile).
- **Tests** that execute mutated code (JUnit 4/5, TestNG, etc.).
- **Non-trivial logic** (branches, returns, calls) so mutators generate mutations.

### Verdict: `spring-petclinic`

**Suitable.** The project has a full Spring Boot app under `org.springframework.samples.petclinic.*`, JUnit tests, and the **`metrics-pitest`** Maven profile (`pom.xml`) that configures `targetClasses` / `targetTests` and XML/HTML reports.

**No new files were created** for validation; the repo already satisfies the prerequisites.

`commons-lang` would also be suitable if PIT were configured similarly.

---

## 2. How to reproduce the raw report

```text
mvn -f d:\Java\spring-petclinic\pom.xml -Pmetrics-pitest org.pitest:pitest-maven:mutationCoverage
```

**Artifacts:**

- `d:\Java\spring-petclinic\target\pit-reports\mutations.xml`
- `d:\Java\spring-petclinic\target\pit-reports\index.html` (and per-package HTML)

---

## 3. PIT raw output (what we actually parse)

### 3.1 `mutations.xml` (root)

| XML | Meaning |
|-----|--------|
| `<mutations partial="true">` | Run may be incomplete (e.g. timeouts); treat totals with care. |
| `<mutation …>` | One injected fault instance. |

### 3.2 Each `<mutation>` element (attributes and child tags)

| Field | Role |
|-------|------|
| `detected` | Whether the mutation was identified as killed (`true`/`false`). |
| `status` | `KILLED`, `SURVIVED`, `NO_COVERAGE`, `TIMED_OUT`, … |
| `numberOfTestsRun` | How many tests PIT ran against this mutant. |
| `<sourceFile>` | Java file name. |
| `<mutatedClass>` | Fully qualified class. |
| `<mutatedMethod>` | Method simple name. |
| `<methodDescription>` | JVM descriptor. |
| `<lineNumber>` | Source line (for localization). |
| `<mutator>` | Java class of the mutator (fault model). |
| `<indexes>` / `<blocks>` | Bytecode detail. |
| `<killingTest>` | Qualified test that killed the mutant (empty if not killed). |
| `<description>` | Human-readable change (e.g. `negated conditional`). |

**Example (executed) — one line from `mutations.xml`:**

```xml
<mutation detected='true' status='KILLED' numberOfTestsRun='1'>
  <sourceFile>PetController.java</sourceFile>
  <mutatedClass>org.springframework.samples.petclinic.owner.PetController</mutatedClass>
  <mutatedMethod>findPet</mutatedMethod>
  <lineNumber>78</lineNumber>
  <mutator>org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator</mutator>
  <killingTest>…PetControllerTests…processCreationFormSuccess()</killingTest>
  <description>negated conditional</description>
</mutation>
```

### 3.3 Console summary (executed run)

From the same campaign:

- **Line coverage (mutated classes only):** 274/281 (~98%)
- **Generated:** 143 mutations  
- **Killed:** 100 (**~70%** mutation score)  
- **No coverage:** 10 mutations  
- **Test strength:** **75%**  
- **Per-mutator** lines: Generated / Killed counts (e.g. `NegateConditionalsMutator`: 41 generated, 37 killed)

---

## 4. Structured mapping: evaluation metrics → PIT

| Metric to evaluate | How PIT supports it | Raw / derived |
|--------------------|----------------------|---------------|
| **Logic Error Sensitivity** | Each `mutator` encodes a fault class; `status` shows if tests detect it. | Group `mutation` by `mutator`; compare KILLED vs generated per group. |
| **Test Rigor Assessment** | Global mutation score, test strength, line coverage on mutated classes, `numberOfTestsRun`. | Console statistics + XML aggregates. |
| **Weak Spot Localization** | Surviving and non-covered mutants pinpoint locations. | Filter `status ∈ {SURVIVED, NO_COVERAGE}`; index by `sourceFile`, `lineNumber`, `mutatedMethod`. |
| **Boundary Mutant Analysis** | `MathMutator`, condition/return mutators; `description` often states the change. | Filter `mutator` / substring match on `description` (e.g. “subtraction with addition”). |
| **Change Resilience Testing** | Fraction of mutants killed vs total; SURVIVED implies change not caught. | `100 × KILLED / total` (project definition may exclude `NO_COVERAGE` or not—state policy). |
| **Semantic Integrity Check** | Interpretation: many SURVIVED on domain logic suggests weak assertions; `killingTest` links behavior to tests. | Qualitative + lists from XML (not a single scalar). |
| **Mutation Kill Rate %** | Primary headline metric. | `100 × count(@status='KILLED') / count(mutation)` in `mutations.xml`, aligned with console. |

---

## 5. Machine-readable table

See **`d:\Java\mutation_score_pit_metrics.tsv`** (same mappings with executed examples).

---

## 6. Note on JaCoCo vs PIT

| Tool | Report | Measures |
|------|--------|----------|
| **JaCoCo** | `jacoco.xml` | Which lines/branches were **executed**. |
| **PIT** | `mutations.xml` | Whether **fault injections** were **killed** by tests. |

Use **JaCoCo** for coverage; use **PIT** for mutation score. Do not read mutation kill rate from `jacoco.xml`.
