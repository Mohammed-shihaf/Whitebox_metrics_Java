# JaCoCo — metric mapping

| Concept | JaCoCo report |
|--------|----------------|
| Line coverage | `LINE` counters |
| Branch coverage | `BRANCH` counters |
| Instruction coverage | `INSTRUCTION` counters |
| Method / class granularity | Nested `package` → `class` → `method` |

**Outputs:** Run Maven/Gradle with JaCoCo agent; read `target/site/jacoco/jacoco.xml` (Maven) or Gradle `jacocoTestReport` output.

**Maven snippet (copy into your app POM):** `jacoco/src/main/resources/pom-snippets/jacoco-maven-plugin.xml`

**This repo — summarize a report XML**

From repository root: `mvn -pl jacoco exec:java "-Dexec.args=path\to\jacoco.xml"`

Or: `cd jacoco` then `mvn exec:java "-Dexec.args=path\to\jacoco.xml"`

Main class: `tools.coverage.jacoco.JacocoXmlSummary`
