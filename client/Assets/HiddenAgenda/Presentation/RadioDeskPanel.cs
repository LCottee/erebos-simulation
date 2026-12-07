using System.Linq;
using HiddenAgenda.Net;
using HiddenAgenda.UI;
using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class RadioDeskPanel : MonoBehaviour
    {
        [SerializeField] private ControlRoomController controller;
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private AffordanceInvoker invoker;

        public void Configure(
            ControlRoomController room,
            StoreHost host,
            AffordanceInvoker actionInvoker
        )
        {
            controller = room;
            storeHost = host;
            invoker = actionInvoker;
        }

        private void OnGUI()
        {
            if (controller.ActiveTargetName != "Radio Desk" ||
                storeHost.Store.View == null)
            {
                return;
            }

            var view = storeHost.Store.View;
            var area = new Rect(
                Screen.width * 0.08f,
                Screen.height * 0.15f,
                Screen.width * 0.52f,
                Screen.height * 0.7f
            );
            GUILayout.BeginArea(area, "COMMS // EREBUS");
            if (view.RadioLog.Count == 0 && view.Messages.Count == 0)
            {
                GUILayout.Label("NO RADIO TRAFFIC OR MESSAGES");
            }
            foreach (var message in view.Messages)
            {
                GUILayout.Label(
                    $"{TimeFormat.Hhmm((int)message.T)}  {message.FromId}: {message.Text}"
                );
            }
            foreach (var line in view.RadioLog)
            {
                GUILayout.Label(
                    $"{TimeFormat.Hhmm((int)line.T)}  {line.Party}: {line.Text}"
                );
            }
            GUILayout.Space(12f);
            foreach (var affordance in view.Affordances.Where(item =>
                item.Verb == "converse" ||
                item.Verb == "public_statement"))
            {
                var cost = affordance.Cost?.Minutes ?? affordance.Cost?.Each;
                if (GUILayout.Button($"+{cost ?? 0} MIN  {affordance.Label}"))
                {
                    invoker.Invoke(affordance);
                }
            }
            GUILayout.EndArea();
        }
    }
}
