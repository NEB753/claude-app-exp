<#
Build the Quest 2 APK and put it on the headset (neb 2026-11-30: "an APK I can sideload and play from my headset on
Quest 2 standard settings ... push updates out"). Not run yet: needs the Android toolchain first (see below).

    powershell -ExecutionPolicy Bypass -File Tools\quest_update.ps1 [-NoPull] [-InstallOnly] [-QuestIp 192.168.1.50]

Steps: git pull (fast-forward) -> BuildCookRun Android ASTC Development (cook -iterate, so later updates only cook what
changed) -> adb install -r (keeps saves and settings) -> launch it on the headset.
Updates later are the same command: a new APK over the old one. Over the cable, or over Wi-Fi once paired: plug in
once and run `adb tcpip 5555`, then pass -QuestIp <headset IP> (Settings > Wi-Fi > the network > IP) with no cable.
The headset picks its own settings at launch: Quest 2 gets the Oculus_Quest2 profile (standard), Quest 3 / 3S gets
Oculus_Quest3 (DefaultDeviceProfiles.ini matching rules); the in-game Graphics page can still change them.

Toolchain (one time, UE 5.7): Android Studio (includes the JDK), then Engine\Extras\Android\SetupAndroid.bat, which
fetches SDK platform android-34, build-tools 35.0.1 and NDK r27c. Headset: developer mode on (Meta Horizon phone app),
"Allow USB debugging" accepted in the headset the first time it is plugged in. The editor must be closed while this runs.
Logs: Saved/Logs/quest_update_<timestamp>.log
#>
param([switch]$NoPull, [switch]$InstallOnly, [string]$QuestIp = "")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)     # ...\Frontiers1650
$Repo = Split-Path -Parent $Root
$Project = Join-Path $Root "Frontiers1650.uproject"
$Engine = "C:\Program Files\Epic Games\UE_5.7\Engine"
$Archive = Join-Path $Repo "Builds"
$Package = "com.frontiers1650.vrslice"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Log = Join-Path $Root "Saved\Logs\quest_update_$Stamp.log"
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
function Say($m) { $l = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $m; Write-Host $l; Add-Content -Path $Log -Value $l }

# adb: Android SDK platform-tools, or Meta Quest Developer Hub's copy
$adb = @("$env:ANDROID_HOME\platform-tools\adb.exe", "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe",
         "$env:ProgramFiles\Meta Quest Developer Hub\resources\bin\adb.exe") | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $adb) { Say "ABORT: adb not found. Install Android Studio + run SetupAndroid.bat (see the header)."; exit 2 }

if (-not $InstallOnly) {
  if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) { Say "ABORT: an Unreal editor is running; close it first."; exit 2 }
  if (-not $env:NDKROOT -and -not $env:NDK_ROOT) { Say "ABORT: no Android NDK (NDKROOT). Run Engine\Extras\Android\SetupAndroid.bat."; exit 2 }
  if (-not $NoPull) {
    Say "git pull --ff-only"
    & git -C $Repo pull --ff-only 2>&1 | ForEach-Object { Add-Content -Path $Log -Value $_ }
    if ($LASTEXITCODE -ne 0) { Say "git pull failed; fix that or use -NoPull."; exit 3 }
  }
  $uat = @("BuildCookRun", "-project=$Project", "-noP4", "-platform=Android", "-cookflavor=ASTC", "-clientconfig=Development",
           "-build", "-cook", "-iterate", "-stage", "-pak", "-package", "-archive", "-archivedirectory=$Archive", "-utf8output", "-unattended")
  Say "BuildCookRun Android ASTC (first run cooks everything: expect a long one)"
  & "$Engine\Build\BatchFiles\RunUAT.bat" @uat 2>&1 | Tee-Object -FilePath $Log -Append | Select-String -Pattern "BUILD SUCCESSFUL|BUILD FAILED|Error:" | ForEach-Object { Say $_.Line }
  if ($LASTEXITCODE -ne 0) { Say "Packaging FAILED (exit $LASTEXITCODE); see $Log"; exit 4 }
}

$apk = Get-ChildItem -Path (Join-Path $Archive "Android_ASTC") -Filter "*.apk" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $apk) { Say "ABORT: no APK under $Archive\Android_ASTC"; exit 5 }
Say ("APK {0} ({1:N0} MB, {2})" -f $apk.Name, ($apk.Length / 1MB), $apk.LastWriteTime)

if ($QuestIp) { Say "adb connect $QuestIp:5555"; & $adb connect "$($QuestIp):5555" | ForEach-Object { Say $_ } }
$devices = & $adb devices | Select-String -Pattern "\tdevice$"
if (-not $devices) { Say "No headset: plug it in (and accept 'Allow USB debugging' inside it) or pass -QuestIp."; exit 6 }
Say "Installing (keeps saves and settings)"
& $adb install -r -g $apk.FullName 2>&1 | ForEach-Object { Say $_ }
if ($LASTEXITCODE -ne 0) { Say "Install FAILED"; exit 7 }
# UE's packaged APK may also need its data folder pushed when the data is not inside the APK: the archive's
# Install_*.bat does that; run it instead if the game starts to a black screen.
& $adb shell monkey -p $Package -c android.intent.category.LAUNCHER 1 | Out-Null
Say "Launched $Package on the headset. Find it later under Library > Unknown Sources."
