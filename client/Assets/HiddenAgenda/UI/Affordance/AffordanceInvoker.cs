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
        private AffordancePicker picker;
        private VisualElement menu;

        public event Action<string> Failed;

        public void Connect(
            BackendClient backend,
            string id,
            VisualElement parameterHost
        )
        {
            client = backend;
            runId = id;
            pickerRoot = parameterHost;
            picker = new AffordancePicker(pickerRoot);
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

        public void Invoke(Affordance affordance)
        {
            if (affordance.Params == null || affordance.Params.Count == 0)
            {
                _ = Submit(affordance, new CommandParams
                {
                    Cameras = new List<string>()
                });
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
            var command = CommandBuilder.Build(
                affordance,
                new Dictionary<Name, object>()
            );
            command.Params = parameters;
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
    }
}
