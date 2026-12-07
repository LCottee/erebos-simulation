using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using HiddenAgenda.Presentation;
using HiddenAgenda.Net;
using Unity.Cinemachine;
using HiddenAgenda.UI;
using UnityEditor.Build;
using UnityEngine.UIElements;

namespace HiddenAgenda.Editor
{
    public static class ProjectSetup
    {
        private const string Root = "Assets/HiddenAgenda";

        public static void CreateProjectAssets()
        {
            CreateConfig();
            CreateScenes();
            CreateCrtTestScene();
            CreateControlRoomScene();
            CreateTerminalPanel();
            CreateFeedStages();
            CreateLabBScene();
            CreateDebriefScene();
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
        }

        public static void EnableDevDefine()
        {
            SetDevDefine(true);
            AssetDatabase.ImportAsset(
                "Assets/HiddenAgenda/Dev/HA.Dev.asmdef",
                ImportAssetOptions.ForceUpdate
            );
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        }

        public static void DisableDevDefine()
        {
            SetDevDefine(false);
            AssetDatabase.ImportAsset(
                "Assets/HiddenAgenda/Dev/HA.Dev.asmdef",
                ImportAssetOptions.ForceUpdate
            );
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        }

        public static void BuildRelease()
        {
            var target = NamedBuildTarget.Standalone;
            var original = PlayerSettings.GetScriptingDefineSymbols(target);
            try
            {
                SetDevDefine(false);
                var scenes = EditorBuildSettings.scenes
                    .Where(scene => scene.enabled)
                    .Select(scene => scene.path)
                    .ToArray();
                var output = Path.Combine(
                    Path.GetFullPath(Path.Combine(Application.dataPath, "../..")),
                    "dist",
                    "client-release",
                    "HiddenAgenda.exe"
                );
                Directory.CreateDirectory(Path.GetDirectoryName(output)!);
                var options = new BuildPlayerOptions
                {
                    scenes = scenes,
                    locationPathName = output,
                    target = BuildTarget.StandaloneWindows64,
                    options = BuildOptions.None
                };
                var report = BuildPipeline.BuildPlayer(options);
                if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
                {
                    throw new InvalidOperationException(
                        $"Release build failed: {report.summary.result}"
                    );
                }
            }
            finally
            {
                PlayerSettings.SetScriptingDefineSymbols(target, original);
                AssetDatabase.Refresh();
            }
        }

        private static void SetDevDefine(bool enabled)
        {
            var target = NamedBuildTarget.Standalone;
            var defines = PlayerSettings.GetScriptingDefineSymbols(target)
                .Split(';', StringSplitOptions.RemoveEmptyEntries)
                .Where(value => value != "HA_DEV")
                .ToList();
            if (enabled)
            {
                defines.Add("HA_DEV");
            }
            PlayerSettings.SetScriptingDefineSymbols(
                target,
                string.Join(";", defines)
            );
        }

        public static void WireLiveSessionScenes()
        {
            var config = AssetDatabase.LoadAssetAtPath<ClientConfig>(
                Root + "/Config/ClientConfig.asset"
            );
            WireBoot(config);
            WireMainMenu();
            WireLiveControlRoom(config);
            WireLiveLabB(config);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
        }

        private static void WireBoot(ClientConfig config)
        {
            var scene = EditorSceneManager.OpenScene(Root + "/Scenes/Boot.unity");
            var root = GameObject.Find("Session Bootstrap");
            if (root == null)
            {
                root = new GameObject("Session Bootstrap");
            }
            var controller = root.GetComponent<BootController>();
            if (controller == null)
            {
                controller = root.AddComponent<BootController>();
            }
            var field = typeof(BootController).GetField(
                "config",
                System.Reflection.BindingFlags.Instance |
                System.Reflection.BindingFlags.NonPublic
            );
            field.SetValue(controller, config);
            EditorSceneManager.SaveScene(scene, Root + "/Scenes/Boot.unity");
        }

        private static void WireMainMenu()
        {
            var scene = EditorSceneManager.OpenScene(Root + "/Scenes/MainMenu.unity");
            if (GameObject.Find("Main Menu") == null)
            {
                new GameObject("Main Menu").AddComponent<MainMenuController>();
            }
            EditorSceneManager.SaveScene(scene, Root + "/Scenes/MainMenu.unity");
        }

