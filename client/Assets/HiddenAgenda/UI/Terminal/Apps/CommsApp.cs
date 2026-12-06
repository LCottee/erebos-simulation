using System.Linq;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class CommsApp : TerminalApp
    {
        public override string Name => "COMMS";

        public CommsApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Messages, ViewSlice.RadioLog, ViewSlice.Me)
        {
        }

        protected override void Refresh()
        {
            if (Store.View == null || Root == null)
            {
                return;
            }

            var rows = Store.View.Messages.Select(message =>
                $"{TimeFormat.Hhmm((int)message.T)}  " +
                $"{HumanizeActorIds(message.FromId)}: {HumanizeActorIds(message.Text)}"
            );
            ReplaceRows(rows.Concat(Store.View.RadioLog.Select(line =>
                $"{TimeFormat.Hhmm((int)line.T)}  {line.Party}: {HumanizeActorIds(line.Text)}"
            )).ToArray());
            ReplaceActions("converse", "public_statement");
        }
    }
}
