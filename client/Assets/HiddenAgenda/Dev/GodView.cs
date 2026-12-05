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
            document.visualTreeAsset = tree;
            root = document.rootVisualElement;
            root.styleSheets.Add(styles);
            root.style.display = DisplayStyle.None;
            root.Q<Button>("truth-tab").clicked += () => Select(Tab.Truth);
            root.Q<Button>("actors-tab").clicked += () => Select(Tab.Actors);
            root.Q<Button>("llm-tab").clicked += () => Select(Tab.Llm);
            root.Q<Button>("refresh").clicked += () => _ = Refresh();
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
                        storeHost.Store.View.Dossiers.Select(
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
