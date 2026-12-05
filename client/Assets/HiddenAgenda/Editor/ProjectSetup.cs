using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using HiddenAgenda.Presentation;
using HiddenAgenda.Net;
using Unity.Cinemachine;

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
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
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
    }
}
