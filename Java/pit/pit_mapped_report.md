# PIT (Pitest) — metric mapping

| Concept | PIT output |
|--------|------------|
| Test strength | Mutation score = killed / total mutations |
| Weak tests | `SURVIVED` mutations (and equivalent / no coverage) |

**Typical locations:** `target/pit-reports/.../mutations.xml` (Maven), or Gradle PIT plugin output directory.

**Integration:** Configure `pitest-maven` or `info.solidsoft.pitest` Gradle plugin; run `mvn org.pitest:pitest-maven:mutationCoverage` or the Gradle `pitest` task.

**Maven snippet:** `pit/src/main/resources/pom-snippets/pitest-maven-plugin.xml`

**This repo — summarize `mutations.xml`**

From repository root: `mvn -pl pit exec:java "-Dexec.args=path\to\mutations.xml"`

Main class: `tools.coverage.pit.PitMutationsSummary`
