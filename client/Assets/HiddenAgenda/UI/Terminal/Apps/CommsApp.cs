using System.Linq;
using HA.Core.Generated;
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
            var radio = Store.View.RadioLog.Select(line =>
                $"{TimeFormat.Hhmm((int)line.T)}  {line.Party}: {HumanizeActorIds(line.Text)}"
            );
            var commitments = Store.View.Me.Commitments.Select(commitment =>
            {
                var due = commitment.DueT.HasValue
                    ? TimeFormat.Hhmm((int)commitment.DueT.Value)
                    : "--:--";
                return $"COMMITMENT  {HumanizeActorIds(commitment.DebtorId)} -> " +
                    $"{HumanizeActorIds(commitment.CreditorId)}  {commitment.Text}  " +
                    $"DUE {due}  {commitment.Status.ToString().ToUpperInvariant()}";
            });
            ReplaceRows(rows.Concat(radio).Concat(commitments).ToArray());
            ReplaceActions("converse", "public_statement");
        }
    }
}
