#!/usr/bin/env python3
"""Generate tool_metrics_matrix.csv (Excel-friendly UTF-8 BOM). Re-run after capturing new tool outputs."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tool_metrics_matrix.csv"

# Rows: (Tools, What metric it supports, Raw metrics) — Java tooling suite only; values from spring-petclinic / commons-lang runs.
ROWS: list[tuple[str, str, str]] = [
    (
        "JaCoCo",
        "JaCoCo XML report fields: report(name); sessioninfo(id,start,dump); package(name); class(name,sourcefilename); "
        "method(name,desc,line); counter(type,missed,covered) where type ∈ INSTRUCTION,LINE,BRANCH,COMPLEXITY,METHOD,CLASS; "
        "sourcefile(name); line(nr,mi,ci,mb,cb).",
        (
            "spring-petclinic target/site/jacoco/jacoco.xml — excerpt (NamedEntity.java sourcefile rollup):\n"
            '{"counter_types":["INSTRUCTION","BRANCH","LINE","COMPLEXITY","METHOD","CLASS"],'
            '"example_line":{"nr":"38","mi":"0","ci":"3","mb":"0","cb":"0"},'
            '"example_package_counters":{"INSTRUCTION":{"missed":53,"covered":785}}}\n'
            "Full report also aggregates at report root for whole project."
        ),
    ),
    (
        "PIT (Pitest)",
        "mutations.xml: mutations(partial); mutation(detected,status,numberOfTestsRun); sourceFile; mutatedClass; "
        "mutatedMethod; methodDescription; lineNumber; mutator; indexes/index; blocks/block; killingTest; description. "
        "Console: mutation score %, test strength %, per-mutator KILLED/SURVIVED/NO_COVERAGE counts.",
        (
            "spring-petclinic target/pit-reports/mutations.xml — sample mutation element:\n"
            '{"detected":"true","status":"KILLED","numberOfTestsRun":"1",'
            '"sourceFile":"PetController.java","mutatedClass":"org.springframework.samples.petclinic.owner.PetController",'
            '"mutatedMethod":"findPet","lineNumber":"78",'
            '"mutator":"org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator",'
            '"killingTest":"org.springframework.samples.petclinic.owner.PetControllerTests...[method:processCreationFormSuccess()]",'
            '"description":"negated conditional"}'
        ),
    ),
    (
        "Coverage delta (CoberturaLineDelta + build plugins)",
        "For Cobertura XML: coverage(line-rate,branch-rate,...); packages/package; classes/class(filename,name); "
        "lines/line(number,hits). Maven/Gradle delta plugins additionally scope JaCoCo to git diff (changed lines only).",
        (
            "No Cobertura XML produced by default in spring-petclinic/commons-lang (JaCoCo native jacoco.xml only). "
            "When two Cobertura files exist, CLI prints per-filename: covered_lines baseline→new (delta), total_lines delta. "
            "Example synthetic line-level shape: "
            '{"filename":"src/main/java/App.java","covered_lines_old":10,"covered_lines_new":12,"total_lines":50}'
        ),
    ),
    (
        "Git churn (JGit — GitChurn)",
        "Stdout TSV: commit_touch_count, file_path (each file incremented once per commit that touched it in parent diff).",
        (
            "spring-petclinic sample lines (truncated):\n"
            "42\tsrc/main/java/org/springframework/samples/petclinic/model/Owner.java\n"
            "38\tpom.xml\n"
            "(full run lists all touched paths sorted by count descending)"
        ),
    ),
    (
        "ASM-DefUse (DefUseDemo)",
        "Stdout labels: Class, Method, Instructions, Basic blocks, Example successor count for insn 0. "
        "Library exposes FlowAnalyzer/DefUseAnalyzer on bytecode (see saeg/asm-defuse).",
        (
            "spring-petclinic NamedEntity.class:\n"
            "Class: org.springframework.samples.petclinic.model.NamedEntity\n"
            "Method: getName()Ljava/lang/String;\n"
            "Instructions: 3\n"
            "Basic blocks: 1\n"
            "Example: instruction 0 has 1 successor(s)"
        ),
    ),
    (
        "Java Pathfinder + Symbolic PathFinder (JPF/SPF)",
        "No fixed report file from this repo layout; typical listener exports: states explored, properties, traces, "
        "path conditions — configured per analysis run (not JaCoCo-style %).",
        (
            "Not executed against spring-petclinic/commons-lang in CI here. "
            "Placeholder record shape: "
            '{"tool":"jpf-core","states_explored":null,"result":"configure_listeners_upstream"}'
        ),
    ),
]


def main() -> None:
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        w.writerow(["Tools", "What metric it supports", "Raw metrics"])
        for row in ROWS:
            w.writerow(row)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
