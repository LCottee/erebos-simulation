using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace HiddenAgenda.Editor
{
    public static class ProjectSetup
    {
        private const string Root = "Assets/HiddenAgenda";

        public static void CreateProjectAssets()
        {
            CreateConfig();
            CreateScenes();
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
    }
}
