using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using HA.Core.Generated;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;
using HiddenAgenda.Net;

namespace HiddenAgenda.Dev
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class GodView : MonoBehaviour
    {
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private VisualTreeAsset tree;
        [SerializeField] private StyleSheet styles;

        private enum Tab
        {
            Truth,
            Actors,
            Llm
        }

        private DevClient client;
        private string runId;
        private Tab tab;
        private bool open;
        private VisualElement root;
        private CancellationTokenSource lifetime;

        public void Connect(Uri baseUrl, string token, string id)
        {
            client = new DevClient(baseUrl, token);
            runId = id;
            lifetime = new CancellationTokenSource();
        }

        private void Awake()
        {
            var document = GetComponent<UIDocument>();
            if (tree != null)
            {
                document.visualTreeAsset = tree;
            }
            root = document.rootVisualElement;
            if (styles != null)
            {
                root.styleSheets.Add(styles);
            }
            if (tree == null)
            {
                BuildFallback(root);
            }
            root.style.display = DisplayStyle.None;
            root.Q<Button>("truth-tab").clicked += () => Select(Tab.Truth);
            root.Q<Button>("actors-tab").clicked += () => Select(Tab.Actors);
            root.Q<Button>("llm-tab").clicked += () => Select(Tab.Llm);
            root.Q<Button>("refresh").clicked += () => _ = Refresh();
        }

        private static void BuildFallback(VisualElement parent)
        {
            parent.style.position = Position.Absolute;
            parent.style.left = 20f;
            parent.style.right = 20f;
            parent.style.top = 20f;
            parent.style.bottom = 20f;
            parent.style.backgroundColor = new Color(0.027f, 0.031f, 0.039f, 0.96f);
            parent.style.paddingLeft = 16f;
            parent.style.paddingRight = 16f;
            parent.style.paddingTop = 16f;
            parent.style.paddingBottom = 16f;
            parent.Add(new Label("EREBUS // GOD VIEW [DEV]"));
            var buttons = new VisualElement
            {
                style =
                {
                    flexDirection = FlexDirection.Row
                }
            };
            buttons.Add(new Button { name = "truth-tab", text = "TRUTH" });
            buttons.Add(new Button { name = "actors-tab", text = "ACTORS" });
            buttons.Add(new Button { name = "llm-tab", text = "LLM" });
            buttons.Add(new Button { name = "refresh", text = "REFRESH" });
            parent.Add(buttons);
            parent.Add(new ScrollView
            {
                name = "content",
                style =
                {
                    flexGrow = 1
                }
            });
        }

        private void Update()
        {
            if (Keyboard.current?.f12Key.wasPressedThisFrame == true)
            {
                open = !open;
                root.style.display = open ? DisplayStyle.Flex : DisplayStyle.None;
            }
        }

        private void Select(Tab value)
        {
            tab = value;
            _ = Refresh();
        }

        private async System.Threading.Tasks.Task Refresh()
        {
            if (client == null || !open)
            {
                return;
            }

            var content = root.Q<ScrollView>("content");
            content.Clear();
            switch (tab)
            {
                case Tab.Truth:
                    DrawJson(
                        await client.Truth(runId, lifetime.Token),
                        content
                    );
                    break;
                case Tab.Actors:
                    var actors = await client.Actors(
                        runId,
                        (storeHost?.Store ?? GameSession.Current.Store)
                            .View.Dossiers.Select(
                            dossier => dossier.ActorId
                        ),
                        lifetime.Token
                    );
                    foreach (var actor in actors)
                    {
                        content.Add(new Label(actor.ToString()));
                    }
                    break;
                case Tab.Llm:
                    DrawJson(
                        await client.Llm(runId, lifetime.Token),
                        content
                    );
                    break;
            }
        }

        private static void DrawJson(JToken token, VisualElement content)
        {
            content.Add(new Label(token.ToString()));
        }

        private void OnDestroy()
        {
            lifetime?.Cancel();
            lifetime?.Dispose();
        }
    }
}
