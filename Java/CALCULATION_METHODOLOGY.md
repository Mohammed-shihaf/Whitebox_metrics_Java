# Calculation methodology (JaCoCo + JQF)

This document uses the **same layout you asked for** — **Method 1: per-method, then aggregate** and **Method 2: weighted by complexity** — but applied to **our** data only: **JaCoCo** `jacoco.xml`, **JQF** `plot_data`, and **SpotBugs** where noted. We do **not** use Crosshair-style path lists, and we do **not** reuse external sample names or numbers from a third-party write-up.

**Repo / command:** `spring-petclinic` (same logic applies to other modules after `mvn test jacoco:report`).  
**Report file:** `target/site/jacoco/jacoco.xml`.

Numbers marked **(executed)** are from one real `petclinic` report; re-run tests and they will drift.

---

## Method 1 — Per-method, then aggregate

Use this when you want the **official JaCoCo roll-up**: totals of `missed` / `covered` at the **project root** match **sum over methods** (same counter type), not an unweighted average of per-method percentages.

### Branch-based surface (closest analogue to “paths” in JaCoCo)

JaCoCo does **not** emit enumerated execution paths. The closest per-method quantity to “how many decision outcomes were hit” is the **`BRANCH`** counter: **`covered`** = exercised branch **ends**, **`missed` + `covered`** = all branch **ends** instrumented for that method.

1. **Run coverage on every module**  
   `mvn test jacoco:report`  
   Consume: `target/site/jacoco/jacoco.xml`.

2. **Per method** (`<method>` under `<class>` under `<package>`), read the **`BRANCH`** counter:  
   - **`branch_hits_m`** = `covered`  
   - **`branch_total_m`** = `missed` + `covered`  
   Skip methods with `branch_total_m = 0` for branch-only metrics.

3. **Complexity per method (for cross-reference with Method 2 only)**  
   Read **`COMPLEXITY`** on the same `<method>`:  
   **`Cx_m`** = `COMPLEXITY_missed` + `COMPLEXITY_covered`  
   (JaCoCo’s probe count for that method — **not** interchangeable with the branch denominator in step 4.)

4. **Per-method branch execution index** (JaCoCo’s method-level **branch %**):  
   ```
   BR_m = 100 × branch_hits_m / branch_total_m
   ```  
   **Worked micro-example (executed, two real methods):**  
   - `PetController.processUpdateForm`: `branch_hits = 9`, `branch_total = 12`  
     → `BR = 100 × 9 / 12 = 75%`  
   - `OwnerController.processUpdateOwnerForm`: `branch_hits = 4`, `branch_total = 4`  
     → `BR = 100 × 4 / 4 = 100%`

5. **Aggregate (entire report, branch)** — **sum numerators, sum denominators**, then scale:  
   ```
   BR_project = 100 × Σ branch_hits_m / Σ branch_total_m
   ```  
   This equals the **root** `<report>` `BRANCH` counter on the same file (JaCoCo’s own aggregation).  
   **Worked project example (executed):**  
   Root `BRANCH`: `covered = 74`, `missed = 14` → `branch_total = 88`  
   → `BR_project = 100 × 74 / 88 ≈ 84.09%`

### Line-based variant (statement / line coverage)

Same **five-step shape**, but use **`LINE`** counters on each `<method>`:

2. **`line_hits_m`** = `LINE` covered, **`line_total_m`** = `LINE` missed + covered.  
4. **`LINE_m = 100 × line_hits_m / line_total_m`**.  
5. **`LINE_project = 100 × Σ line_hits_m / Σ line_total_m`**.

**Worked project example (executed):**  
Root `LINE`: `covered = 279`, `missed = 17` → `LINE_project = 100 × 279 / 296 ≈ 94.26%`.

### Path-style **proxy** (not a JaCoCo native metric)

If a single “path %” column is required **without** JQF, we only define **derived indices** from the two aggregates above, e.g.:

- **`path_proxy_min`** = `min(LINE_project, BR_project)` → **≈ 84.09%** with the executed numbers above.  
- **`path_proxy_product`** = `LINE_project × BR_project / 100` → **≈ 79.3%**.

