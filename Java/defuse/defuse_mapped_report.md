# ASM-DefUse — metric mapping

**Tool:** [saeg/asm-defuse](https://github.com/saeg/asm-defuse) — definition–use and control/data-flow on bytecode (ASM).

| Your concept | ASM-DefUse capability |
|--------------|------------------------|
| Deep logic / DU chains | `DefUseChain` search over definitions and uses |
| Cross-component mapping | Use per-class ASM `ClassReader` + your call graph / project wiring |
| Ghost / unreachable | Combine with control-flow (successors/predecessors) and your reachability policy |

**Dependency:** Declared in this module’s `pom.xml` (`br.usp.each.saeg:asm-defuse`).

**This repo — flow analysis demo on a `.class` file**

From repository root: `mvn -pl defuse exec:java "-Dexec.args=path\to\YourClass.class"`

Main class: `tools.coverage.defuse.DefUseDemo`

**Note:** Static analysis on bytecode, not runtime line coverage like JaCoCo.
