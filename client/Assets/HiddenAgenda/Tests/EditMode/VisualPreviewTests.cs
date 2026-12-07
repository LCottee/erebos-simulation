using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using HA.Core.Generated;
using HiddenAgenda.Net;
using HiddenAgenda.Presentation;
using HiddenAgenda.UI;
using NUnit.Framework;
using Unity.Cinemachine;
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
            Assert.That(
                feed.GetComponent<Renderer>().sharedMaterial.passCount,
                Is.EqualTo(1)
            );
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
            feed.Intensity = 1f;
            feed.TriggerTracking();
            Assert.That(feed.Tracking, Is.GreaterThan(0.9f));
            feed.Intensity = 0.1f;
            yield return new WaitForSeconds(0.1f);
            Assert.That(feed.Tracking, Is.LessThan(1f));
            feed.Intensity = 0.1f;
            yield return null;
            var block = new MaterialPropertyBlock();
            feed.GetComponent<Renderer>().GetPropertyBlock(block);
            Assert.That(block.GetFloat(Shader.PropertyToID("_TrackingRoll")), Is.EqualTo(0f));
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
            Camera.main.GetComponent<CinemachineBrain>().DefaultBlend =
                new CinemachineBlendDefinition(CinemachineBlendDefinition.Styles.Cut, 0f);
            controller.Activate(terminalTarget);
            yield return null;
            yield return null;

            var camera = Camera.main;
            var screen = GameObject.Find("Terminal Screen");
            var pixels = Capture(camera, "terminal.png");
            var viewport = camera.WorldToViewportPoint(screen.transform.position);
            Assert.That(viewport.z, Is.GreaterThan(0f));
            Assert.That(viewport.x, Is.InRange(0.1f, 0.9f));
            Assert.That(viewport.y, Is.InRange(0.1f, 0.9f));
            var screenCollider = screen.GetComponent<MeshCollider>();
            var ray = camera.ScreenPointToRay(camera.WorldToScreenPoint(screen.transform.position));
            Assert.That(screenCollider.Raycast(ray, out var hit, 100f), Is.True);
            Assert.That(Physics.Raycast(ray, out var closest, 100f), Is.True);
            Assert.That(closest.collider, Is.EqualTo(screenCollider));
            Assert.That(hit.textureCoord.x, Is.EqualTo(0.5f).Within(0.05f));
            Assert.That(hit.textureCoord.y, Is.EqualTo(0.5f).Within(0.05f));
            var document = GameObject.Find("Terminal").GetComponent<UIDocument>();
            Assert.That(document.rootVisualElement.Q<Label>("clock").text, Is.Not.Empty);
            Assert.That(document.rootVisualElement.Q("launcher").childCount, Is.GreaterThan(0));
            var launcher = document.rootVisualElement.Q<ScrollView>("launcher");
            launcher.style.height = 160f;
            launcher.style.alignSelf = Align.FlexStart;
            yield return null;
            yield return null;
            Assert.That(launcher.verticalScroller.highValue, Is.GreaterThan(0f),
                $"root={document.rootVisualElement.layout}, launcher={launcher.layout}, " +
                $"viewport={launcher.contentViewport.layout}, content={launcher.contentContainer.layout}");
            launcher.scrollOffset = new Vector2(0f, launcher.verticalScroller.highValue);
            yield return null;
            var statements = launcher.Query<Button>().ToList()
                .Single(button => button.text == "STATEMENTS");
            Assert.That(statements.worldBound.yMax, Is.LessThanOrEqualTo(
                launcher.contentViewport.worldBound.yMax + 1f
            ));
            launcher.scrollOffset = Vector2.zero;
            launcher.style.height = StyleKeyword.Null;
            launcher.style.alignSelf = StyleKeyword.Null;
            yield return null;
            var sigint = launcher.Query<Button>().ToList()
                .Single(button => button.text == "SIGINT");
            Assert.That(sigint.resolvedStyle.display, Is.EqualTo(DisplayStyle.None));
            var evidence = launcher.Query<Button>().ToList()
                .Single(button => button.text == "EVIDENCE");
            typeof(Clickable).GetMethod("Invoke", BindingFlags.Instance | BindingFlags.NonPublic)
                .Invoke(evidence.clickable, new object[] { null });
            yield return null;
            var evidenceText = document.rootVisualElement.Q<VisualElement>("app-area")
                .Query<Label>().ToList()
                .Select(label => label.text)
                .ToArray();
            Assert.That(evidenceText, Has.Some.EqualTo("Brandt's keycard: Felix Brandt"));
            Assert.That(evidenceText.Any(text => text.Contains("char:")), Is.False);
            Assert.That(pixels.Max(pixel => pixel.r + pixel.g + pixel.b), Is.GreaterThan(0.3f));
            var personnel = document.rootVisualElement.Query<Button>()
                .ToList().Single(button => button.text == "PERSONNEL");
            var point = personnel.worldBound.center;
            var size = document.rootVisualElement.layout.size;
            var uv = new Vector2(point.x / size.x, 1f - point.y / size.y);
            var world = screen.transform.TransformPoint(new Vector3(uv.x - 0.5f, uv.y - 0.5f, 0f));
            var position = (Vector2)camera.WorldToScreenPoint(world);
            var panelPosition = RuntimePanelUtils.ScreenToPanel(
                document.rootVisualElement.panel,
                new Vector2(position.x, Screen.height - position.y)
            );
            Assert.That(panelPosition.x, Is.EqualTo(point.x).Within(2f));
            Assert.That(panelPosition.y, Is.EqualTo(point.y).Within(2f));
            var doorTarget = targets.Single(target => target.TargetName == "Door");
            controller.Activate(doorTarget);
            yield return null;
            yield return null;
            var doorPixels = Capture(camera, "control-room-door.png");
            var doorViewport = camera.WorldToViewportPoint(
                GameObject.Find("Door").transform.position
            );
            Assert.That(doorViewport.x, Is.InRange(0.1f, 0.9f));
            Assert.That(doorViewport.y, Is.InRange(0.1f, 0.9f));
            Assert.That(doorPixels.Average(pixel => pixel.g), Is.GreaterThan(0.04f));
            controller.ReturnToSeat();
            Assert.That(terminalTarget.Hotspot.enabled, Is.True);
            yield return new ExitPlayMode();

            EditorSceneManager.OpenScene(Scenes + "Debrief.unity");
            yield return new EnterPlayMode();
            yield return null;
            var debrief = GameObject.Find("DebriefView").GetComponent<UIDocument>();
            Assert.That(debrief.panelSettings, Is.Not.Null);
            Assert.That(debrief.panelSettings.targetTexture, Is.Null);
            Assert.That(debrief.rootVisualElement.Q<Label>("headline").text, Is.EqualTo("NO DEBRIEF LOADED"));
            Assert.That(debrief.rootVisualElement.Q<Button>("share").enabledSelf, Is.False);
            var debriefView = GameObject.Find("DebriefView").GetComponent<DebriefView>();
            typeof(DebriefView).GetMethod(
                "DrawSection",
                BindingFlags.Instance | BindingFlags.NonPublic
            ).Invoke(debriefView, new object[]
            {
                new DebriefSection
                {
                    Id = Id.Outcome,
                    Title = "Station Outcome",
                    Blocks = new List<DebriefBlock>
                    {
                        new()
                        {
                            Title = "Relief",
                            Prose = "The aircraft landed.",
                            PortraitIds = new List<string> { "char:player" },
                            Timeline = new List<TimelineEntry>
                            {
                                new() { T = 1080, Text = "Relief aircraft landed." }
                            },
                            OutcomeMarks = new List<OutcomeMark>
                            {
                                new()
                                {
                                    Status = OutcomeMarkStatus.Succeeded,
                                    Text = "The player boarded."
                                }
                            }
                        }
                    }
                }
            });
            Assert.That(
                debrief.rootVisualElement.Query<Label>()
                    .ToList().Any(label => label.text.Contains("Relief aircraft")),
                Is.True
            );
            Assert.That(
                debrief.rootVisualElement.Q(className: "portrait-badge"),
                Is.Not.Null
            );
            Assert.That(
                debrief.rootVisualElement.Q(className: "outcome-success"),
                Is.Not.Null
            );
            yield return new ExitPlayMode();
        }

        [UnityTest]
        public IEnumerator FeedPoolShowsOnlyWatchedOnlineAvailableStages()
        {
            EditorSceneManager.OpenScene(Scenes + "ControlRoom.unity");
            yield return new EnterPlayMode();
            yield return new WaitForSeconds(1f);
            var store = GameObject.Find("Store Host").GetComponent<StoreHost>().Store;
            var fixturePath = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/player_view_start.json")
            );
            var view = EnvelopeReader.Deserialize<PlayerView>(File.ReadAllText(fixturePath));
            Assert.That(view, Is.Not.Null);
            Assert.That(view.Feeds, Is.Not.Null);
            Assert.That(view.Feeds.All(feed => feed.Label != null), Is.True, "Feed labels should be present.");
            var mess = view.Feeds[1];
            var lab = view.Feeds[3];
            var missing = view.Feeds[0];
            var offline = view.Feeds[4];
            Assert.That(mess.Label, Does.Contain("MESS"));
            Assert.That(lab.Label, Does.Contain("LAB B"));
            Assert.That(offline.Online, Is.False);
            mess.Watching = true;
            lab.Watching = true;
            missing.Watching = true;
            offline.Watching = true;
            store.Reset(view);
            yield return null;

            var messMonitor = GameObject.Find($"Feed {view.Feeds.IndexOf(mess) + 1:00}")
                .GetComponent<CrtFeedMaterial>();
            var labMonitor = GameObject.Find($"Feed {view.Feeds.IndexOf(lab) + 1:00}")
                .GetComponent<CrtFeedMaterial>();
            var missingMonitor = GameObject.Find($"Feed {view.Feeds.IndexOf(missing) + 1:00}")
                .GetComponent<CrtFeedMaterial>();
            var offlineMonitor = GameObject.Find($"Feed {view.Feeds.IndexOf(offline) + 1:00}")
                .GetComponent<CrtFeedMaterial>();
            Assert.That(messMonitor.FeedTexture, Is.Not.Null);
            Assert.That(labMonitor.FeedTexture, Is.Not.Null.And.Not.SameAs(messMonitor.FeedTexture));
            Assert.That(missingMonitor.FeedTexture, Is.Null);
            Assert.That(offlineMonitor.FeedTexture, Is.Null);
            var selectedMonitor = GameObject.Find("Selected Feed")
                .GetComponent<CrtFeedMaterial>();
            Assert.That(selectedMonitor.FeedTexture, Is.Not.Null);
            Assert.That(messMonitor.GetComponentInChildren<TextMesh>().text,
                Does.Contain("CAM-02 MESS"));
            var camera = GameObject.Find("Feed Camera 1").GetComponent<Camera>();
            var stageCamera = GameObject.Find("Mess Camera").GetComponent<Camera>();
            Assert.That(camera.enabled, Is.True);
            Assert.That(camera.transform.position, Is.EqualTo(stageCamera.transform.position));
            var pixels = Capture(camera, "watched-mess.png");
            Assert.That(pixels.Max(pixel => pixel.r + pixel.g + pixel.b), Is.GreaterThan(0.3f));
            Assert.That(pixels.Count(pixel => pixel.r > 0.9f && pixel.g < 0.1f && pixel.b > 0.9f),
                Is.LessThan(pixels.Length / 100));
            var labCamera = GameObject.Find("Feed Camera 2").GetComponent<Camera>();
            var labPixels = Capture(labCamera, "watched-lab.png");
            Assert.That(labPixels.Count(pixel => pixel.r > 0.9f && pixel.g < 0.1f && pixel.b > 0.9f),
                Is.LessThan(labPixels.Length / 100));

            mess.Watching = false;
            lab.Online = false;
            store.Reset(view);
            yield return null;
            Assert.That(messMonitor.FeedTexture, Is.Null);
            Assert.That(labMonitor.FeedTexture, Is.Null);
            Assert.That(camera.enabled, Is.False);
            Assert.That(selectedMonitor.FeedTexture, Is.Null);
            yield return new ExitPlayMode();
        }

        [UnityTest]
        public IEnumerator FixturePlaybackOpensConversationAndTimeLapse()
        {
            EditorSceneManager.OpenScene(Scenes + "ControlRoom.unity");
            yield return new EnterPlayMode();
            var conversation = GameObject.Find("Conversation Overlay")
                .GetComponent<UIDocument>();
            var store = GameObject.Find("Store Host").GetComponent<StoreHost>().Store;
            GameObject.Find("Store Host").GetComponent<FixturePlayback>().Replay();
            var deadline = Time.realtimeSinceStartup + 8f;
            while (store.View?.Conversation == null &&
                   Time.realtimeSinceStartup < deadline)
            {
                yield return null;
            }
            yield return null;
            Assert.That(store.View.Conversation, Is.Not.Null);
            Assert.That(
                conversation.rootVisualElement.resolvedStyle.display,
                Is.EqualTo(DisplayStyle.Flex)
            );
            Assert.That(
                conversation.rootVisualElement.Q<Label>("partner").text,
                Is.Not.Empty
            );
            Assert.That(
                conversation.rootVisualElement
                    .Q<VisualElement>("portrait")
                    .style.backgroundImage.value.sprite,
                Is.Not.Null
            );
            var timeLapse = GameObject.Find("Live Time Lapse")
                .GetComponent<TimeLapseController>();
            var lines = (List<LogLine>)typeof(TimeLapseController)
                .GetField("visibleLines", BindingFlags.Instance | BindingFlags.NonPublic)
                .GetValue(timeLapse);
            deadline = Time.realtimeSinceStartup + 12f;
            while (lines.Count == 0 && Time.realtimeSinceStartup < deadline)
            {
                yield return null;
            }
            Assert.That(lines, Is.Not.Empty);
            yield return new ExitPlayMode();
        }

        [UnityTest]
        public IEnumerator LabShotsFrameTheirSubjects()
        {
            EditorSceneManager.OpenScene(Scenes + "LabB.unity");
            yield return new EnterPlayMode();
            yield return null;
            var camera = Camera.main;
            camera.GetComponent<CinemachineBrain>().DefaultBlend =
                new CinemachineBlendDefinition(CinemachineBlendDefinition.Styles.Cut, 0f);
            var controller = UnityEngine.Object.FindAnyObjectByType<LocationSceneController>();
            var select = typeof(LocationSceneController).GetMethod(
                "Select", BindingFlags.Instance | BindingFlags.NonPublic
            );
            var subjects = new[] { "Lab Bench", "Lab Bench", "Sample Freezer" };
            for (var index = 0; index < subjects.Length; index++)
            {
                select.Invoke(controller, new object[] { index });
                yield return null;
                yield return null;
                var viewport = camera.WorldToViewportPoint(GameObject.Find(subjects[index]).transform.position);
                Assert.That(viewport.z, Is.GreaterThan(0f));
                Assert.That(viewport.x, Is.InRange(0.1f, 0.9f));
                Assert.That(viewport.y, Is.InRange(0.1f, 0.9f));
                Capture(camera, $"lab-{index + 1}.png");
            }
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
