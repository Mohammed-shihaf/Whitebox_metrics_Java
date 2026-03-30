# Git churn — metric mapping

| Concept | Interpretation |
|---------|----------------|
| High churn | Files/commits frequently changed — higher regression risk |
| Hotspots | Sort by commit count (this tool prints paths sorted by touches) |

**This repo — implementation:** [JGit](https://www.eclipse.org/jgit/) (`org.eclipse.jgit:org.eclipse.jgit`).

**Usage**

From repository root:

`mvn -pl git_churn exec:java "-Dexec.args=C:\path\to\git\repo"`

Optional second argument — only walk commits reachable from a ref (e.g. `main`):

`mvn -pl git_churn exec:java "-Dexec.args=C:\path\to\repo main"`

Main class: `tools.coverage.git.GitChurn`
