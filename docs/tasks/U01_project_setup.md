# U01 — Unity project setup

**Area:** client · **Depends on:** — · **Size:** S · **Needs:** Unity 6 LTS (6000.x)

## Goal

Create the Unity project at `client/` with URP, the packages from docs/07 §1, and the assembly layout from docs/07 §2. No game code yet.

## Read first

- `docs/07_unity_client.md` lines 5–33 (§1 stack, §2 assemblies) and lines 35–45 (§3 scenes).
- `docs/11_code_standards.md` lines 222–230 (§12 C# rules).

## Steps

1. Unity Hub → New project → "Universal 3D" template → location `client/` (the folder must be `client`, not `client/HiddenAgenda`).
2. Package Manager: install Input System, Cinemachine 3, Addressables, `com.unity.nuget.newtonsoft-json`, Timeline, Test Framework. Set Active Input Handling to "Input System Package (New)".
3. Create folders under `Assets/HiddenAgenda/`: `Core/`, `Core/Generated/`, `Net/`, `Presentation/`, `UI/`, `Audio/`, `Editor/`, `Dev/`, `Tests/EditMode/`, `Scenes/`, `Config/`.
4. Add one `.asmdef` per folder (Create → Assembly Definition):
  - `HA.Core`: references Newtonsoft.Json (add `Newtonsoft.Json.dll` under Assembly References).
  - `HA.Net` → `HA.Core`.
  - `HA.Presentation` → `HA.Core`, `HA.Net`, `Unity.Cinemachine`, `Unity.InputSystem`.
  - `HA.UI` → `HA.Core`, `HA.Net`.
  - `HA.Audio` → `HA.Core`.
  - `HA.Editor` → all above; Platforms: Editor only.
  - `HA.Dev` → `HA.Core`, `HA.Net`, `HA.UI`; Define Constraints: `HA_DEV`.
  - `HA.Tests.EditMode` → `HA.Core`, `HA.Net`; test assembly (`UNITY_INCLUDE_TESTS`), Editor only.
  `HA.Core` must not reference any other HA assembly.
5. Create a `ClientConfig` ScriptableObject class in `HA.Core` (`ClientConfig.cs`) with the numbers from docs/07: `healthTimeoutS = 30`, `modelLoadTimeoutS = 120`, `shutdownGraceS = 5`, `frameCapInteractive = 60`, `frameCapWaiting = 30`, `maxFeedCameras = 4`, `feedWidth = 320`, `feedHeight = 240`, `timelapseMinS = 1`, `timelapseMaxS = 3`, `playerTextMax = 400`. Create the asset at `Assets/HiddenAgenda/Config/ClientConfig.asset`.
6. Create empty scenes `Boot`, `MainMenu`, `Station`, `ControlRoom`, `LabB`, `Debrief` in `Scenes/` and add them to Build Settings in that order.
7. Add `client/.gitignore` (standard Unity: `Library/`, `Temp/`, `Obj/`, `Build/`, `Logs/`, `UserSettings/`, `*.csproj`, `*.sln`).
8. Create `client/THIRD_PARTY.md` with a table header: Asset | Source | Licence | AI-assisted (y/n).

## Done when

- The project opens with zero console errors.
- Test Runner → EditMode shows the `HA.Tests.EditMode` assembly (an empty `SmokeTest` that asserts `true` passes).
- `git status` shows no `Library/` files.

