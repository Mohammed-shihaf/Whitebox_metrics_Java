# Coverage delta — metric mapping

**Full stack index:** `d:\Java\METRICS_FULL_TOOL_STACK.md` (JaCoCo + diff-coverage + optional CoberturaLineDelta + Git).

| Goal | Tool / approach |
|------|-----------------|
| Coverage on **changed lines only** | [diff-coverage-maven-plugin](https://github.com/SurpSG/diff-coverage-maven-plugin) — **enabled on spring-petclinic** as Maven profile **`metrics-diff-coverage`** (uses JaCoCo `.exec` + git diff). Gradle: [gw-kit/delta-coverage-plugin](https://github.com/gw-kit/delta-coverage-plugin). |
| **Regression** between two Cobertura XML reports | This module’s `CoberturaLineDelta` (line hits per file) |
| **Regression** between two JaCoCo XML reports | `scripts/build_coverage_delta_tsv.py` |
| JaCoCo → Cobertura | Use JaCoCo’s Cobertura XML reporter or a converter in your build |

**This repo — compare two Cobertura XML files**

From repository root:

`mvn -pl coverage_delta exec:java "-Dexec.args=baseline.xml new.xml"`

Main class: `tools.coverage.delta.CoberturaLineDelta`