        private static void WireLiveControlRoom(ClientConfig config)
        {
            var scene = EditorSceneManager.OpenScene(
                Root + "/Scenes/ControlRoom.unity"
            );
            var host = UnityEngine.Object.FindAnyObjectByType<StoreHost>();
            var occupancy = UnityEngine.Object.FindAnyObjectByType<OccupancyDriver>();
            var conversationRoot = GameObject.Find("Conversation Overlay") ??
                new GameObject("Conversation Overlay");
            var conversationDocument = conversationRoot.GetComponent<UIDocument>() ??
                conversationRoot.AddComponent<UIDocument>();
            conversationDocument.panelSettings = ScreenPanelSettings(
                Root + "/UI/Conversation/ConversationPanelSettings.asset"
            );
            var conversation = conversationRoot.GetComponent<ConversationView>() ??
                conversationRoot.AddComponent<ConversationView>();
            var portraits = AssetDatabase.LoadAssetAtPath<PortraitSet>(
                Root + "/UI/Conversation/PortraitSet.asset"
            );
            if (portraits == null)
            {
                portraits = ScriptableObject.CreateInstance<PortraitSet>();
                AssetDatabase.CreateAsset(
                    portraits,
                    Root + "/UI/Conversation/PortraitSet.asset"
                );
            }
            conversation.Configure(
                host,
                AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                    Root + "/UI/Conversation/ConversationView.uxml"
                ),
                AssetDatabase.LoadAssetAtPath<StyleSheet>(
                    Root + "/UI/Conversation/ConversationView.uss"
                ),
                portraits
            );

            var actionRoot = GameObject.Find("Affordance UI") ??
                new GameObject("Affordance UI");
            var actionDocument = actionRoot.GetComponent<UIDocument>() ??
                actionRoot.AddComponent<UIDocument>();
            actionDocument.panelSettings = ScreenPanelSettings(
                Root + "/UI/Affordances/AffordancePanelSettings.asset"
            );
            var invoker = actionRoot.GetComponent<AffordanceInvoker>() ??
                actionRoot.AddComponent<AffordanceInvoker>();
            invoker.Configure(host, actionDocument);

            var timeLapseRoot = GameObject.Find("Live Time Lapse") ??
                new GameObject("Live Time Lapse");
            var timeLapse = timeLapseRoot.GetComponent<TimeLapseController>() ??
                timeLapseRoot.AddComponent<TimeLapseController>();

            var liveRoot = GameObject.Find("Live Control Room") ??
                new GameObject("Live Control Room");
            var live = liveRoot.GetComponent<LiveControlRoom>() ??
                liveRoot.AddComponent<LiveControlRoom>();
            live.Configure(
                config,
                host,
                occupancy,
                conversation,
                timeLapse,
                invoker
            );
            var radioRoot = GameObject.Find("Radio Desk Panel") ??
                new GameObject("Radio Desk Panel");
            var radio = radioRoot.GetComponent<RadioDeskPanel>() ??
                radioRoot.AddComponent<RadioDeskPanel>();
            radio.Configure(
                UnityEngine.Object.FindAnyObjectByType<ControlRoomController>(),
                host,
                invoker
            );
            RefineControlRoom();
            EditorSceneManager.SaveScene(
                scene,
                Root + "/Scenes/ControlRoom.unity"
            );
        }

        private static void RefineControlRoom()
        {
            var door = GameObject.Find("Door");
            if (door == null)
            {
                return;
            }

            var amber = AssetDatabase.LoadAssetAtPath<Material>(
                Root + "/Presentation/Amber.mat"
            );
            var voidMaterial = AssetDatabase.LoadAssetAtPath<Material>(
                Root + "/Presentation/Void.mat"
            );
            if (GameObject.Find("Door Handle") == null)
            {
                var handle = CreateCube(
                    "Door Handle",
                    door.transform,
                    door.transform.position + new Vector3(0.15f, 0f, 0.45f),
                    new Vector3(0.08f, 0.45f, 0.08f),
                    amber
                );
                handle.transform.SetParent(door.transform.parent);
            }
            if (GameObject.Find("Door Inset") == null)
            {
                var inset = CreateCube(
                    "Door Inset",
                    door.transform.parent,
                    door.transform.position + new Vector3(0.12f, 0.2f, 0f),
                    new Vector3(0.04f, 1.8f, 0.9f),
                    voidMaterial
                );
                inset.transform.SetParent(door.transform.parent);
            }
            var shot = GameObject.Find("Door Shot");
            if (shot != null)
            {
                shot.transform.position = new Vector3(-0.75f, 1.85f, 3.3f);
                shot.transform.rotation = Quaternion.Euler(0f, -90f, 0f);
                var camera = shot.GetComponent<CinemachineCamera>();
                camera.Lens.FieldOfView = 50f;
            }
        }

        private static void WireLiveLabB(ClientConfig config)
        {
            var scene = EditorSceneManager.OpenScene(Root + "/Scenes/LabB.unity");
            var host = UnityEngine.Object.FindAnyObjectByType<StoreHost>();
            if (host == null)
            {
                host = new GameObject("Lab B Preview Store").AddComponent<StoreHost>();
            }
            var playback = host.GetComponent<FixturePlayback>();
            if (playback == null)
            {
                playback = host.gameObject.AddComponent<FixturePlayback>();
            }
            playback.SetStoreHost(host);

            var conversationRoot = GameObject.Find("Conversation Overlay") ??
                new GameObject("Conversation Overlay");
            var conversationDocument = conversationRoot.GetComponent<UIDocument>() ??
                conversationRoot.AddComponent<UIDocument>();
            conversationDocument.panelSettings = ScreenPanelSettings(
                Root + "/UI/Conversation/ConversationPanelSettings.asset"
            );
            var conversation = conversationRoot.GetComponent<ConversationView>() ??
                conversationRoot.AddComponent<ConversationView>();
            var portraits = AssetDatabase.LoadAssetAtPath<PortraitSet>(
                Root + "/UI/Conversation/PortraitSet.asset"
            );
            conversation.Configure(
                host,
                AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                    Root + "/UI/Conversation/ConversationView.uxml"
                ),
                AssetDatabase.LoadAssetAtPath<StyleSheet>(
                    Root + "/UI/Conversation/ConversationView.uss"
                ),
                portraits
            );

