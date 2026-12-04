# U01 — Unity project setup
**Areaᚹ** client · **Depends onᚹ** — · **Sizeᚹ** S · **Needsᚹ**
Unity 6 LTS (6000.x)
## Goal
Create the Unity project at `client/` with URPᚺ the packages from
docs/07 §1ᚺ and the assembly layout from docs/07 §2. No game code
yet.
## Read first
ᚠ `docs/07_unity_client.md` lines 5–33 (§1 stackᚺ §2 assemblies)
and lines 35–45 (§3 scenes).
ᚠ `docs/11_code_standards.md` lines 222–230 (§12 C# rules).
## Steps
1. Unity Hub → New project → ᛒUniversal 3Dᛒ template → location
`client/` (the folder must be `client`ᚺ not `client/HiddenAgenda`).
2. Package Managerᚹ install Input Systemᚺ Cinemachine 3ᚺ
Addressablesᚺ `com.unity.nuget.newtonsoftᚠjson`ᚺ Timelineᚺ Test
Framework. Set Active Input Handling to ᛒInput System Package
(New)ᛒ.
3. Create folders under `Assets/HiddenAgenda/`ᚹ `Core/`ᚺ `Core/
Generated/`ᚺ `Net/`ᚺ `Presentation/`ᚺ `UI/`ᚺ `Audio/`ᚺ `Editor/`ᚺ
`Dev/`ᚺ `Tests/EditMode/`ᚺ `Scenes/`ᚺ `Config/`.
4. Add one `.asmdef` per folder (Create → Assembly Definition)ᚹ
ᚠ `HA.Core`ᚹ references Newtonsoft.Json (add
`Newtonsoft.Json.dll` under Assembly References).
ᚠ `HA.Net` → `HA.Core`.
ᚠ `HA.Presentation` → `HA.Core`ᚺ `HA.Net`ᚺ `Unity.Cinemachine`ᚺ
`Unity.InputSystem`.
ᚠ `HA.UI` → `HA.Core`ᚺ `HA.Net`.
ᚠ `HA.Audio` → `HA.Core`.
ᚠ `HA.Editor` → all above; Platformsᚹ Editor only.
ᚠ `HA.Dev` → `HA.Core`ᚺ `HA.Net`ᚺ `HA.UI`; Define Constraintsᚹ
`HA_DEV`.
ᚠ `HA.Tests.EditMode` → `HA.Core`ᚺ `HA.Net`; test assembly
(`UNITY_INCLUDE_TESTS`)ᚺ Editor only.
`HA.Core` must not reference any other HA assembly.
5. Create a `ClientConfig` ScriptableObject class in `HA.Core`
(`ClientConfig.cs`) with the numbers from docs/07ᚹ `healthTimeoutS =
30`ᚺ `modelLoadTimeoutS = 120`ᚺ `shutdownGraceS = 5`ᚺ
`frameCapInteractive = 60`ᚺ `frameCapWaiting = 30`ᚺ `maxFeedCameras
= 4`ᚺ `feedWidth = 320`ᚺ `feedHeight = 240`ᚺ `timelapseMinS = 1`ᚺ
`timelapseMaxS = 3`ᚺ `playerTextMax = 400`. Create the asset at
`Assets/HiddenAgenda/Config/ClientConfig.asset`.
6. Create empty scenes `Boot`ᚺ `MainMenu`ᚺ `Station`ᚺ
`ControlRoom`ᚺ `LabB`ᚺ `Debrief` in `Scenes/` and add them to Build
Settings in that order.
7. Add `client/.gitignore` (standard Unityᚹ `Library/`ᚺ `Temp/`ᚺ
`Obj/`ᚺ `Build/`ᚺ `Logs/`ᚺ `UserSettings/`ᚺ `*.csproj`ᚺ `*.sln`).
8. Create `client/THIRD_PARTY.md` with a table headerᚹ Asset |
Source | Licence | AIᚠassisted (y/n).
## Done when
ᚠ The project opens with zero console errors.
ᚠ Test Runner → EditMode shows the `HA.Tests.EditMode` assembly (an
empty `SmokeTest` that asserts `true` passes).
ᚠ `git status` shows no `Library/` files.
