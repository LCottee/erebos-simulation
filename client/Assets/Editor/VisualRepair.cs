using System;
using System.Linq;
using HiddenAgenda.Presentation;
using Unity.Cinemachine;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

public static class VisualRepair
{
    private const string Root = "Assets/HiddenAgenda";
    private const int PreviewLayer = 31;

    public static void Apply()
    {
        ConfigurePipeline();
        ConfigureCrtPreview();
        ConfigureControlRoom();
        ConfigureDebrief();
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
    }

    private static void ConfigurePipeline()
    {
        const string rendererPath = Root + "/Config/UniversalRenderer.asset";
        const string pipelinePath = Root + "/Config/UniversalPipeline.asset";
        var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(rendererPath);
        if (renderer == null)
        {
            renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
            ResourceReloader.ReloadAllNullIn(renderer, UniversalRenderPipelineAsset.packagePath);
            AssetDatabase.CreateAsset(renderer, rendererPath);
        }

        var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(pipelinePath);
        if (pipeline == null)
        {
            pipeline = UniversalRenderPipelineAsset.Create(renderer);
            AssetDatabase.CreateAsset(pipeline, pipelinePath);
        }

        GraphicsSettings.defaultRenderPipeline = pipeline;
    }

    private static Material CreateMaterial(string path, Color color, Texture texture = null)
    {
        var material = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (material == null)
        {
            var shader = Shader.Find("Universal Render Pipeline/Unlit");
            if (shader == null)
            {
                throw new InvalidOperationException("URP Unlit shader not found.");
            }
            material = new Material(shader);
            AssetDatabase.CreateAsset(material, path);
        }
        material.SetColor("_BaseColor", color);
        if (texture != null)
        {
            material.SetTexture("_BaseMap", texture);
        }
        EditorUtility.SetDirty(material);
        return material;
    }

    private static void ConfigureCrtPreview()
    {
        var scene = EditorSceneManager.OpenScene(Root + "/Scenes/CrtFeedPreview.unity");
        var displayCamera = GameObject.Find("Camera").GetComponent<Camera>();
        displayCamera.cullingMask &= ~(1 << PreviewLayer);
        var screen = GameObject.Find("CRT Feed");
        screen.transform.localScale = new Vector3(5f, 3.75f, 1f);
        var texture = AssetDatabase.LoadAssetAtPath<RenderTexture>(
            Root + "/Presentation/CrtFeedPreview.renderTexture"
        );
        var source = new GameObject("Preview Feed Camera").AddComponent<Camera>();
        source.gameObject.layer = PreviewLayer;
        source.transform.position = new Vector3(100f, 0f, -5f);
        source.clearFlags = CameraClearFlags.SolidColor;
        source.backgroundColor = new Color(0.08f, 0.11f, 0.12f);
        source.cullingMask = 1 << PreviewLayer;
        source.targetTexture = texture;
        source.depth = -1;
        source.orthographic = true;
        source.orthographicSize = 2.4f;
        var light = CreateMaterial(
            Root + "/Presentation/PreviewLight.mat", new Color(0.78f, 0.84f, 0.81f)
        );
        var amber = CreateMaterial(
            Root + "/Presentation/PreviewAmber.mat", new Color(0.88f, 0.63f, 0.25f)
        );
        var blue = CreateMaterial(
            Root + "/Presentation/PreviewBlue.mat", new Color(0.24f, 0.34f, 0.45f)
        );
        var values = new[] { light, amber, blue };
        for (var index = 0; index < values.Length; index++)
        {
            var block = GameObject.CreatePrimitive(PrimitiveType.Cube);
            block.name = "Preview Test Pattern " + (index + 1);
            block.layer = PreviewLayer;
            block.transform.position = new Vector3(98.4f + 1.6f * index, 0f, 0f);
            block.transform.localScale = new Vector3(1.2f, 2.5f, 0.2f);
            block.GetComponent<Renderer>().sharedMaterial = values[index];
        }
        EditorSceneManager.SaveScene(scene);
    }

