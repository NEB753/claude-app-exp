# Build and deploy — Frontiers: 1650

**Engine: UE 5.7.4 (retargeted from 5.5 on 2026-11-28). 5.7 wants Android NDK r27c, android-34, build-tools 35.0.1.** **Nothing in this file has been executed yet.** The project was scaffolded in a cloud sandbox with no Unreal Engine,
no Windows toolchain, no Android SDK/NDK and no headset. These are the intended steps; record what actually happens in
`CHANGELOG.md` and fix this file when reality differs. Version numbers must be checked against Epic's *Android Development
Requirements* page for **UE 5.5** before installing.

## 1. Prerequisites (Windows 10/11 PC)
| Tool | Version (verify) | Notes |
|---|---|---|
| Unreal Engine | 5.5.x | Epic Games Launcher, include "Android" target platform and "Editor symbols for debugging" |
| Visual Studio 2022 | 17.8 or newer | Workloads: *Game development with C++*, *.NET desktop*; component: Windows 10/11 SDK, MSVC v143 |
| Android Studio | version listed by Epic for 5.5 | Installs SDK, platform-tools, and JDK 17 |
| Android SDK | Platform 34, Build-Tools 34.x, Platform-Tools, Command-line Tools | `ANDROID_HOME` |
| Android NDK | r25b (Epic's 5.5 requirement — verify) | `NDKROOT` |
| Java | JDK 17 (Android Studio's bundled JBR) | `JAVA_HOME` |
| Meta Quest | Quest 2/3 with Developer Mode on (Meta Horizon phone app), USB-C data cable | Accept the USB debugging prompt in the headset |
| Optional | Meta Quest Developer Hub, OVR Metrics Tool | for install, logs and performance overlay |

After Android Studio is installed run `Engine\Extras\Android\SetupAndroid.bat` from the UE 5.5 install to fetch the matching SDK/NDK, then restart the editor. In *Project Settings > Platforms > Android SDK*, confirm SDK, NDK, Java paths and API level.

Check: `adb devices` lists the headset as `device` (not `unauthorized`).

## 2. Generate and compile
1. Right-click `Frontiers1650.uproject` → *Generate Visual Studio project files*.
2. Open `Frontiers1650.sln`, configuration **Development Editor | Win64**, build `Frontiers1650`.
   Command line equivalent:
   ```
   "<UE>\Engine\Build\BatchFiles\Build.bat" Frontiers1650Editor Win64 Development -Project="<repo>\Frontiers1650\Frontiers1650.uproject" -WaitMutex
   ```
3. Expect first-compile errors: the code has never been compiled (see `KNOWN_ISSUES.md` for the likeliest spots). Fix, rebuild, log what changed.

## 3. Build the vertical slice level
1. Launch the editor (`Frontiers1650.uproject`).
2. *Tools > Execute Python Script…* → `Content/Python/build_vertical_slice.py` (Python plugin is enabled in the .uproject).
3. *Build > Build Lighting Only* (Production quality for a final pass), save.
4. *Play > VR Preview* with a PCVR link (Quest Link / Air Link) to test interactions before packaging.

## 4. Package for Quest (Android ASTC)
Editor: *Platforms > Android > Package Project* with texture format **ASTC**, configuration Development.
Command line:
```
"<UE>\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="<repo>\Frontiers1650\Frontiers1650.uproject" ^
  -platform=Android -cookflavor=ASTC -clientconfig=Development -build -cook -stage -pak -package ^
  -archive -archivedirectory="<repo>\Frontiers1650\Build\Android" -nop4 -utf8output
```
Key settings already in `Config/DefaultEngine.ini` (verify in the editor): package name `com.frontiers1650.vrslice`,
arm64 only, Vulkan only (no ES3.1), Min/Target SDK 32, `bPackageForMetaQuest`, ASTC only, Mobile HDR off, multiview on, MSAA 4×.

## 5. Install and run
```
adb install -r Build\Android\Android_ASTC\Frontiers1650-arm64.apk
adb shell am start -n com.frontiers1650.vrslice/com.epicgames.unreal.GameActivity
adb logcat -s UE:V
```
(or run the generated `Install_Frontiers1650-arm64.bat`). In the headset: *Library > Unknown Sources*.

## 6. Windows PCVR build (optional)
*Platforms > Windows > Package Project*, or `RunUAT BuildCookRun -platform=Win64 …`. Requires an OpenXR runtime (Meta Quest Link or SteamVR set as active OpenXR runtime).

## 7. Measure
Enable OVR Metrics Tool overlay; record GPU/CPU frame time, FPS, foveation level, draw calls (`stat rhi`) into `PERFORMANCE_BUDGET.md`.

## Running work on the creator's PC from an agent
A cloud agent cannot compile Unreal. To let an agent drive steps 2–5, start a Remote Control session on the PC that has UE 5.5 and the repo checked out; the agent can then run the commands above and read the logs directly.
