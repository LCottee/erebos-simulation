using System.Linq;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public abstract class SimpleRowsApp : TerminalApp
    {
        protected SimpleRowsApp(
            PlayerViewStore store,
            VisualTreeAsset tree,
            params ViewSlice[] watched
        ) : base(store, tree, watched)
        {
        }

        protected override void Refresh()
        {
            if (Store.View == null || Root == null)
            {
                return;
            }

            ReplaceRows(Rows().ToArray());
        }

        protected abstract System.Collections.Generic.IEnumerable<string> Rows();
    }

    public sealed class AccessApp : SimpleRowsApp
    {
        public override string Name => "ACCESS";
        public AccessApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.LogsRead, ViewSlice.StationRecord) { }
        protected override System.Collections.Generic.IEnumerable<string> Rows() =>
            Store.View.LogsRead.Select(line =>
                $"{TimeFormat.Hhmm((int)line.T)}  {HumanizeActorIds(line.Text)}");
        protected override void Refresh()
        {
            base.Refresh();
            ReplaceActions("move", "pick_lock", "door_lock", "unlock_door");
        }
    }

    public sealed class SigintApp : SimpleRowsApp
    {
        public override string Name => "SIGINT";
        public SigintApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.SignalLog) { }
        protected override System.Collections.Generic.IEnumerable<string> Rows() =>
            Store.View.SignalLog.Select(line =>
                $"{TimeFormat.Hhmm((int)line.T)}  {line.FrequencyLabel}  {HumanizeActorIds(line.Text)}");
    }

    public sealed class EvidenceApp : SimpleRowsApp
    {
        public override string Name => "EVIDENCE";
        public EvidenceApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Evidence) { }
        protected override System.Collections.Generic.IEnumerable<string> Rows() =>
            Store.View.Evidence.Select(card =>
                $"{card.Title}: {HumanizeActorIds(card.Detail)}");
    }

    public sealed class StatementsApp : SimpleRowsApp
    {
        public override string Name => "STATEMENTS";
        public StatementsApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Testimony) { }
        protected override System.Collections.Generic.IEnumerable<string> Rows() =>
            Store.View.Testimony.Select(entry =>
                $"{HumanizeActorIds(entry.SpeakerId)}  " +
                $"{TimeFormat.Hhmm((int)entry.T)}: {HumanizeActorIds(entry.Line)}");
        protected override void Refresh()
        {
            base.Refresh();
            ReplaceActions("public_statement");
        }
    }

    public sealed class JournalApp : SimpleRowsApp
    {
        public override string Name => "JOURNAL";
        public JournalApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Journal) { }
        protected override System.Collections.Generic.IEnumerable<string> Rows() =>
            Store.View.Journal.Select(entry =>
                $"{TimeFormat.Hhmm((int)entry.T)}  {HumanizeActorIds(entry.Text)}");
    }
}
