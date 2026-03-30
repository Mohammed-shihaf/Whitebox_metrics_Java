"""One-off / regen: write D:\\Java\\tool_metrics_matrix.csv with rich tool dataset descriptions."""
from __future__ import annotations

import csv
from pathlib import Path

OUT = Path(r"d:\Java\tool_metrics_matrix.csv")

ROWS: list[tuple[str, str, str]] = [
    (
        "CK (ckjm-ext / CK-style static metrics)",
        '''CK is a multi-level metrics tool. Each output file measures a different scope:

class.csv — one row per class
Measures the whole class as a single unit. Classic C&K OO metrics live here.

Key columns: file, class, type, cbo, wmc, dit, noc, rfc, lcom, loc, totalMethodsQty, totalFieldsQty, nosi, uniqueWordsQty, modifiers, …

Example rows (illustrative):
file, class, type, cbo, wmc, dit, noc, rfc, lcom, loc, totalMethodsQty, …
App.java, com.example.App, class, 0, 1, 1, 0, 1, 0, 5, 1, …
→ "The class App as a whole has WMC=1, DIT=1, LOC=5 …"

method.csv — one row per method
Drills into each method. Method-specific fields (constructor, line, parametersQty, methodsInvokedQty, returnsQty, hasJavaDoc, …).

Example:
file, class, method, constructor, line, wmc, loc, parametersQty, …
App.java, App, main/1[String[]], false, 4, 1, 3, 1, …
→ "Method main starts at line 4, 1 parameter, LOC=3 …"

field.csv — one row per field
Columns: file, class, method, variable, usage (which methods use the field).

variable.csv — one row per local / parameter
Columns: file, class, method, variable, usage (use counts).''',
        '''Run: java -jar ckjm-ext.jar … or Maven CK plugin → target CK CSVs.

class.csv sample (conceptual):
App.java,com.example.App,class,0,1,1,0,1,0,5,1,0,…

method.csv sample:
App.java,com.example.App,main/1[String[]],false,4,1,3,1,…

field.csv may be header-only if the class has no fields:
file,class,method,variable,usage

variable.csv sample:
App.java,com.example.App,main/1[String[]],args,0''',
    ),
    (
        "JaCoCo",
        '''JaCoCo is multi-scope coverage: XML (hierarchical), optional CSV/HTML.

jacoco.xml — tree scopes (outer → inner):
1) report(name) — whole project or aggregate name; root <counter type="INSTRUCTION|LINE|BRANCH|COMPLEXITY|METHOD|CLASS" missed="" covered=""/>.
2) sessioninfo(id,start,dump) — ties report to exec dump(s).
3) package(name) — per-package counters + nested class/sourcefile.
4) class(name,sourcefilename) — class counters; nested method + sourcefile.
5) method(name,desc,line) — method-level counters.
6) sourcefile(name) under package — line-level probes: line(nr,mi,ci,mb,cb) where mi/ci = instruction missed/covered on line, mb/cb = branch missed/covered.

→ "Line 38: mi=0 ci=3 mb=0 cb=0" means that source line was fully covered for instructions; no branch probes on that line.

jacoco.csv (report-aggregate or module) — typically one row per bundle line with GROUP, PACKAGE, CLASS, INSTRUCTION_MISSED, INSTRUCTION_COVERED, BRANCH_MISSED, BRANCH_COVERED, LINE_MISSED, LINE_COVERED, …

exec file: jacoco.exec — binary execution data; XML is produced by report goal.''',
        '''spring-petclinic target/site/jacoco/jacoco.xml — excerpt (conceptual JSON view):
{"report_name":"petclinic","counter_types":["INSTRUCTION","BRANCH","LINE","COMPLEXITY","METHOD","CLASS"],"example_line":{"nr":"38","mi":"0","ci":"3","mb":"0","cb":"0"},"example_package_counters":{"INSTRUCTION":{"missed":53,"covered":785}}}
Full report aggregates at root and drills to package → sourcefile → line.

commons-lang jacoco.xml root (example): LINE missed=568 covered=15780 → LINE% ≈ 96.53%.''',
    ),
    (
        "SpotBugs (FindBugs XML / SARIF)",
        '''SpotBugs emits static bug findings, not coverage.

spotbugsXml.xml (or main.xml) — top-level BugCollection:
- FindBugsSummary: total_bugs, total_classes, total_size, java_version, cpu_seconds, clock_seconds, …
- ClassStats: per-class bugs= count
- BugInstance: type, priority, rank, category, classname, Method/Field/SourceLine children
- BugCategory / BugPattern metadata (depending on export)

Each BugInstance ≈ one finding: e.g. NP_NULL_ON_SOME_PATH, DM_STRING_CTOR, with SourceLine start/end and sourcepath.

SARIF export (optional): runs[], results[] with ruleId, locations[].

→ Use for correctness / debt metrics; pair with JaCoCo for "untested but buggy?" overlays.''',
        '''Sample FindBugsSummary fragment:
<FindBugsSummary total_classes="47" total_bugs="12" total_size="12400" java_version="21.0.3" …>

Sample BugInstance (illustrative):
<BugInstance type="NP_NULL_ON_SOME_PATH" priority="1" rank="9" category="CORRECTNESS">
  <Class classname="com.example.pay.PaymentGateway"/>
  <SourceLine sourcepath="PaymentGateway.java" start="112" end="112"/>
</BugInstance>''',
    ),
    (
        "PIT (Pitest)",
        '''PIT mutation testing — primary machine-readable output: mutations.xml.

mutations.xml:
- Root: mutations(partial="true|false") — partial if timeouts/limits hit
- mutation: attributes detected, status (KILLED|SURVIVED|NO_COVERAGE|…), numberOfTestsRun
- Child elements: sourceFile, mutatedClass, mutatedMethod, methodDescription, lineNumber, mutator (FQCN), indexes, blocks, killingTest (when KILLED), description

HTML reports: line coverage on mutated classes, per-package summaries.

Console: headline mutation score %, test strength %, counts by status, per-mutator breakdown.

→ Each <mutation> row = one mutant; aggregate kill rate = KILLED / total mutations.''',
        '''spring-petclinic target/pit-reports/mutations.xml — sample mutation element:
{"detected":"true","status":"KILLED","numberOfTestsRun":"1","sourceFile":"PetController.java","mutatedClass":"org.springframework.samples.petclinic.owner.PetController","mutatedMethod":"findPet","lineNumber":"78","mutator":"org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator","killingTest":"org.springframework.samples.petclinic.owner.PetControllerTests…","description":"negated conditional"}''',
    ),
    (
        "Git (CLI — log / diff / churn)",
        '''Git provides version history; no single "churn score" field — metrics are derived.

Common outputs:
1) git log --oneline / --shortstat — commit count; per-commit files changed, insertions, deletions
2) git log --pretty=tformat: --numstat — per file per commit: insertions, deletions, path (aggregated across log range)
3) git log --name-only --pretty=format: — list paths touched per commit (repeat paths if file changed in multiple commits)
4) git diff <base>..<head> --stat — summary for working tree or range

Use for: code churn, hotspot files, author activity, coupling with CI timestamps.

Optional wrapper: JGit or tools emitting TSV (e.g. commit_touch_count per path).''',
        '''commons-lang — sample 30-day window (illustrative):
commits: 22; numstat sum: +187 / −107 lines; churn_lines(ins+del)=294; unique paths: 16; unique .java: 11
Top path by commit count: src/changes/changes.xml (6 commits in window)

GitChurn-style TSV (if using JGit helper):
commit_touch_count	file_path
42	src/main/java/.../Owner.java
38	pom.xml''',
    ),
    (
        "diff-coverage-maven-plugin (+ JaCoCo exec)",
        '''Compares git diff range to JaCoCo execution data — coverage on **changed** lines only.

Typical outputs:
- Console table: line/branch/instruction coverage % restricted to diff vs ref (e.g. origin/main..HEAD)
- target/site/diffCoverage/*.xml when plugin configured and diff non-empty

Inputs: jacoco.exec, source roots, git ref (e.g. -Ddiff.ref=refs/remotes/origin/main).

Requires: non-empty diff; clean tree vs ref may show "| Total | no diff |".

→ Pairs with JaCoCo XML for full-project %; diff-coverage for **new/changed** code gate.''',
        '''spring-petclinic: mvn -Pmetrics-diff-coverage test diff-coverage:diffCoverage
Sample console tail when no diff: | Total | no diff |
With local commits vs base: line_violation / covered ratios on changed hunks only.''',
    ),
    (
        "Coverage delta stack (two JaCoCo XMLs + optional CoberturaLineDelta)",
        '''Full stack for temporal or file deltas:
- JaCoCo jacoco.xml (two reports): root and package <counter LINE|BRANCH|…> compared for ΔLINE%, ΔBRANCH%
- Per-line: sourcefile/line (nr,mi,ci,mb,cb) for drill-down
- diff-coverage-maven-plugin: changed-line coverage (see diff-coverage row)
- CoberturaLineDelta (optional): two Cobertura XMLs → per-file line delta stdout (not default in petclinic)

Git: defines diff scope for diff-coverage (-Ddiff.ref).''',
        '''Two jacoco.xml files: parse root LINE missed/covered each; ΔLINE% = LINE%_new − LINE%_baseline.
Scripts in d:\\Java\\scripts\\build_coverage_delta_tsv.py automate single vs baseline comparison.''',
    ),
    (
        "JQF (JQuickFuzz + Zest — edu.berkeley.cs.jqf)",
        '''Coverage-guided fuzzing — metrics are fuzzer state, not JaCoCo line%.

Maven: jqf-maven-plugin goal jqf:fuzz (-Dclass, -Dmethod, -Dtime).

Artifacts: target/fuzz-results/<qualifiedClass>/<method>/plot_data (CSV log); .cur_input; failure queues.

plot_data columns (header): unix_time, cycles_done, cur_path, paths_total, pending_total, pending_favs, map_size, unique_crashes, unique_hangs, max_depth, execs_per_sec, valid_inputs, invalid_inputs, valid_cov, all_covered_probes, valid_covered_probes, …

→ paths_total / map_size relate to coverage-guided exploration bitmap; pair with JaCoCo on same build for line/branch %.''',
        '''d:\\Java\\jqf_path_probe after mvn jqf:fuzz … — sample plot_data row:
{"unix_time":1774724729,"cycles_done":5,"cur_path":1,"paths_total":3,"map_size":"0.01%","unique_crashes":0,"execs_per_sec":1912.62,"valid_inputs":10889,"all_covered_probes":9,"valid_covered_probes":9}''',
    ),
    (
        "ASM-DefUse (DefUseDemo / asm-defuse)",
        '''Bytecode-level def-use / flow analysis — typically custom stdout or API, not a standard CSV suite.

Example stdout labels: Class, Method, Instructions, Basic blocks, successor counts per instruction.

Library: FlowAnalyzer / DefUseAnalyzer on ASM models (see saeg/asm-defuse or project DefUseDemo).

→ Use for all-defs / all-uses **static** sets; join with JaCoCo for execution witness.''',
        '''spring-petclinic NamedEntity.class (illustrative):
Class: org.springframework.samples.petclinic.model.NamedEntity
Method: getName()Ljava/lang/String;
Instructions: 3
Basic blocks: 1
Example: instruction 0 has 1 successor(s)''',
    ),
    (
        "Java Pathfinder + SPF (JPF/SPF)",
        '''Symbolic / explicit state-space exploration; metrics are listener-defined (states explored, path conditions, property violations). Not a single standard CSV.

Requires JPF build from upstream; not Maven Central one-jar for typical Java 17 projects here.

For installable coverage-guided exploration on modern Java, prefer JQF row; JPF optional when configured from sources.''',
        '''Placeholder: {"tool":"jpf-core","states_explored":null,"result":"configure_listeners_upstream"}''',
    ),
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        w.writerow(["Tools", "What metric it supports", "Raw metrics"])
        w.writerows(ROWS)
    print(f"Wrote {len(ROWS)} tool rows to {OUT}")


if __name__ == "__main__":
    main()
