using System;
using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.UIElements;
using UnityEngine.InputSystem;
using HiddenAgenda.Net;

namespace HiddenAgenda.UI
{
    public sealed class AffordanceInvoker : MonoBehaviour
    {
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private UIDocument document;

        private VisualElement pickerRoot;
        private BackendClient client;
        private string runId;
        private ParamPicker picker;
        private VisualElement menu;
        private Label status;
        private bool submitting;

        public event Action<string> Failed;

        public void Configure(StoreHost host, UIDocument uiDocument)
        {
            storeHost = host;
            document = uiDocument;
        }

        public void AutoConnect()
        {
            if (GameSession.Current?.Client == null)
            {
                return;
            }

            if (document == null)
            {
                document = GetComponent<UIDocument>();
                if (document == null)
                {
                    document = gameObject.AddComponent<UIDocument>();
                }
                document.panelSettings = ScriptableObject.CreateInstance<PanelSettings>();
            }
            pickerRoot = new VisualElement();
            pickerRoot.style.position = Position.Absolute;
            pickerRoot.style.left = 24f;
            pickerRoot.style.bottom = 24f;
            pickerRoot.style.width = 420f;
            pickerRoot.style.paddingLeft = 12f;
            pickerRoot.style.paddingRight = 12f;
            pickerRoot.style.paddingTop = 12f;
            pickerRoot.style.paddingBottom = 12f;
            pickerRoot.style.backgroundColor = new Color(0.027f, 0.031f, 0.039f, 0.96f);
            document.rootVisualElement.Add(pickerRoot);
            picker = new ParamPicker(pickerRoot);
            AddStatus();
            client = GameSession.Current.Client;
            runId = GameSession.Current.RunId;
            GameSession.Current.EnvelopeReceived -= Observe;
            GameSession.Current.EnvelopeReceived += Observe;
        }

        public void Connect(
            BackendClient backend,
            string id,
            VisualElement parameterHost
        )
        {
            client = backend;
            runId = id;
            pickerRoot = parameterHost;
            picker = new ParamPicker(pickerRoot);
            AddStatus();
        }

        public void InvokeFor(string targetId)
        {
            var affordances = storeHost.Store.View.Affordances.Where(item =>
                item.TargetId == targetId
            ).ToList();
            if (affordances.Count == 1)
            {
                Invoke(affordances[0]);
            }
            else if (affordances.Count > 1)
            {
                ShowVerbMenu(affordances);
            }
        }

        public void Invoke(Affordance affordance, Dictionary<Name, object> values)
        {
            if (submitting)
            {
                ShowStatus("ACTION IN PROGRESS");
                return;
            }
            if (client == null)
            {
                AutoConnect();
            }
            if (client == null)
            {
                Failed?.Invoke("BACKEND SESSION NOT CONNECTED");
                return;
            }

            try
            {
                var command = CommandBuilder.Build(affordance, values);
                _ = Submit(command);
            }
            catch (ArgumentException error)
            {
                ShowStatus(error.Message.ToUpperInvariant());
            }
        }

        public void Invoke(Affordance affordance)
        {
            if (submitting)
            {
                ShowStatus("ACTION IN PROGRESS");
                return;
            }
            if (affordance.Params == null || affordance.Params.Count == 0)
            {
                Invoke(affordance, new Dictionary<Name, object>());
                return;
            }

            if (picker == null)
            {
                AutoConnect();
            }
            if (picker == null)
            {
                Failed?.Invoke("ACTION PICKER NOT CONNECTED");
                return;
            }
            picker.Show(affordance, parameters => _ = Submit(
                affordance,
                parameters
            ));
        }

        private async System.Threading.Tasks.Task Submit(
            Affordance affordance,
            CommandParams parameters
        )
        {
            var command = CommandBuilder.Build(affordance);
            command.Params = parameters;
            await Submit(command);
        }

