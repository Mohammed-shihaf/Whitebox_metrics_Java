# JQF path probe (Zest)

Minimal **Java 17** module using **JQF 2.1** (`jqf-fuzz` + `jqf-maven-plugin`) for **coverage-guided** fuzzing. This complements **JaCoCo** (line/branch %) when you need **path discovery** pressure beyond fixed unit tests.

## Dependencies (installed via Maven)

- `edu.berkeley.cs.jqf:jqf-fuzz:2.1` (test)
- `edu.berkeley.cs.jqf:jqf-maven-plugin:2.1`

## Commands

```bash
mvn -f d:\Java\jqf_path_probe\pom.xml test
mvn -f d:\Java\jqf_path_probe\pom.xml jqf:fuzz -Dclass=tools.coverage.jqfprobe.RouteMathTest -Dmethod=fuzzClassify -Dtime=30s
```

## Outputs

- `target/fuzz-results/.../plot_data` — CSV log (paths_total, probes, valid_inputs, crashes, …)
- `target/fuzz-results/.../.cur_input` — last generated input

See `d:\Java\tool_metrics_matrix.csv` row **JQF (JQuickFuzz + Zest)** for field mapping.
