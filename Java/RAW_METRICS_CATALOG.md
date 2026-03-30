# Raw metrics emitted by the Java tooling suite

This catalog lists **fields and elements** the tools expose in machine-readable output (or stdout), in the same spirit as OWASP Dependency-Check’s dependency report schema. Values below are **derived from actual runs** on:

- `spring-petclinic` (`mvn test`, `mvn jacoco:report`, `mvn -Pmetrics-pitest pitest:mutationCoverage`)
- `commons-lang` (`mvn test "-Drat.skip=true"`, `mvn jacoco:report`, `mvn -Pmetrics-pitest pitest:mutationCoverage`)

Report paths:

| Repo | JaCoCo XML | PIT XML |
|------|------------|---------|
| spring-petclinic | `target/site/jacoco/jacoco.xml` | `target/pit-reports/mutations.xml` |
| commons-lang | `target/site/jacoco/jacoco.xml` | `target/pit-reports/mutations.xml` |

---

## TOOL USED: JaCoCo — `jacoco.xml` (DTD: JaCoCo Report 1.1)

**Top-level**

- `report` — attributes: `name` (e.g. project name / `petclinic`)

**Session**

- `sessioninfo` — attributes: `id`, `start`, `dump` (timestamps / session ids for the JVM coverage dump)

**Hierarchy**

- `package` — attributes: `name` (slash-separated internal package, e.g. `org/springframework/samples/petclinic/model`)
- `class` — attributes: `name` (internal class name), `sourcefilename` (e.g. `Owner.java`)
- `method` — attributes: `name`, `desc` (JVM descriptor), `line` (starting line)

**Counters** (repeat on `report`, `package`, `class`, `method`, `sourcefile`)

- `counter` — attributes: `type`, `missed`, `covered`
- **`type`** (observed): `INSTRUCTION`, `LINE`, `BRANCH`, `COMPLEXITY`, `METHOD`, `CLASS`

**Per-line detail**

- `sourcefile` — attributes: `name`
- `line` — attributes: `nr`, `mi` (missed instructions), `ci` (covered instructions), `mb` (missed branches), `cb` (covered branches)

---

## TOOL USED: PIT (Pitest) — `mutations.xml`

**Root**

- `mutations` — attributes: `partial` (e.g. `true` if analysis incomplete)

**Per mutation**

- `mutation` — attributes:
  - `detected` (`true` / `false`)
  - `status` — e.g. `KILLED`, `SURVIVED`, `NO_COVERAGE`, …
  - `numberOfTestsRun`

**Child elements**

- `sourceFile` — short source file name (e.g. `PetController.java`)
- `mutatedClass` — fully qualified class
- `mutatedMethod` — method name
- `methodDescription` — JVM method descriptor
- `lineNumber` — source line
- `mutator` — fully qualified mutator class (e.g. `org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator`)
- `indexes` / `index` — bytecode instruction index(es)
- `blocks` / `block` — basic block id(s)
- `killingTest` — JUnit 5 “path” id of test that killed the mutant (empty if not killed)
- `description` — human-readable mutation description

**Console summary (not in XML):** PIT also prints aggregate counts per mutator (e.g. `KILLED`, `SURVIVED`, `NO_COVERAGE`), line coverage on mutated classes, mutation score %, test strength %.

---

## TOOL USED: Coverage delta — Cobertura XML (for `CoberturaLineDelta`)

Neither `spring-petclinic` nor `commons-lang` emits Cobertura XML by default (they use JaCoCo’s native XML). When your pipeline **does** produce Cobertura-compatible `coverage.xml`, the tool consumes:

**Document**

- `coverage` — typical attributes (varies by generator): `line-rate`, `branch-rate`, `lines-covered`, `lines-valid`, `branches-covered`, `branches-valid`, `timestamp`, `version`

**Structure**

- `sources` / `source` — source root paths
- `packages` → `package` — attributes: `name`, `line-rate`, `branch-rate`
- `classes` → `class` — attributes: `name`, `filename` (path to `.java`), often `line-rate`
- `lines` → `line` — attributes: `number`, `hits`, sometimes `branch`, `condition-coverage`

*(Exact attribute set depends on the generator; diff tools compare these line hit sets between two builds.)*

---

## TOOL USED: Git churn — `GitChurn` (stdout, not XML)

**Columns (tab-separated):**

- `commit_touch_count` — integer, number of commits that touched the path (via parent diff)
- `file_path` — repository-relative path

**Example line:** `42	src/main/java/org/springframework/samples/petclinic/model/Owner.java`

*Note:* A full run was executed successfully on `spring-petclinic`; a run on `commons-lang` hit a JGit error in this environment—rerun against a complete local clone if needed.

---

## TOOL USED: ASM-DefUse — `DefUseDemo` (stdout)

Not an XML report. Example fields printed:

- `Class` — internal name / dotted FQN
- `Method` — name + JVM descriptor (first non-init/clinit method analyzed)
- `Instructions` — instruction count in `MethodNode`
- `Basic blocks` — count of basic blocks from `FlowAnalyzer`
- `Example` — successor count for instruction `0`

---

## TOOL USED: Java Pathfinder (JPF) + Symbolic PathFinder

**No single standard report file** was produced from `spring-petclinic` / `commons-lang` in this pass. Typical outputs are **listener-specific** (traces, property violations, coverage of explored paths) configured in JPF/SPF; metrics are framework-defined (e.g. states explored, paths, assertions), not the same schema as JaCoCo.

---

## Build note (Maven parent resolution)

If these repos live under the same directory as `d:\Java\pom.xml`, Maven may warn that `<parent><relativePath/></parent>` resolves to the aggregator POM instead of Spring Boot / Apache parent. Use `-f path/to/spring-petclinic/pom.xml` with an empty `<relativePath />` in those projects, or build from a checkout outside the aggregator tree, for a clean effective POM.
