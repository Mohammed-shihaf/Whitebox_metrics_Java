# All Definition Coverage — Java — metrics analysis

This note analyses **All Definition Coverage** (data-flow testing centred on **definitions** of variables and **definition–use (DU)** relationships) for **Java**, using **`spring-petclinic`** as the primary repository reference ( **`commons-lang`** is equally suitable).

Suggested names you gave — **“all definition”** and **c-definition-analyzer** — are assessed in [§4](#4-suggested-tools-all-definition--c-definition-analyzer).

---

## 1. Technique → classification → metric

| Technique | Classification | Metric |
|-----------|----------------|--------|
| All Definition Coverage | Variable Definition Detection | All-Defs Coverage % |
| All Definition Coverage | Definition-Use Mapping | Data Path Correlation |
| All Definition Coverage | Coverage Measurement | DU-Path Validation |
| All Definition Coverage | Uncovered Definition Detection | Dead Data Identification |
| All Definition Coverage | Edge Case Handling | Null and Boundary Flow Analysis |
| All Definition Coverage | Reporting Validation | Audit Trail Verification |

---

## 2. Repository validation (is there code suited to these metrics?)

### 2.1 `spring-petclinic`

**Verdict: yes.** The codebase contains abundant **local variable definitions**, **field reads/writes**, **branches**, and **null/boundary-sensitive** flows — exactly what all-definitions and DU-path criteria talk about.

**Concrete example (no extra files required for validation):** `PetValidator.java` defines locals such as `Pet pet`, `String name`, uses them under branches (`if (!StringUtils.hasText(name))`, `if (pet.isNew() && pet.getType() == null)`, etc.). Each assignment and each read forms part of potential **def–use pairs** and **DU paths**; tests that omit a branch can leave **definitions uncovered** relative to an all-defs criterion.

**What kind of code you need for meaningful metrics**

| Need | Why |
|------|-----|
| Multiple assignments to the same variable (or SSA-style defs) | Otherwise “all definitions” collapses to trivial coverage. |
| Uses separated from defs by branches or calls | Exercises **path-sensitive** DU validity. |
| Nullable / boundary guards | Supports **Null and Boundary Flow Analysis** and dead-definition detection on unreachable paths. |
| Non-trivial control flow (loops, switches) | Exposes multiple DU paths for **DU-Path Validation**. |

### 2.2 `commons-lang`

**Verdict: yes.** Utility-heavy code with dense local operations and branches is well suited; the same metrics apply.

### 2.3 Optional illustration module

A **pedagogical** class lives at:

`samples/src/main/java/alldefs/sample/AllDefsIllustration.java`

It is **not** wired into `spring-petclinic`; it exists so auditors can see **minimal** branch-sensitive and nullish **def–use** patterns in one screen. **You do not need it** to conclude that `spring-petclinic` already contains suitable production code.

---

## 3. What “raw metric” would look like (conceptual)

There is **no single standard XML** for “all-defs %” on Java like JaCoCo’s `jacoco.xml`. Typical artefacts are:

1. **Static analysis output:** list of `(variable or SSA id, def-site, use-site, path constraint)` or full **DU-path** set.
2. **Dynamic witness:** execution trace, or **line/branch coverage** (e.g. JaCoCo) mapped back onto static DU pairs.

**Example shape (JSON-like, illustrative):**

```json
{
  "scope": "org.springframework.samples.petclinic.owner.PetValidator#validate",
  "definitions": [
    { "var": "name", "defLine": 39, "ssa": "name_0" },
    { "var": "name", "defLine": null, "note": "from getName — pseudo-def for analysis" }
  ],
  "uses": [
    { "var": "name", "useLine": 41, "useKind": "condition" }
  ],
  "duPairs": [
    { "defLine": 39, "useLine": 41, "requiredPaths": ["then"] }
  ],
  "allDefsSummary": {
    "definitionsTotal": 12,
    "definitionsWitnessedByTest": 10,
    "allDefsPercent": 83.33
  }
}
```

Real tools emit widely different schemas; many pipelines **derive** the summary by crossing **static DU** data with **JaCoCo** `line` / `counter` data.

---

## 4. Suggested tools: “all definition”, “c-definition-analyzer”

| Name | Role | Java all-defs / DU metrics? |
|------|------|-----------------------------|
| **“all definition”** (ambiguous) | May refer to the *criterion* (**all-definitions coverage**) rather than a specific product. | **N/A** unless you name a concrete tool or vendor bundle. |
| **c-definition-analyzer** (as typically interpreted) | Ecosystem tooling aimed at **C/C++** definitions / data-flow (naming suggests C). | **Not directly applicable to Java** without a Java front-end; not identified here as a standard, maintained **Java** all-definitions reporter. |

**Conclusion:** Relying only on those two names **does not** give you an out-of-the-box **Java** report for every row in §6. Use the **Java-capable stack** in §5 (static DU + dynamic witness, or research tools).

---

## 5. Tools that can support (or approximate) the six metrics on Java

| Tool / library | Static DU / defs | Execution witness | Typical role |
|----------------|------------------|-------------------|--------------|
| **JaCoCo** (`jacoco.xml`) | No DU graph | `LINE`, `BRANCH`, `INSTRUCTION`, per-line `mi/ci/mb/cb` | Map “was this **line** (def/use) executed?” |
| **ASM-DefUse** (`br.usp.each.saeg:asm-defuse`) + ASM analysis | Control-flow / basis for local DU work | None by itself | Same family as existing `defuse` module in this repo |
| **WALA** | Interprocedural analysis, def-use style queries | Needs integration | Research / custom coverage |
| **Soot** | Data-flow, DU-style analyses | Needs integration | Research / custom |
| **Spoon** | Source-level AST, custom DU | Needs integration | Build-house static DU |
| **PIT** | Indirect (mutations on values/conditions) | Mutation kill map | **Not** all-defs %, but stresses value/def semantics |
| **CodeCover** (historical) | Data-flow oriented (project status: verify if you adopt) | Instrumentation | Rare in modern Java CI |

**Practical pipeline (recommended framing):**

1. **Static:** build def and use sites + DU pairs (or DU paths) with **ASM-DefUse / Spoon / Soot / WALA**.
2. **Dynamic:** run tests with **JaCoCo**, get covered lines/branches.
3. **Derive:** mark each definition “covered” if some test executes a path from that def to a required use (policy defines “required”).
4. **Report:** `allDefsPercent`, correlation tables, DU-path verdicts, audit trail (commit IDs, `sessioninfo`, report hashes).

---

## 6. Structured metrics table (language: Java)

**Primary repository:** `spring-petclinic` (or `commons-lang`).

**Tooling model:** **Static DU construction** (e.g. ASM-DefUse / research) **+** **JaCoCo** for execution mapping — unless you adopt a single packaged product thatalready merges both.

| Technique | Classification | Metric | Tools | What metric it supports / raw fields | Emits metric directly? | Method of calculation (summary) | Units | If not tool-native — formula / derivation | Pass / warn / fail (example policy) |
|-----------|----------------|--------|--------|----------------------------------------|-------------------------|-----------------------------------|-------|-------------------------------------------|-------------------------------------|
| All Definition Coverage | Variable Definition Detection |**All-Defs Coverage %** | Static DU + **JaCoCo** | Static: def sites per variable/SSA id. JaCoCo: `line nr`, `ci`/`mi`, package/class counters. | **Partially** — % is **derived**, not a JaCoCo field. | 1) Enumerate defs D. 2) For each def, decide paired use set U per criterion. 3) Mark def “witnessed” if ∃ test run where path def→use is executed and JaCoCo shows covering lines/branches. 4) **AllDefs%** = \|witnessed\| / \|D\| × 100. | Percent; def counts | **AllDefs%** = 100 × witnessedDefs / totalDefs | **PASS:** AllDefs% ≥ target and no CRITICAL module below floor. **WARN:** within 2–5 points of floor. **FAIL:** below floor or untested defs on security paths. |
| All Definition Coverage | Definition-Use Mapping |**Data Path Correlation** | Static DU graph + **JaCoCo** / trace | Static edges (def line, use line, intervening branch ids). JaCoCo: `mb`/`cb` on branchy lines. | **Derived** | 1) Build DU edges with path conditions. 2) For each test, intersect executed line set L from JaCoCo (or trace). 3) Edge is **correlated** if L satisfies def→use path condition. 4) Report matrix def × use × test. | Edge counts; binary flags per edge | correlation(e) = 1 iff executed(L) ⊨ path(e) | **PASS:** all mandatory edges correlated for CRITICAL defs. **WARN:** missing correlation only in non-critical modules. **FAIL:** mandated edge untested. |
| All Definition Coverage | Coverage Measurement |**DU-Path Validation** | Static DU-path enum + **JaCoCo** | Static: set P of simple DU paths (Rapps–Weyuker style). JaCoCo: line/branch coverage. | **Derived** | 1) Enumerate DU paths P (bounded by policy). 2) For each path p, map to required lines/branches. 3) p **validated** if a test covers those probes (JaCoCo `ci`>0, `cb`>0 where needed). 4) Report \|validated\|/|P|. | Path counts; percent | DUPath% = 100 × validatedPaths / *|P|* | **PASS:** DUPath% ≥ policy. **WARN:** slightly under on legacy. **FAIL:** any **required** path in auth/payment unvalidated. |
| All Definition Coverage | Uncovered Definition Detection |**Dead Data Identification** | Static DU + **JaCoCo** | defs with no **witnessed** use on any run; or **always**-killed defs (unreachable). | **Derived** | 1) From static graph, list defs with no reachable use (truly dead) vs defs with uses but no test hits def line (`mi` only on def line). 2) JaCoCo marks which def lines never executed. | Count “dead”, “untested def” | deadData = defs unreachable OR defs never executed | **PASS:** zero untested defs on CRITICAL paths. **WARN:** bounded waiver list. **FAIL:** growing dead-data count or blockers on critical code. |
| All Definition Coverage | Edge Case Handling |**Null and Boundary Flow Analysis** | **SpotBugs** / **Infer** + static DU + **JaCoCo** | SpotBugs: NP_*, null-related patterns. JaCoCo: both branches of null checks (`mb`/`cb`). | **Partial** — null **bugs** vs null **path coverage** differ. | 1) Identify defs guarded by `x == null` / boundary checks. 2) Require tests for **then** and **else** where policy says both are feasible. 3) Use JaCoCo branch counters on guard lines. | Branch pairs; bug counts | boundaryScore = f(branch coverage on guards, nullness bug backlog) | **PASS:** guards have both branches exercised + no open NP blockers. **WARN:** one branch weak in non-critical code. **FAIL:** single-branch only on security-sensitive null paths. |
| All Definition Coverage | Reporting Validation |**Audit Trail Verification** | **JaCoCo** `sessioninfo`; build metadata; SBOM/commit | JaCoCo: `sessioninfo id,start,dump`; report `name`. CI: git SHA, plugin versions. | **YES** for session metadata; **policy** for audit checklist | 1) Store jacoco.xml + static DU export + test git SHA. 2) Verify hashes, timestamps, and that report scope matches artifact under test. 3) Trace each published % back to inputs. | IDs, timestamps, hashes | audit_ok = (SHA matches) ∧ (report hash pinned) ∧ (tool versions logged) | **PASS:** full chain reproducible. **WARN:** minor metadata gap. **FAIL:** cannot reproduce coverage artefact for release candidate. |

---

## 7. Processed dataset (TSV)

| File | Role |
|------|------|
| `d:\Java\all_definition_coverage_metrics.tsv` | Six metrics × full analyst columns (same shape as statement/mutation TSVs); **regenerate** with `py -3 d:\Java\scripts\build_all_definition_coverage_tsv.py` after `mvn test jacoco:report` on spring-petclinic. |

## 8. Relationship to the existing repo layout

Sibling folders under `d:\Java` include **`defuse`** (ASM-DefUse demo). **All Definition Coverage** is the *test criterion and measurement story* layered on top of **def–use facts**; this **`all_definition_coverage`** folder documents that criterion and how to combine tooling — it does not replace **`defuse`**.

---

## 9. Next steps (if you want executable numbers)

1. Run `mvn test jacoco:report` in `spring-petclinic` and pin `target/site/jacoco/jacoco.xml`.
2. Choose a static DU exporter (extend **`defuse`** demo or adopt WALA/Soot/Spoon).
3. Implement a small script that joins **def line ids** with JaCoCo `line` probes and prints **AllDefs%** for a pilot class (e.g. `PetValidator`).

That joins aligns with the structured table above without pretending **JaCoCo alone** implements all-definitions coverage — it is the usual **execution witness**, not the DU graph.
