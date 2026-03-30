#Requires -Version 5.1
<#
  Runs the full Java metrics toolchain on spring-petclinic:
    1) JaCoCo test + report
    2) diff-coverage (git-scoped changed-line coverage)
    3) Optional PIT mutation (slow)
    4) Regenerates coverage_delta_jacoco_metrics.tsv and mutation_score_pit_metrics.tsv

  Usage:
    .\run_full_metrics_stack.ps1
    .\run_full_metrics_stack.ps1 -SkipPit
#>
param(
    [switch] $SkipPit,
    [string] $Maven = "d:\Java\.tools\apache-maven-3.9.9\bin\mvn.cmd",
    [string] $PetclinicPom = "d:\Java\spring-petclinic\pom.xml"
)

$ErrorActionPreference = "Stop"

function Invoke-Maven {
    param([string[]] $Args)
    & $Maven @Args
    if ($LASTEXITCODE -ne 0) { throw "Maven failed: mvn $($Args -join ' ')" }
}

Write-Host "== JaCoCo: test + report ==" -ForegroundColor Cyan
Invoke-Maven @("-f", $PetclinicPom, "test", "jacoco:report")

Write-Host "== diff-coverage: changed-line coverage (profile metrics-diff-coverage) ==" -ForegroundColor Cyan
Invoke-Maven @("-f", $PetclinicPom, "-Pmetrics-diff-coverage", "test", "diff-coverage:diffCoverage")

if (-not $SkipPit) {
    Write-Host "== PIT: mutation testing (profile metrics-pitest) — may take several minutes ==" -ForegroundColor Cyan
    Invoke-Maven @("-f", $PetclinicPom, "-Pmetrics-pitest", "org.pitest:pitest-maven:mutationCoverage")
} else {
    Write-Host "== Skipping PIT (-SkipPit) ==" -ForegroundColor Yellow
}

Write-Host "== Regenerate TSV datasets ==" -ForegroundColor Cyan
py -3 "d:\Java\scripts\build_coverage_delta_tsv.py" `
    --new "d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml" `
    --baseline "d:\Java\spring-petclinic\target\site\jacoco\jacoco.xml" `
    --output "d:\Java\coverage_delta_jacoco_metrics.tsv"
if ($LASTEXITCODE -ne 0) { throw "build_coverage_delta_tsv.py failed" }

if (-not $SkipPit) {
    py -3 "d:\Java\scripts\build_mutation_score_pit_tsv.py"
    if ($LASTEXITCODE -ne 0) { throw "build_mutation_score_pit_tsv.py failed" }
}

Write-Host "Done. See d:\Java\METRICS_FULL_TOOL_STACK.md" -ForegroundColor Green
