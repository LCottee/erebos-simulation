using System;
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
                    text = section.Title,
                    enabledSelf = section.Ready
                };
                list.Add(button);
            }
        }

        private void DrawSection(DebriefSection section)
        {
            var report = root.Q<ScrollView>("report");
            report.Clear();
            foreach (var block in section.Blocks)
            {
                report.Add(new Label(block.Title) { name = "block-title" });
                report.Add(new Label(block.Prose) { name = "block-prose" });
                foreach (var timeline in block.Timeline)
                {
                    report.Add(new Label(
                        $"{TimeFormat.Hhmm((int)timeline.T)}  {timeline.Text}"
                    ) { name = "timeline" });
                }
            }
        }

        private void ExportShareCard()
        {
            foreach (var section in model.Sections.Values)
            {
                if (section.Share != null)
                {
                    ShareCardExporter.Export(section.Share, runId, seed);
                    return;
                }
            }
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
