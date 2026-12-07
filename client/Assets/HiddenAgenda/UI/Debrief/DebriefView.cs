using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.UIElements;
using HiddenAgenda.Net;

namespace HiddenAgenda.UI
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class DebriefView : MonoBehaviour
    {
        [SerializeField] private VisualTreeAsset tree;
        [SerializeField] private StyleSheet styles;

        private readonly DebriefModel model = new();
        private BackendClient client;
        private CancellationTokenSource lifetime;
        private VisualElement root;
        private string runId;
        private long seed;
        private Id? selectedSection;

        public async void Open(
            BackendClient backend,
            string id,
            CancellationToken cancellationToken
        )
        {
            try
            {
                client = backend;
                runId = id;
                lifetime = CancellationTokenSource.CreateLinkedTokenSource(
                    cancellationToken
                );
                seed = (await client.GetRun(runId, lifetime.Token)).Seed;
                var manifest = await client.GetDebriefManifest(runId, lifetime.Token);
                model.SetManifest(manifest);
                DrawManifest();
                foreach (var section in manifest.Sections)
                {
                    if (section.Ready)
                    {
                        await LoadSection(section.Id);
                    }
                }
                SelectFirstReadySection();
            }
            catch (BackendError error)
            {
                root.Q<Label>("headline").text = error.Message.ToUpperInvariant();
            }
            catch (OperationCanceledException)
            {
            }
        }

        public void Observe(object payload)
        {
            if (payload is DebriefSectionReadyPayload ready &&
                Enum.TryParse<Id>(ready.SectionId, true, out var id))
            {
                _ = LoadSection(id);
            }
        }

        private void Awake()
        {
            var document = GetComponent<UIDocument>();
            document.visualTreeAsset = tree;
            root = document.rootVisualElement;
            root.styleSheets.Add(styles);
            root.Q<Button>("share").clicked += ExportShareCard;
            root.Q<Button>("share").SetEnabled(false);
        }

        private void Start()
        {
            var session = GameSession.Current;
            if (session == null || !session.IsLive || session.Client == null)
            {
                return;
            }

            session.EnvelopeReceived += Observe;
            Open(session.Client, session.RunId, CancellationToken.None);
        }

        private async System.Threading.Tasks.Task LoadSection(Id id)
        {
            var section = await client.GetDebriefSection(
                runId,
                id.ToString().ToLowerInvariant(),
                lifetime.Token
            );
            model.Add(section);
            selectedSection = section.Id;
            DrawSection(section);
            if (section.Share != null)
            {
                root.Q<Button>("share").SetEnabled(true);
            }
        }

        private void DrawManifest()
        {
            root.Q<Label>("headline").text = model.Headline;
            var list = root.Q<VisualElement>("sections");
            list.Clear();
            foreach (var section in model.Manifest)
            {
                var button = new Button(() => _ = LoadSection(section.Id))
                {
                    text = section.Ready
                        ? section.Title
                        : $"{section.Title}\nDECLASSIFYING...",
                    enabledSelf = section.Ready
                };
                button.name = $"section-{section.Id.ToString().ToLowerInvariant()}";
                list.Add(button);
            }
        }

        private void DrawSection(DebriefSection section)
        {
            var report = root.Q<ScrollView>("report");
            report.Clear();
            report.Add(new Label(section.Title)
            {
                name = "report-title"
            });
            foreach (var block in section.Blocks)
            {
                var panel = new VisualElement();
                panel.AddToClassList("debrief-block");
                var title = new Label(block.Title);
                title.AddToClassList("block-title");
                panel.Add(title);
                var prose = new Label(block.Prose);
                prose.AddToClassList("block-prose");
                panel.Add(prose);
                if (block.PortraitIds != null && block.PortraitIds.Count > 0)
                {
                    var portraits = new VisualElement();
                    portraits.AddToClassList("portrait-row");
                    foreach (var actorId in block.PortraitIds)
                    {
                        var badge = new Label(actorId);
                        badge.AddToClassList("portrait-badge");
                        portraits.Add(badge);
                    }
                    panel.Add(portraits);
                }
                foreach (var timeline in block.Timeline)
                {
                    var line = new Label(
                        $"{TimeFormat.Hhmm((int)timeline.T)}  {timeline.Text}"
                    );
                    line.AddToClassList("timeline");
                    panel.Add(line);
                }
                foreach (var mark in block.OutcomeMarks)
                {
                    var outcome = new Label(
                        $"{mark.Status.ToString().ToUpperInvariant()} // {mark.Text}"
                    );
                    outcome.AddToClassList("outcome");
                    outcome.AddToClassList(
                        mark.Status == OutcomeMarkStatus.Succeeded
                            ? "outcome-success"
                            : "outcome-failed"
                    );
                    panel.Add(outcome);
                }
                panel.style.opacity = 0f;
                report.Add(panel);
                panel.schedule.Execute(() => panel.style.opacity = 1f).ExecuteLater(80);
            }
            HighlightSectionButton(section.Id);
        }

        private void ExportShareCard()
        {
            foreach (var section in model.Sections.Values)
            {
                if (section.Share != null)
                {
                    var path = ShareCardExporter.Export(
                        section.Share,
                        runId,
                        seed
                    );
                    root.Q<Label>("headline").text =
                        $"SHARE CARD WRITTEN // {path}";
                    return;
                }
            }
        }

        private void SelectFirstReadySection()
        {
            var ready = model.Manifest.FirstOrDefault(section => section.Ready);
            if (ready != null)
            {
                _ = LoadSection(ready.Id);
            }
        }

        private void HighlightSectionButton(Id id)
        {
            var value = id.ToString().ToLowerInvariant();
            foreach (var button in root.Q<VisualElement>("sections").Children())
            {
                button.EnableInClassList(
                    "active-section",
                    button.name == $"section-{value}"
                );
            }
            selectedSection = id;
        }

        private void OnDestroy()
        {
            if (GameSession.Current != null)
            {
                GameSession.Current.EnvelopeReceived -= Observe;
            }
            lifetime?.Cancel();
            lifetime?.Dispose();
        }
    }
}