These are **not** true path counts; they are **compression** of line + branch health. **`path_coverage_jacoco_metrics.tsv`** documents these proxies.

### Equivalent shortcut

If you only need **project** percentages, you can read the **root** `<counter type="LINE|BRANCH">` once and apply step 5’s formula there — it is the same result as walking every method and summing.

---

## Method 2 — Weighted by complexity

**Same preparation as Method 1** (steps 1–2 for branch hits / totals, step 3 for **`Cx_m`**).  
Per-method **`BR_m`** is still computed as in Method 1 step 4.

**Difference:** the **aggregate** is **not** `Σ hits / Σ total`. Instead, each method’s percentage is weighted by **`Cx_m`** (JaCoCo **complexity budget** for that method):

```
BR_weighted = Σ (BR_m × Cx_m) / Σ Cx_m        over methods with Cx_m > 0
```

(You can define the same for **`LINE_m`** if policy requires: `Σ (LINE_m × Cx_m) / Σ Cx_m`.)

### Why this matches the “high-complexity, low-coverage pulls the score down” idea

A method with **large `Cx_m`** contributes **more rows** to the weighted mean. If that method has **low `BR_m`**, it drags **`BR_weighted`** below a **naive average** of percentages.

**Worked example (executed methods + arithmetic):**

| Method | `BR_m` | `Cx_m` | `BR_m × Cx_m` |
|--------|--------|--------|----------------|
| `PetController.processUpdateForm` | 75% | 7 | 525 |
| `OwnerController.processUpdateOwnerForm` | 100% | 3 | 300 |

```
BR_weighted = (525 + 300) / (7 + 3) = 825 / 10 = 82.5%
```

The **75%** method has **more than half** the total complexity weight (`7/10`), so the aggregate (**82.5%**) sits **below** the simple average of 75% and 100% (**87.5%**) — same qualitative effect as your “low coverage × high weight” reference, using **JaCoCo** fields only.

**Root reference (executed):** total complexity at report root: **`COMPLEXITY` covered + missed** = `127 + 25 = 152` (used when comparing package-level weights to the whole project).

---

## Method 3 — JQF / Zest (path discovery, separate namespace)

1. Run a fuzz goal (example):  
   `mvn -f d:\Java\jqf_path_probe\pom.xml jqf:fuzz -Dclass=... -Dmethod=... -Dtime=30s`

2. Open  
   `target/fuzz-results/<QualifiedTestClass>/<methodName>/plot_data`

3. Treat **`paths_total`** and **`all_covered_probes`** as **JQF instrumentation metrics** — do **not** plug them into the JaCoCo formulas in Method 1 or 2 without an explicit mapping policy.

4. **Worked tail (executed, `RouteMathTest#fuzzClassify`):** last row shows e.g. **`paths_total = 3`**, **`all_covered_probes = 9`**, **`valid_inputs = 10889`** — trend these over time; they are **not** `LINE_project` or `BR_project`.

---

## Line-level helpers (ghost lines, branch ends)

- **Ghost line:** `<line>` with **`ci = 0`** and **`mi > 0`** (line never executed on this run).  
- **Branch ends on a line:** attributes **`cb`** / **`mb`** (covered / missed branch ends in JaCoCo’s line model).

---

## SpotBugs

SpotBugs supplies **bug counts** and **`BugInstance`** detail. It does **not** emit JaCoCo-style `LINE`/`BRANCH` execution counters; any combined table keeps **static** and **dynamic** columns separate.

---

## Artifacts

| Output | How it is produced |
|--------|---------------------|
| `branch_coverage_spotbugs_metrics.tsv` | `scripts/build_branch_coverage_spotbugs_tsv.py` |
| `statement_coverage_spotbugs_metrics.tsv` | `scripts/build_statement_coverage_spotbugs_tsv.py` |
| `path_coverage_jacoco_metrics.tsv` | `scripts/build_path_coverage_jacoco_tsv.py` |
| `tool_metrics_matrix.csv` | Curated mapping of tool → raw fields |

Regenerate execution-dependent TSVs after **`mvn test jacoco:report`** on the target project.
