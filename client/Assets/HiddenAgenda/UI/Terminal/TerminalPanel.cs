using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;
using HiddenAgenda.Net;

namespace HiddenAgenda.UI
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class TerminalPanel : MonoBehaviour
    {
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private Camera pointerCamera;
        [SerializeField] private Collider screenCollider;
        [SerializeField] private RenderTexture targetTexture;
        [SerializeField] private PanelSettings panelSettings;
        [SerializeField] private VisualTreeAsset shell;
        [SerializeField] private StyleSheet styles;
        [SerializeField] private VisualTreeAsset appTree;

        private UIDocument document;
        private VisualElement appArea;
        private Button sigintButton;
        private readonly List<TerminalApp> apps = new();

        public void Configure(
            StoreHost host,
            Camera sourceCamera,
            Collider screen,
            RenderTexture texture,
            PanelSettings panel,
            VisualTreeAsset shellAsset,
            StyleSheet style,
            VisualTreeAsset appAsset
        )
        {
            storeHost = host;
            pointerCamera = sourceCamera;
            screenCollider = screen;
            targetTexture = texture;
            panelSettings = panel;
            shell = shellAsset;
            styles = style;
            appTree = appAsset;
        }

        private void Awake()
        {
            document = GetComponent<UIDocument>();
        }

        private void Start()
        {
            panelSettings.targetTexture = targetTexture;
            panelSettings.SetScreenToPanelSpaceFunction(ToPanelSpace);
            document.panelSettings = panelSettings;
            document.visualTreeAsset = shell;
            var root = document.rootVisualElement;
            root.styleSheets.Add(styles);
            appArea = root.Q<VisualElement>("app-area");
            BuildApps(root.Q<VisualElement>("launcher"));
            storeHost.Store.Changed += OnViewChanged;
            OnViewChanged(ViewSlice.Clock);
            OnViewChanged(ViewSlice.Me);
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (slice == ViewSlice.Clock && storeHost.Store.View != null)
            {
                document.rootVisualElement.Q<Label>("clock").text =
                    TimeFormat.Hhmm((int)storeHost.Store.View.Clock.T);
            }

            if (slice == ViewSlice.SignalLog && sigintButton != null)
            {
                sigintButton.style.display =
                    storeHost.Store.View?.SignalLog?.Count > 0
                        ? DisplayStyle.Flex
                        : DisplayStyle.None;
            }
            if (slice == ViewSlice.Me && storeHost.Store.View?.Me != null)
            {
                document.rootVisualElement.Q<Label>("location").text =
                    $"LOC // {storeHost.Store.View.Me.Location}";
            }
        }

        private Vector2 ToPanelSpace(Vector2 screenPosition)
        {
            var ray = pointerCamera.ScreenPointToRay(
                new Vector2(screenPosition.x, Screen.height - screenPosition.y)
            );
            if (!screenCollider.Raycast(ray, out var hit, float.MaxValue))
            {
                return new Vector2(-1, -1);
            }

            return new Vector2(
                hit.textureCoord.x * targetTexture.width,
                (1f - hit.textureCoord.y) * targetTexture.height
            );
        }

        private void BuildApps(VisualElement launcher)
        {
            apps.Add(new CamnetApp(storeHost.Store, appTree));
            apps.Add(new AccessApp(storeHost.Store, appTree));
            apps.Add(new PersonnelApp(storeHost.Store, appTree));
            apps.Add(new CommsApp(storeHost.Store, appTree));
            apps.Add(new SigintApp(storeHost.Store, appTree));
            apps.Add(new NotesApp(storeHost.Store, appTree));
            apps.Add(new EvidenceApp(storeHost.Store, appTree));
            apps.Add(new StatementsApp(storeHost.Store, appTree));
            apps.Add(new JournalApp(storeHost.Store, appTree));
            foreach (var app in apps)
            {
                app.SetInvoker(
                    UnityEngine.Object.FindAnyObjectByType<AffordanceInvoker>()
                );
                var button = new Button(() => Open(app)) { text = app.Name };
                if (app is SigintApp)
                {
                    sigintButton = button;
                    sigintButton.style.display =
                        storeHost.Store.View?.SignalLog?.Count > 0
                            ? DisplayStyle.Flex
                            : DisplayStyle.None;
                }
                launcher.Add(button);
            }

            Open(apps[0]);
        }

        private void Open(TerminalApp app)
        {
            appArea.Clear();
            var tree = app.Build();
            tree.Q<Label>("title").text = app.Name;
            appArea.Add(tree);
        }

        private void OnDestroy()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
            }

            foreach (var app in apps)
            {
                app.Dispose();
            }
        }
    }
}
