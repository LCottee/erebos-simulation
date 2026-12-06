using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using HiddenAgenda.Presentation;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.TestTools;
using UnityEngine.UIElements;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class VisualPreviewTests
    {
        private const string Scenes = "Assets/HiddenAgenda/Scenes/";

        [UnityTest]
        public IEnumerator CrtPreviewRendersAndRespondsToIntensity()
        {
            EditorSceneManager.OpenScene(Scenes + "CrtFeedPreview.unity");
            yield return new EnterPlayMode();
            yield return new WaitForSeconds(1f);

            var feed = GameObject.Find("CRT Feed").GetComponent<CrtFeedMaterial>();
            var camera = GameObject.Find("Camera").GetComponent<Camera>();
            feed.Intensity = 0f;
            yield return null;
            var plain = Capture(camera, "crt-plain.png");
            feed.Intensity = 1f;
            yield return null;
            var effects = Capture(camera, "crt-effects.png");

            Assert.That(plain.Max(pixel => pixel.r + pixel.g + pixel.b), Is.GreaterThan(0.5f));
            Assert.That(
                plain.Zip(effects, (a, b) => Mathf.Abs(a.r - b.r)).Average(),
                Is.GreaterThan(0.005f)
            );
            yield return new ExitPlayMode();
        }

        [UnityTest]
        public IEnumerator TerminalAndDebriefShowTheirPreviewState()
        {
            EditorSceneManager.OpenScene(Scenes + "ControlRoom.unity");
            yield return new EnterPlayMode();
            yield return new WaitForSeconds(1f);

            var controller = UnityEngine.Object.FindAnyObjectByType<ControlRoomController>();
            var targets = (List<LookTarget>)typeof(ControlRoomController)
                .GetField("targets", BindingFlags.Instance | BindingFlags.NonPublic)
                .GetValue(controller);
            var terminalTarget = targets
                .Single(target => target.TargetName == "Terminal");
            controller.Activate(terminalTarget);
            yield return new WaitForSeconds(2f);

            var camera = Camera.main;
            var screen = GameObject.Find("Terminal Screen");
            var screenCollider = screen.GetComponent<MeshCollider>();
            var ray = camera.ScreenPointToRay(camera.WorldToScreenPoint(screen.transform.position));
            Assert.That(screenCollider.Raycast(ray, out var hit, 100f), Is.True);
            Assert.That(hit.textureCoord.x, Is.EqualTo(0.5f).Within(0.05f));
            Assert.That(hit.textureCoord.y, Is.EqualTo(0.5f).Within(0.05f));
            var document = GameObject.Find("Terminal").GetComponent<UIDocument>();
            Assert.That(document.rootVisualElement.Q<Label>("clock").text, Is.Not.Empty);
            Assert.That(document.rootVisualElement.Q("launcher").childCount, Is.GreaterThan(0));
            var pixels = Capture(camera, "terminal.png");
            Assert.That(pixels.Max(pixel => pixel.r + pixel.g + pixel.b), Is.GreaterThan(0.3f));
            yield return new ExitPlayMode();

            EditorSceneManager.OpenScene(Scenes + "Debrief.unity");
            yield return new EnterPlayMode();
            yield return null;
            var debrief = GameObject.Find("DebriefView").GetComponent<UIDocument>();
            Assert.That(debrief.panelSettings, Is.Not.Null);
            Assert.That(debrief.panelSettings.targetTexture, Is.Null);
            Assert.That(debrief.rootVisualElement.Q<Label>("headline").text, Is.EqualTo("NO DEBRIEF LOADED"));
            Assert.That(debrief.rootVisualElement.Q<Button>("share").enabledSelf, Is.False);
            yield return new ExitPlayMode();
        }

        private static Color[] Capture(Camera camera, string name)
        {
            var target = new RenderTexture(640, 480, 24);
            var previous = camera.targetTexture;
            camera.targetTexture = target;
            camera.Render();
            var active = RenderTexture.active;
            RenderTexture.active = target;
            var image = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
            image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
            image.Apply();
            var pixels = image.GetPixels();
            var output = Environment.GetEnvironmentVariable("HA_VISUAL_TEST_OUTPUT");
            if (!string.IsNullOrEmpty(output))
            {
                File.WriteAllBytes(Path.Combine(output, name), image.EncodeToPNG());
            }
            camera.targetTexture = previous;
            RenderTexture.active = active;
            UnityEngine.Object.Destroy(image);
            UnityEngine.Object.Destroy(target);
            return pixels;
        }
    }
}