            var actionRoot = GameObject.Find("Affordance UI") ??
                new GameObject("Affordance UI");
            var actionDocument = actionRoot.GetComponent<UIDocument>() ??
                actionRoot.AddComponent<UIDocument>();
            actionDocument.panelSettings = ScreenPanelSettings(
                Root + "/UI/Affordances/AffordancePanelSettings.asset"
            );
            var invoker = actionRoot.GetComponent<AffordanceInvoker>() ??
                actionRoot.AddComponent<AffordanceInvoker>();
            invoker.Configure(host, actionDocument);
            foreach (var hotspot in UnityEngine.Object
                .FindObjectsByType<Hotspot>(FindObjectsInactive.Include))
            {
                var targetId = hotspot.gameObject.name == "Lab Door"
                    ? "loc:corridor_a"
                    : hotspot.TargetId;
                hotspot.Configure(targetId, host, invoker);
            }

            var timeLapseRoot = GameObject.Find("Live Time Lapse") ??
                new GameObject("Live Time Lapse");
            var timeLapse = timeLapseRoot.GetComponent<TimeLapseController>() ??
                timeLapseRoot.AddComponent<TimeLapseController>();
            var liveRoot = GameObject.Find("Live Location") ??
                new GameObject("Live Location");
            var live = liveRoot.GetComponent<LiveLocation>() ??
                liveRoot.AddComponent<LiveLocation>();
            live.Configure(config, host, conversation, timeLapse, invoker);
            RefineLabB();
            EditorSceneManager.SaveScene(scene, Root + "/Scenes/LabB.unity");
        }

        private static void RefineLabB()
        {
            var root = GameObject.Find("LabBShowcase");
            if (root == null)
            {
                return;
            }
            var concrete = AssetDatabase.LoadAssetAtPath<Material>(
                Root + "/Presentation/ConcreteLabB.mat"
            );
            var voidMaterial = AssetDatabase.LoadAssetAtPath<Material>(
                Root + "/Presentation/VoidLabB.mat"
            );
            var amber = AssetDatabase.LoadAssetAtPath<Material>(
                Root + "/Presentation/AmberLabB.mat"
            );
            AddDetailCube(root.transform, "Equipment Rack", new Vector3(0.9f, 1.1f, 4.2f), new Vector3(1.4f, 2.2f, 0.45f), voidMaterial);
            AddDetailCube(root.transform, "Rack Shelf 1", new Vector3(0.9f, 1.5f, 3.95f), new Vector3(1.15f, 0.12f, 0.5f), concrete);
            AddDetailCube(root.transform, "Rack Shelf 2", new Vector3(0.9f, 0.85f, 3.95f), new Vector3(1.15f, 0.12f, 0.5f), concrete);
            AddDetailCube(root.transform, "Bench Instrument", new Vector3(-1.5f, 1.48f, 1.1f), new Vector3(0.9f, 0.25f, 0.65f), concrete);
            AddDetailCube(root.transform, "Bench Screen", new Vector3(-1.45f, 1.88f, 1.15f), new Vector3(0.75f, 0.45f, 0.08f), amber);
            AddDetailCube(root.transform, "Bench Keyboard", new Vector3(-1.5f, 1.67f, 0.55f), new Vector3(0.85f, 0.08f, 0.35f), voidMaterial);
            AddDetailCube(root.transform, "Freezer Control", new Vector3(2.0f, 1.55f, 3.08f), new Vector3(0.18f, 0.28f, 0.08f), amber);
            AddDetailCube(root.transform, "Floor Drain", new Vector3(0.1f, 0.015f, -1.4f), new Vector3(1.7f, 0.03f, 0.42f), voidMaterial);
            AddDetailCube(root.transform, "Wall Vent", new Vector3(-3.88f, 3.3f, 0.8f), new Vector3(0.03f, 0.7f, 1.3f), voidMaterial);
            AddDetailCube(root.transform, "Biohazard Stripe 1", new Vector3(-3.05f, 2.0f, 4.36f), new Vector3(0.32f, 1.1f, 0.02f), amber);
            AddDetailCube(root.transform, "Biohazard Stripe 2", new Vector3(-2.45f, 2.0f, 4.36f), new Vector3(0.18f, 1.1f, 0.02f), voidMaterial);
            AddDetailCylinder(root.transform, "Sample Tube 1", new Vector3(-2.0f, 1.7f, 1.15f), 0.06f, 0.38f, amber);
            AddDetailCylinder(root.transform, "Sample Tube 2", new Vector3(-1.75f, 1.7f, 1.15f), 0.06f, 0.38f, amber);
            AddDetailCylinder(root.transform, "Pipe Upright", new Vector3(-3.75f, 2.0f, 3.8f), 0.08f, 3.2f, concrete);
            AddRoomLabel(root.transform);
        }

        private static void AddDetailCube(
            Transform parent,
            string name,
            Vector3 position,
            Vector3 scale,
            Material material
        )
        {
            if (GameObject.Find(name) != null)
            {
                return;
            }
            CreateCube(name, parent, position, scale, material);
        }

        private static void AddDetailCylinder(
            Transform parent,
            string name,
            Vector3 position,
            float radius,
            float height,
            Material material
        )
        {
            if (GameObject.Find(name) != null)
            {
                return;
            }
            var cylinder = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            cylinder.name = name;
            cylinder.transform.SetParent(parent);
            cylinder.transform.position = position;
            cylinder.transform.localScale = new Vector3(radius, height / 2f, radius);
            cylinder.GetComponent<Renderer>().sharedMaterial = material;
        }

        private static void AddRoomLabel(Transform parent)
        {
            var existing = GameObject.Find("Lab B Room Label");
            if (existing != null)
            {
                existing.transform.rotation = Quaternion.identity;
                return;
            }
            var label = new GameObject("Lab B Room Label");
            label.transform.SetParent(parent);
            label.transform.position = new Vector3(-1.3f, 3.4f, 4.35f);
            label.transform.rotation = Quaternion.identity;
            var text = label.AddComponent<TextMesh>();
            text.text = "LAB B // BIOLOGICAL SAMPLES";
            text.anchor = TextAnchor.MiddleCenter;
            text.fontSize = 48;
            text.characterSize = 0.06f;
            text.color = new Color(0.88f, 0.63f, 0.25f);
        }

        private static PanelSettings ScreenPanelSettings(string path)
        {
            var settings = AssetDatabase.LoadAssetAtPath<PanelSettings>(path);
            if (settings != null)
            {
                return settings;
            }

            settings = ScriptableObject.CreateInstance<PanelSettings>();
            settings.targetTexture = null;
            AssetDatabase.CreateAsset(settings, path);
            return settings;
        }

        private static void CreateConfig()
        {
            const string path = Root + "/Config/ClientConfig.asset";
            if (AssetDatabase.LoadAssetAtPath<ClientConfig>(path) != null)
            {
                return;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            AssetDatabase.CreateAsset(ScriptableObject.CreateInstance<ClientConfig>(), path);
        }

        private static void CreateScenes()
        {
            string[] sceneNames =
            {
                "Boot",
                "MainMenu",
                "Station",
                "ControlRoom",
                "LabB",
                "Debrief"
            };
            Directory.CreateDirectory(Root + "/Scenes");
            var scenes = new EditorBuildSettingsScene[sceneNames.Length];
            for (var index = 0; index < sceneNames.Length; index++)
            {
                var path = $"{Root}/Scenes/{sceneNames[index]}.unity";
                if (!File.Exists(path))
                {
                    var scene = EditorSceneManager.NewScene(
                        NewSceneSetup.DefaultGameObjects,
                        NewSceneMode.Single
                    );
                    EditorSceneManager.SaveScene(scene, path);
                }

                scenes[index] = new EditorBuildSettingsScene(path, true);
            }

            EditorBuildSettings.scenes = scenes;
        }

        private static void CreateCrtTestScene()
        {
            const string materialPath = Root + "/Presentation/CrtFeed.mat";
            const string texturePath = Root + "/Presentation/CrtFeedPreview.renderTexture";
            const string scenePath = Root + "/Scenes/CrtFeedPreview.unity";
            var material = AssetDatabase.LoadAssetAtPath<Material>(materialPath);
            if (material == null)
            {
                material = new Material(Shader.Find("HiddenAgenda/CrtFeed"));
                AssetDatabase.CreateAsset(material, materialPath);
            }

            var texture = AssetDatabase.LoadAssetAtPath<RenderTexture>(texturePath);
            if (texture == null)
            {
                texture = new RenderTexture(320, 240, 16)
                {
                    name = "CrtFeedPreview"
                };
                AssetDatabase.CreateAsset(texture, texturePath);
            }

            if (File.Exists(scenePath))
            {
                return;
            }

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var camera = new GameObject("Camera");
            var cameraComponent = camera.AddComponent<Camera>();
            cameraComponent.transform.position = new Vector3(0, 0, -5);
            cameraComponent.clearFlags = CameraClearFlags.SolidColor;
            cameraComponent.backgroundColor = new Color(0.02f, 0.02f, 0.03f);

            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "CRT Feed";
            quad.GetComponent<Renderer>().sharedMaterial = material;
            var feed = quad.AddComponent<CrtFeedMaterial>();
            feed.FeedTexture = texture;
            var demo = new GameObject("Effects Slider").AddComponent<CrtEffectsDemo>();
            demo.SetFeed(feed);
            EditorSceneManager.SaveScene(scene, scenePath);
        }

        private static void CreateControlRoomScene()
        {
            const string scenePath = Root + "/Scenes/ControlRoom.unity";
            var scene = EditorSceneManager.OpenScene(scenePath);
            if (GameObject.Find("ControlRoomBlockout") != null)
            {
                return;
            }

            var root = new GameObject("ControlRoomBlockout");
            var voidMaterial = SolidMaterial("Void", new Color(0.027f, 0.031f, 0.039f));
            var concreteMaterial = SolidMaterial("Concrete", new Color(0.36f, 0.37f, 0.35f));
            var amberMaterial = SolidMaterial("Amber", new Color(0.88f, 0.63f, 0.25f));
            var crtMaterial = AssetDatabase.LoadAssetAtPath<Material>(
                Root + "/Presentation/CrtFeed.mat"
            );

            CreateCube("Desk", root.transform, new Vector3(0, 0.6f, 0), new Vector3(4f, 1.2f, 1.4f), concreteMaterial);
            CreateCube("Terminal", root.transform, new Vector3(1.4f, 1.4f, 0.15f), new Vector3(0.9f, 0.7f, 0.3f), voidMaterial);
            CreateCube("Radio Desk", root.transform, new Vector3(-2.5f, 1.1f, 1.2f), new Vector3(1.5f, 1.4f, 0.8f), concreteMaterial);
            CreateCube("Evidence Board", root.transform, new Vector3(3.1f, 1.9f, 2.2f), new Vector3(0.18f, 1.8f, 2.4f), amberMaterial);
            CreateCube("Door", root.transform, new Vector3(-3.7f, 1.8f, 3.3f), new Vector3(0.2f, 3f, 1.5f), concreteMaterial);

            var monitorWall = new GameObject("Monitor Wall").transform;
            monitorWall.SetParent(root.transform);
            var screenIndex = 0;
            for (var row = 0; row < 2; row++)
            {
                for (var column = 0; column < 4; column++)
                {
                    var screen = GameObject.CreatePrimitive(PrimitiveType.Quad);
                    screen.name = $"Feed {screenIndex + 1:00}";
                    screen.transform.SetParent(monitorWall);
                    screen.transform.position = new Vector3(
                        -1.8f + column * 0.9f,
                        2.6f - row * 0.7f,
                        3.7f
                    );
                    screen.transform.localScale = new Vector3(0.75f, 0.56f, 1f);
                    screen.transform.rotation = Quaternion.Euler(0, 180, 0);
                    screen.GetComponent<Renderer>().sharedMaterial = crtMaterial;
                    screen.AddComponent<CrtFeedMaterial>();
                    screenIndex++;
                }
            }

            var large = GameObject.CreatePrimitive(PrimitiveType.Quad);
            large.name = "Selected Feed";
            large.transform.SetParent(monitorWall);
            large.transform.position = new Vector3(2.15f, 2.3f, 3.7f);
            large.transform.localScale = new Vector3(1.2f, 0.9f, 1f);
            large.transform.rotation = Quaternion.Euler(0, 180, 0);
            large.GetComponent<Renderer>().sharedMaterial = crtMaterial;
            large.AddComponent<CrtFeedMaterial>();

            var source = new GameObject("Main Camera").AddComponent<Camera>();
            source.transform.position = new Vector3(0, 1.7f, -2.5f);
            var brain = source.gameObject.AddComponent<CinemachineBrain>();
            brain.DefaultBlend = new CinemachineBlendDefinition(
                CinemachineBlendDefinition.Styles.EaseInOut,
                0.6f
            );
            source.gameObject.AddComponent<AudioListener>();

            var seated = CreateShot("Seated", new Vector3(0, 1.7f, -2.5f), Quaternion.identity);
            var parallax = seated.gameObject.AddComponent<HeadParallax>();
            var controllerObject = new GameObject("Control Room Controller");
            controllerObject.transform.SetParent(root.transform);
            var controller = controllerObject.AddComponent<ControlRoomController>();
            var config = AssetDatabase.LoadAssetAtPath<ClientConfig>(
                Root + "/Config/ClientConfig.asset"
            );
            var targets = new List<LookTarget>
            {
                CreateLookTarget("Monitor Wall", new Vector3(0, 2.1f, 2.5f), new Quaternion(), root.transform),
                CreateLookTarget("Terminal", new Vector3(1.2f, 1.5f, -0.8f), new Quaternion(), root.transform),
                CreateLookTarget("Radio Desk", new Vector3(-2f, 1.4f, 0.3f), new Quaternion(), root.transform),
                CreateLookTarget("Evidence Board", new Vector3(2f, 1.8f, 1.1f), new Quaternion(), root.transform),
                CreateLookTarget("Door", new Vector3(-2.2f, 1.7f, 2.1f), new Quaternion(), root.transform)
            };
            controller.SetSeatedCamera(source, seated);
            controller.SetTargets(targets);
            parallax.Configure(config, controller);

            var storeHost = new GameObject("Store Host").AddComponent<StoreHost>();
            var playback = storeHost.gameObject.AddComponent<FixturePlayback>();
            playback.SetStoreHost(storeHost);
            EditorSceneManager.SaveScene(scene, scenePath);
        }

        private static LookTarget CreateLookTarget(
            string name,
            Vector3 position,
            Quaternion rotation,
            Transform parent
        )
        {
            var shot = CreateShot(name + " Shot", position, rotation);
            shot.transform.SetParent(parent);
            var hotspot = GameObject.CreatePrimitive(PrimitiveType.Cube);
            hotspot.name = name + " Hotspot";
            hotspot.transform.SetParent(parent);
            hotspot.transform.position = position;
            hotspot.transform.localScale = Vector3.one * 0.5f;
            var collider = hotspot.GetComponent<Collider>();
            return new LookTarget(name, shot, collider);
        }

        private static CinemachineCamera CreateShot(
            string name,
            Vector3 position,
            Quaternion rotation
        )
        {
            var camera = new GameObject(name).AddComponent<CinemachineCamera>();
            camera.transform.position = position;
            camera.transform.rotation = rotation;
            camera.Priority = 10;
            return camera;
        }

        private static GameObject CreateCube(
            string name,
            Transform parent,
            Vector3 position,
            Vector3 scale,
            Material material
        )
        {
            var cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
            cube.name = name;
            cube.transform.SetParent(parent);
            cube.transform.position = position;
            cube.transform.localScale = scale;
            cube.GetComponent<Renderer>().sharedMaterial = material;
            return cube;
        }

        private static Material SolidMaterial(string name, Color color)
        {
            var path = Root + $"/Presentation/{name}.mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material != null)
            {
                return material;
            }

            material = new Material(Shader.Find("Universal Render Pipeline/Lit"))
            {
                color = color
            };
            AssetDatabase.CreateAsset(material, path);
            return material;
        }

        private static void CreateTerminalPanel()
        {
            var scenePath = Root + "/Scenes/ControlRoom.unity";
            var scene = EditorSceneManager.OpenScene(scenePath);
            var terminal = GameObject.Find("Terminal");
            if (terminal == null || terminal.GetComponent<TerminalPanel>() != null)
            {
                return;
            }

            var settingsPath = Root + "/UI/Terminal/TerminalPanelSettings.asset";
            var settings = AssetDatabase.LoadAssetAtPath<PanelSettings>(settingsPath);
            if (settings == null)
            {
                settings = ScriptableObject.CreateInstance<PanelSettings>();
                AssetDatabase.CreateAsset(settings, settingsPath);
            }

            var texturePath = Root + "/UI/Terminal/TerminalScreen.renderTexture";
            var texture = AssetDatabase.LoadAssetAtPath<RenderTexture>(texturePath);
            if (texture == null)
            {
                texture = new RenderTexture(640, 480, 16)
                {
                    name = "TerminalScreen"
                };
                AssetDatabase.CreateAsset(texture, texturePath);
            }

            settings.targetTexture = texture;
            var document = terminal.AddComponent<UIDocument>();
            document.panelSettings = settings;
            var panel = terminal.AddComponent<TerminalPanel>();
            panel.Configure(
                GameObject.Find("Store Host")!.GetComponent<StoreHost>(),
                Camera.main,
                terminal.GetComponent<Collider>(),
                texture,
                settings,
                AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                    Root + "/UI/Terminal/Shell.uxml"
                ),
                AssetDatabase.LoadAssetAtPath<StyleSheet>(
                    Root + "/UI/Terminal/Shell.uss"
                ),
                AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                    Root + "/UI/Terminal/Apps/App.uxml"
                )
            );
            terminal.GetComponent<Renderer>().material =
                new Material(Shader.Find("Universal Render Pipeline/Unlit"));
            terminal.GetComponent<Renderer>().material.mainTexture = texture;
            EditorSceneManager.SaveScene(scene, scenePath);
        }

        private static void CreateFeedStages()
        {
            var scene = EditorSceneManager.OpenScene(Root + "/Scenes/ControlRoom.unity");
            if (GameObject.Find("Feed Stages") != null)
            {
                return;
            }

            var root = new GameObject("Feed Stages");
            var stages = new List<FeedStage>();
            stages.Add(CreateFeedStage(
                "Lab B",
                "loc:lab_b",
                new Vector3(20, -100, 0),
                new[]
                {
                    new KeyValuePair<string, Vector3>(
                        "spot:lab_b.bench",
                        new Vector3(-1.5f, 0, 0)
                    ),
                    new KeyValuePair<string, Vector3>(
                        "spot:lab_b.door",
                        new Vector3(1.5f, 0, 2)
                    )
                },
                root.transform
            ));
            stages.Add(CreateFeedStage(
                "Mess",
                "loc:mess",
                new Vector3(-20, -100, 0),
                new[]
                {
                    new KeyValuePair<string, Vector3>(
                        "spot:mess.table",
                        new Vector3(0, 0, 0)
                    )
                },
                root.transform
            ));

            var actorIds = new[]
            {
                "char:player",
                "char:vahl",
                "char:okafor",
                "char:quinlan",
                "char:brandt",
                "char:reyes",
                "char:hale"
            };
            var standIns = new List<StandIn>();
            foreach (var actorId in actorIds)
            {
                var figure = GameObject.CreatePrimitive(PrimitiveType.Capsule);
                figure.name = actorId;
                figure.transform.SetParent(root.transform);
                figure.transform.position = new Vector3(0, -100, 0);
                figure.transform.localScale = Vector3.one * 0.6f;
                figure.GetComponent<Renderer>().sharedMaterial =
                    AssetDatabase.LoadAssetAtPath<Material>(Root + "/Presentation/PreviewLight.mat");
                var standIn = figure.AddComponent<StandIn>();
                standIn.Configure(actorId);
                standIns.Add(standIn);
            }

            var storeHost = GameObject.Find("Store Host")!.GetComponent<StoreHost>();
            var driver = root.AddComponent<OccupancyDriver>();
            driver.Configure(storeHost, stages, standIns);
            var pool = root.AddComponent<FeedCameraPool>();
            var monitors = GameObject.FindObjectsByType<CrtFeedMaterial>(
                FindObjectsInactive.Include
            ).Where(component =>
                component.name.StartsWith("Feed ", StringComparison.Ordinal) ||
                component.name == "Selected Feed"
            ).ToList();
            pool.Configure(
                AssetDatabase.LoadAssetAtPath<ClientConfig>(
                    Root + "/Config/ClientConfig.asset"
                ),
                storeHost,
                stages,
                monitors
            );
            EditorSceneManager.SaveScene(scene, Root + "/Scenes/ControlRoom.unity");
        }

        private static FeedStage CreateFeedStage(
            string name,
            string location,
            Vector3 origin,
            KeyValuePair<string, Vector3>[] spotValues,
            Transform parent
        )
        {
            var stageObject = new GameObject(name + " Feed Stage");
            stageObject.transform.SetParent(parent);
            stageObject.transform.position = origin;
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = name + " Floor";
            floor.transform.SetParent(stageObject.transform);
            floor.transform.localPosition = Vector3.zero;
            floor.GetComponent<Renderer>().sharedMaterial =
                AssetDatabase.LoadAssetAtPath<Material>(Root + "/Presentation/PreviewLight.mat");
            var spots = new List<FeedSpot>();
            foreach (var value in spotValues)
            {
                var spot = new GameObject(value.Key);
                spot.transform.SetParent(stageObject.transform);
                spot.transform.localPosition = value.Value;
                spots.Add(new FeedSpot(value.Key, spot.transform));
            }

            var cameraObject = new GameObject(name + " Camera");
            cameraObject.transform.SetParent(stageObject.transform);
            cameraObject.transform.localPosition = new Vector3(0, 3, -5);
            cameraObject.transform.LookAt(stageObject.transform);
            var stageCamera = cameraObject.AddComponent<Camera>();
            stageCamera.enabled = false;
            var stage = stageObject.AddComponent<FeedStage>();
            stage.Configure(location, stageCamera, spots);
            return stage;
        }

        private static void CreateLabBScene()
        {
            const string path = Root + "/Scenes/LabB.unity";
            var scene = EditorSceneManager.OpenScene(path);
            if (GameObject.Find("LabBShowcase") != null)
            {
                return;
            }

            var root = new GameObject("LabBShowcase");
            var concrete = SolidMaterial(
                "ConcreteLabB",
                new Color(0.36f, 0.37f, 0.35f)
            );
            var voidMaterial = SolidMaterial(
                "VoidLabB",
                new Color(0.027f, 0.031f, 0.039f)
            );
            var amber = SolidMaterial(
                "AmberLabB",
                new Color(0.88f, 0.63f, 0.25f)
            );

            CreateCube("Floor", root.transform, new Vector3(0, -0.1f, 0), new Vector3(8, 0.2f, 9), concrete);
            CreateCube("North Wall", root.transform, new Vector3(0, 2.2f, 4.5f), new Vector3(8, 4.4f, 0.2f), concrete);
            CreateCube("West Wall", root.transform, new Vector3(-4, 2.2f, 0), new Vector3(0.2f, 4.4f, 9), concrete);
            var bench = CreateCube("Lab Bench", root.transform, new Vector3(-1.2f, 0.7f, 1), new Vector3(3.2f, 1.4f, 1), voidMaterial);
            var freezer = CreateCube("Sample Freezer", root.transform, new Vector3(2.5f, 1.2f, 3.7f), new Vector3(1.4f, 2.4f, 1), voidMaterial);
            CreateCube("Frost", root.transform, new Vector3(2.5f, 1.8f, 3.18f), new Vector3(1.1f, 1.1f, 0.02f), amber);
            var door = CreateCube("Lab Door", root.transform, new Vector3(3.7f, 1.7f, -3.8f), new Vector3(0.25f, 3.4f, 1.8f), voidMaterial);
            CreateCube("Warning Stencil", root.transform, new Vector3(-2.8f, 2.4f, 4.36f), new Vector3(1.6f, 0.45f, 0.02f), amber);

            var fluorescent = new GameObject("Fluorescent");
            fluorescent.transform.SetParent(root.transform);
            fluorescent.transform.position = new Vector3(0, 4, 0);
            var lamp = fluorescent.AddComponent<Light>();
            lamp.type = LightType.Rectangle;
            lamp.color = new Color(0.79f, 0.84f, 0.81f);
            lamp.intensity = 8f;
            var taskLight = new GameObject("Amber Task Lamp").AddComponent<Light>();
            taskLight.transform.SetParent(root.transform);
            taskLight.transform.position = new Vector3(-2, 2.2f, 1);
            taskLight.type = LightType.Point;
            taskLight.color = new Color(0.88f, 0.63f, 0.25f);
            taskLight.intensity = 18f;

            var source = new GameObject("Lab Camera").AddComponent<Camera>();
            source.transform.position = new Vector3(0, 1.9f, -4.2f);
            source.gameObject.AddComponent<CinemachineBrain>();
            var shots = new List<CinemachineCamera>
            {
                CreateShot("Lab B Wide", new Vector3(0, 2.3f, -4), Quaternion.Euler(8, 0, 0)),
                CreateShot("Lab B Bench", new Vector3(-3.1f, 1.8f, -0.8f), Quaternion.Euler(0, 65, 0)),
                CreateShot("Lab B Freezer", new Vector3(3.5f, 2f, 0.8f), Quaternion.Euler(5, -145, 0))
            };
            var controller = root.AddComponent<LocationSceneController>();
            controller.Configure(source, shots);

            var store = new GameObject("Lab B Preview Store").AddComponent<StoreHost>();
            AddLabBHotspot(bench, "cont:lab_b_bench", store);
            AddLabBHotspot(freezer, "spot:lab_b.bench", store);
            AddLabBHotspot(door, "spot:lab_b.door", store);
            EditorSceneManager.SaveScene(scene, path);
        }

        private static void AddLabBHotspot(
            GameObject target,
            string id,
            StoreHost store
        )
        {
            var hotspot = target.AddComponent<Hotspot>();
            hotspot.Configure(id, store);
        }

        public static void CaptureLabBScreenshots()
        {
            var scene = EditorSceneManager.OpenScene(Root + "/Scenes/LabB.unity");
            var outputDirectory = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../Screenshots")
            );
            Directory.CreateDirectory(outputDirectory);
            var shots = GameObject.FindObjectsByType<CinemachineCamera>(
                FindObjectsInactive.Include
            ).OrderBy(camera => camera.name).ToArray();
            var capture = new GameObject("Lab Screenshot Camera").AddComponent<Camera>();
            capture.targetTexture = new RenderTexture(1280, 720, 24);
            for (var index = 0; index < shots.Length; index++)
            {
                capture.transform.SetPositionAndRotation(
                    shots[index].transform.position,
                    shots[index].transform.rotation
                );
                capture.Render();
                RenderTexture.active = capture.targetTexture;
                var image = new Texture2D(1280, 720, TextureFormat.RGB24, false);
                image.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0);
                image.Apply();
                File.WriteAllBytes(
                    Path.Combine(outputDirectory, $"labb_{index + 1:00}.png"),
                    image.EncodeToPNG()
                );
                RenderTexture.active = null;
                UnityEngine.Object.DestroyImmediate(image);
            }

            UnityEngine.Object.DestroyImmediate(capture.targetTexture);
            UnityEngine.Object.DestroyImmediate(capture.gameObject);
        }

        private static void CreateDebriefScene()
        {
            const string path = Root + "/Scenes/Debrief.unity";
            var scene = EditorSceneManager.OpenScene(path);
            if (GameObject.Find("DebriefView") != null)
            {
                return;
            }

            var root = new GameObject("DebriefView");
            var document = root.AddComponent<UIDocument>();
            var panel = root.AddComponent<DebriefView>();
            var serialized = new SerializedObject(panel);
            serialized.FindProperty("tree").objectReferenceValue =
                AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                    Root + "/UI/Debrief/DebriefView.uxml"
                );
            serialized.FindProperty("styles").objectReferenceValue =
                AssetDatabase.LoadAssetAtPath<StyleSheet>(
                    Root + "/UI/Debrief/DebriefView.uss"
                );
            serialized.ApplyModifiedPropertiesWithoutUndo();
            document.visualTreeAsset =
                AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                    Root + "/UI/Debrief/DebriefView.uxml"
                );
            EditorSceneManager.SaveScene(scene, path);
        }
    }
}
