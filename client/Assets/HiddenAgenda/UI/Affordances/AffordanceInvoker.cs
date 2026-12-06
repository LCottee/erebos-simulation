using System;
using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.UIElements;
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
            client = GameSession.Current.Client;
            runId = GameSession.Current.RunId;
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
            if (client == null)
            {
                AutoConnect();
            }
            if (client == null)
            {
                Failed?.Invoke("BACKEND SESSION NOT CONNECTED");
                return;
            }

            var command = CommandBuilder.Build(affordance, values);
            _ = Submit(command);
        }

        public void Invoke(Affordance affordance)
        {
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
                await client.Submit(runId, command);
            }
            catch (BackendError error)
            {
                Failed?.Invoke(error.Message);
            }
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

        private void Start()
        {
            if (GameSession.Current != null)
            {
                AutoConnect();
            }
        }
    }
}
