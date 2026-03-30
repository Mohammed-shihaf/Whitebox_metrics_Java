# Java Pathfinder (JPF) + Symbolic PathFinder — path exploration

**Chosen OSS stack (Apache 2.0):**

| Component | Role |
|-----------|------|
| [jpf-core](https://github.com/javapathfinder/jpf-core) | Custom JVM, state exploration, listeners |
| [jpf-symbc](https://github.com/SymbolicPathFinder/jpf-symbc) (Symbolic PathFinder) | Symbolic execution on top of JPF |

**Your metric list → how JPF/SPF maps**

| Phrase | Technical mapping |
|--------|---------------------|
| Runtime Journey Monitoring | Execution traces / `Search` + `VM` listeners |
| Full Logic Validation | Assertions / properties checked along paths |
| Gap Identification | Uncovered branches / unverified properties |
| Deep Logic Probing | State-space search + symbolic path conditions |
| Iterative Route Analysis | Iterative deepening / configurable search policies |
| Ghost Code Discovery | Unreachable under analysis (report unreachable instructions) |
| Error Flow Verification | Exception paths, `UncaughtException` analysis |
| Cross-Component Mapping | Multi-class classpath, composition of analyses |
| Automated Quality Enforcement | CI: run JPF with fail-on-property-violation |
| Path Coverage % | Fraction of feasible paths explored vs budget (reporting is analysis-specific) |

**Install:** Clone `jpf-core`, follow its Gradle wiki; add `jpf-symbc` as a JPF project extension per SPF docs.

**This Maven module:** Documentation only (`packaging` `pom`). JPF is not built here.

**Note:** JPF targets **verification / symbolic execution**, not the same “line %” as JaCoCo; combine with JaCoCo for classical test coverage.
