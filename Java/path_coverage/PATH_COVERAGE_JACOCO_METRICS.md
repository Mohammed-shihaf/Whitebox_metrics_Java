# Path Coverage (Java) × JaCoCo — metrics analysis

**Repository:** `spring-petclinic` (also suitable: `commons-lang`).  
**Tool:** JaCoCo `jacoco.xml` after `mvn test jacoco:report`.

**Note on your metric list:** The first bullet *“Retrieving data. Wait a few seconds and try to cut or copy again.”* is treated as **clipboard noise**, not a quality metric. The structured table uses **Path execution data retrieval** in that slot.

---

## 1. Repository validation (can this repo support path-style metrics?)

**Verdict: yes.** Spring Petclinic includes:

- **Multi-branch** controller and validator logic (e.g. `PetValidator`, `OwnerController`, `PetController`).
- **Cross-layer** code (model, owner, vet, system packages) suitable for **cross-component** coverage views.
- **Error-oriented** code paths (e.g. `IllegalArgument` lambdas, `CrashController`, not-found flows) for **error-flow** probing.
- **Iterative / pagination** style flows (e.g. vet/owner listing) for **iterative route** discussion in terms of **branch/line** probes.

**What JaCoCo actually measures:** per-**instruction**, **line**, and **branch** probes aggregated in XML — **not** an explicit list of CFG paths. **True path coverage** (fraction of feasible execution paths) grows quickly with branches and is **not** a native JaCoCo percentage. The table uses **proxies** where needed and states this explicitly.

**No extra sample files were added** — production sources already satisfy validation.

---

## 2. Machine-readable output

- **TSV (regenerated from your last `jacoco.xml`):** `d:\Java\path_coverage_jacoco_metrics.tsv`  
- **Generator:** `d:\Java\scripts\build_path_coverage_jacoco_tsv.py`

```bash
mvn -f d:\Java\spring-petclinic\pom.xml test jacoco:report
py -3 d:\Java\scripts\build_path_coverage_jacoco_tsv.py
```

Optional: `py -3 build_path_coverage_jacoco_tsv.py <path\to\jacoco.xml>`

---

## 3. Metrics ↔ JaCoCo mapping (summary)

| Metric | JaCoCo role |
|--------|-------------|
| Path execution data retrieval | `report`, `sessioninfo`, hierarchy, line probes |
| Full Logic Validation | `LINE`, `BRANCH`, `COMPLEXITY` counters + drill-down |
| Gap Identification | `mi`, `mb`, `LINE`/`INSTRUCTION` missed |
| Deep Logic Probing | Lines with large `mi` (often with partial `ci`) |
| Iterative Route Analysis | `BRANCH` + loop-related lines (`mb`/`cb`) |
| Ghost Code Discovery | Lines with `ci=0` and `mi>0` (never hit in test run) |
| Error Flow Verification | Ghost/partial lines on controllers / error helpers |
| Cross-Component Mapping | Per-`package` roll-ups |
| Automated Quality Enforcement | `jacoco:check` + CI (outside XML) |
| Path Coverage % | **Not native** — use disclaimer + e.g. `min(LINE%, BRANCH%)` proxy or specialized tools (JPF, concolic, etc.) |

---

## 4. Overall health (from executed data)

Interpretation is in the TSV **Result** lines for each row. At a high level:

- If **LINE%** and **BRANCH%** are strong and **ghost line** count is small, **execution breadth** is good — still **not** a proof of **all paths**.
- For **contractual path %**, plan a **path-enumeration** or **symbolic** tool in addition to JaCoCo.

---

## 5. Stronger path exploration (installed tool)

**JaCoCo** does not enumerate exponential CFG paths. This workspace adds **`d:\Java\jqf_path_probe`** with **JQF 2.1 (Zest)** — coverage-guided fuzzing with **`plot_data`** metrics (`paths_total`, `all_covered_probes`, `valid_inputs`, …). It is listed in **`d:\Java\tool_metrics_matrix.csv`** next to JaCoCo. Run `mvn jqf:fuzz` as documented in `jqf_path_probe/README.md`.

## 6. Related module in this repo

`d:\Java\path_coverage\` — documentation-only Maven module (`pom` packaging), sibling to `jpf_path_coverage`, `jqf_path_probe`, and `all_definition_coverage`.