    private static void ConfigureControlRoom()
    {
        var scene = EditorSceneManager.OpenScene(Root + "/Scenes/ControlRoom.unity");
        var cameras = UnityEngine.Object.FindObjectsByType<Camera>(FindObjectsSortMode.None);
        var camera = cameras.Single(item => item.GetComponent<CinemachineBrain>() != null);
        foreach (var other in cameras.Where(item => item.CompareTag("MainCamera") && item != camera))
        {
            other.tag = "Untagged";
            other.enabled = false;
            var listener = other.GetComponent<AudioListener>();
            if (listener != null)
            {
                listener.enabled = false;
            }
        }
        camera.tag = "MainCamera";
        var terminal = GameObject.Find("Terminal");
        var screen = GameObject.CreatePrimitive(PrimitiveType.Quad);
        screen.name = "Terminal Screen";
        screen.transform.SetParent(terminal.transform, false);
        screen.transform.localPosition = new Vector3(0f, 0f, -0.51f);
        screen.transform.localScale = new Vector3(0.92f, 0.88f, 1f);
        var texture = AssetDatabase.LoadAssetAtPath<RenderTexture>(
            Root + "/UI/Terminal/TerminalScreen.renderTexture"
        );
        screen.GetComponent<Renderer>().sharedMaterial = CreateMaterial(
            Root + "/UI/Terminal/TerminalDisplay.mat", Color.white, texture
        );
        var panel = terminal.GetComponent<HiddenAgenda.UI.TerminalPanel>();
        var serialized = new SerializedObject(panel);
        serialized.FindProperty("pointerCamera").objectReferenceValue = camera;
        serialized.FindProperty("screenCollider").objectReferenceValue = screen.GetComponent<Collider>();
        serialized.ApplyModifiedPropertiesWithoutUndo();
        var body = AssetDatabase.LoadAssetAtPath<Material>(Root + "/Presentation/Void.mat");
        terminal.GetComponent<Renderer>().sharedMaterial = body;

        foreach (var name in new[] { "Monitor Wall", "Terminal", "Radio Desk", "Evidence Board", "Door" })
        {
            GameObject.Find(name + " Hotspot").GetComponent<Renderer>().enabled = false;
        }
        PositionShot("Terminal Shot", new Vector3(1.4f, 1.4f, -1.3f), terminal.transform.position);
        PositionShot("Monitor Wall Shot", new Vector3(0f, 2.2f, 0.8f), new Vector3(0f, 2.2f, 3.7f));
        PositionShot("Radio Desk Shot", new Vector3(-2.5f, 1.5f, -0.8f), new Vector3(-2.5f, 1.2f, 1.2f));
        PositionShot("Evidence Board Shot", new Vector3(1.2f, 1.9f, 2.2f), new Vector3(3.1f, 1.9f, 2.2f));
        PositionShot("Door Shot", new Vector3(-1.9f, 1.8f, 3.3f), new Vector3(-3.7f, 1.8f, 3.3f));
        EditorSceneManager.SaveScene(scene);
    }

    private static void PositionShot(string name, Vector3 position, Vector3 target)
    {
        var shot = GameObject.Find(name).transform;
        shot.position = position;
        shot.LookAt(target);
    }

    private static void ConfigureDebrief()
    {
        var scene = EditorSceneManager.OpenScene(Root + "/Scenes/Debrief.unity");
        const string path = Root + "/UI/Debrief/DebriefPanelSettings.asset";
        var settings = AssetDatabase.LoadAssetAtPath<PanelSettings>(path);
        if (settings == null)
        {
            var terminalSettings = AssetDatabase.LoadAssetAtPath<PanelSettings>(
                Root + "/UI/Terminal/TerminalPanelSettings.asset"
            );
            settings = UnityEngine.Object.Instantiate(terminalSettings);
            settings.targetTexture = null;
            AssetDatabase.CreateAsset(settings, path);
        }
        GameObject.Find("DebriefView").GetComponent<UIDocument>().panelSettings = settings;
        EditorSceneManager.SaveScene(scene);
    }
}
