<#
Package Frontiers: 1650 for Win64 (PCVR), Development, into C:\Unreal Projects\Colonial-EXP\Builds\Windows.

    powershell -ExecutionPolicy Bypass -File Tools\package_win64.ps1 [-NoPull] [-NoIterate]

Steps: git pull (fast-forward only) -> build the Frontiers1650 Win64 Development game target -> BuildCookRun
(cook -iterate so later runs only cook what changed, stage, pak + IoStore, archive). Content/Data (SurfaceMap.f1sm,
Instances/*.f1si) is staged as non-UFS (DefaultGame.ini DirectoriesToAlwaysStageAsNonUFS=Data); the script checks the
files made it into the archive. Development keeps the log and console. The editor must be closed.
Logs: Saved/Logs/package_win64_<timestamp>.log (this script) and the UAT logs it prints.
#>
param([switch]$NoPull, [switch]$NoIterate)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)     # ...\Frontiers1650
$Repo = Split-Path -Parent $Root
$Project = Join-Path $Root "Frontiers1650.uproject"
$Engine = "C:\Program Files\Epic Games\UE_5.7\Engine"
$Archive = Join-Path $Repo "Builds"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Log = Join-Path $Root "Saved\Logs\package_win64_$Stamp.log"
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
function Say($m) { $l = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $m; Write-Host $l; Add-Content -Path $Log -Value $l }
$t0 = Get-Date

if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) { Say "ABORT: an Unreal editor is running; close it first."; exit 2 }

if (-not $NoPull) {
  Say "git pull --ff-only"
  $out = & git -C $Repo pull --ff-only 2>&1; $out | ForEach-Object { Add-Content -Path $Log -Value $_ }
  if ($LASTEXITCODE -ne 0) { Say "git pull failed (local changes or diverged branch); fix that or use -NoPull."; exit 3 }
}

Say "Building Frontiers1650 Win64 Development"
& "$Engine\Build\BatchFiles\Build.bat" Frontiers1650 Win64 Development -Project="$Project" -NoUBA 2>&1 | Tee-Object -Variable b | Out-Null
$b | ForEach-Object { Add-Content -Path $Log -Value $_ }
if ($LASTEXITCODE -ne 0) { Say "Game target build FAILED (exit $LASTEXITCODE)"; $b | Select-String -Pattern "error" | Select-Object -First 20 | ForEach-Object { Say $_.Line }; exit 4 }
Say ($b | Select-String -Pattern "Result:" | Select-Object -Last 1).Line

$uat = @("BuildCookRun", "-project=$Project", "-noP4", "-platform=Win64", "-clientconfig=Development", "-build", "-skipbuildeditor",
         "-cook", "-stage", "-pak", "-iostore", "-compressed", "-prereqs", "-archive", "-archivedirectory=$Archive", "-utf8output", "-unattended")
if (-not $NoIterate) { $uat += "-iterate" }
Say ("RunUAT " + ($uat -join " "))
& "$Engine\Build\BatchFiles\RunUAT.bat" @uat 2>&1 | Tee-Object -Variable u | Out-Null
$u | ForEach-Object { Add-Content -Path $Log -Value $_ }
$rc = $LASTEXITCODE
$u | Select-String -Pattern "Error:|error |Warning: .*(missing|failed|Failed)" | Select-Object -First 30 | ForEach-Object { Say ("  " + $_.Line.Trim()) }
if ($rc -ne 0) { Say "BuildCookRun FAILED (exit $rc). Full log: $Log"; exit 5 }

$exe = Get-ChildItem -Path $Archive -Recurse -Filter "Frontiers1650.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $exe) { Say "BuildCookRun reported success but Frontiers1650.exe is not under $Archive"; exit 6 }
$buildDir = $exe.Directory.FullName
$data = Get-ChildItem -Path $buildDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match "\\Content\\Data\\" }
Say ("Staged Content/Data files: " + (($data | ForEach-Object { "{0} ({1:N0} B)" -f $_.Name, $_.Length }) -join ", "))
if (-not ($data | Where-Object { $_.Extension -eq ".f1si" })) { Say "WARNING: no Instances/*.f1si in the build: the island's plants would be missing" }
if (-not ($data | Where-Object { $_.Extension -eq ".f1sm" })) { Say "WARNING: no SurfaceMap.f1sm in the build: footsteps fall back to dirt" }
$size = (Get-ChildItem -Path $buildDir -Recurse -File | Measure-Object -Property Length -Sum).Sum
Say ("Build: {0}  ({1:N2} GB)" -f $exe.FullName, ($size / 1GB))
Say ("Done in {0:N1} min. Log: {1}" -f ((Get-Date) - $t0).TotalMinutes, $Log)