        private async System.Threading.Tasks.Task Submit(Command command)
        {
            try
            {
                submitting = true;
                ShowStatus("TRANSMITTING");
                if (command.Params?.Cameras?.Count == 1)
                {
                    GameSession.Current?.SelectFeed(command.Params.Cameras[0]);
                }
                var accepted = await client.Submit(runId, command);
                if (accepted.Status == CommandAcceptedStatus.Completed || !submitting)
                {
                    await RefreshCompletedView();
                }
                else
                {
                    ShowStatus("WAITING FOR STATION");
                    await RefreshAfterAction();
                }

            }
            catch (BackendError error)
            {
                submitting = false;
                ShowStatus(error.Message.ToUpperInvariant());
                picker?.Close();
                Failed?.Invoke(error.Message);
            }
            catch (Exception exception)
            {
                submitting = false;
                ShowStatus("TRANSMISSION FAILED");
                Debug.LogException(exception);
                Failed?.Invoke(exception.Message);
            }
        }

        private async System.Threading.Tasks.Task RefreshAfterAction()
        {
            var deadline = Time.realtimeSinceStartup + 60f;
            while (submitting && Time.realtimeSinceStartup < deadline)
            {
                await System.Threading.Tasks.Task.Delay(250);
                var since = await client.GetViewSince(
                    runId,
                    storeHost.Store.LastSeq
                );
                if (since.Gap && since.View != null)
                {
                    storeHost.Store.Reset(since.View);
                }
                else
                {
                    foreach (var envelope in since.Envelopes)
                    {
                        GameSession.Current?.Dispatch(
                            EnvelopeReader.Serialize(envelope)
                        );
                    }
                }
            }
            if (submitting)
            {
                submitting = false;
                ShowStatus("STATION DID NOT RESPOND");
            }
        }

        private async System.Threading.Tasks.Task RefreshCompletedView()
        {
            var view = await client.GetView(runId);
            storeHost.Store.Reset(view);
            submitting = false;
            ShowStatus(string.Empty);
            picker?.Close();
        }

        private void ShowVerbMenu(List<Affordance> affordances)
        {
            menu ??= new VisualElement();
            menu.Clear();
            foreach (var affordance in affordances)
            {
                var cost = affordance.Cost?.Minutes ?? affordance.Cost?.Each;
                var label = cost.HasValue
                    ? $"+{cost} min  {affordance.Label}"
                    : affordance.Label;
                menu.Add(new Button(() => Invoke(affordance)) { text = label });
            }
            pickerRoot.Clear();
            pickerRoot.Add(menu);
            pickerRoot.style.display = DisplayStyle.Flex;
        }

        private void Observe(object payload)
        {
            if (payload is ActionCompletedPayload or ActionInterruptedPayload)
            {
                submitting = false;
                ShowStatus(string.Empty);
            }
        }

        private void AddStatus()
        {
            status = new Label();
            status.AddToClassList("muted");
            pickerRoot.Add(status);
        }

        private void ShowStatus(string text)
        {
            if (status?.parent != pickerRoot && pickerRoot != null)
            {
                status = new Label();
                status.AddToClassList("muted");
                pickerRoot.Add(status);
            }
            if (status != null)
            {
                status.text = text;
                pickerRoot.style.display =
                    string.IsNullOrEmpty(text)
                        ? DisplayStyle.None
                        : DisplayStyle.Flex;
            }
        }

        private void Start()
        {
            if (GameSession.Current != null)
            {
                AutoConnect();
            }
        }

        private void Update()
        {
            if (!submitting &&
                (Keyboard.current?.escapeKey.wasPressedThisFrame == true ||
                 Mouse.current?.rightButton.wasPressedThisFrame == true))
            {
                picker?.Close();
                ShowStatus(string.Empty);
                if (menu != null)
                {
                    menu.RemoveFromHierarchy();
                }
            }
        }

        private void OnDestroy()
        {
            if (GameSession.Current != null)
            {
                GameSession.Current.EnvelopeReceived -= Observe;
            }
        }
    }
}
