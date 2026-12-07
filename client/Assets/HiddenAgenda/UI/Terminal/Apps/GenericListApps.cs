using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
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

    public sealed class StatementsApp : TerminalApp
    {
        private string speakerFilter = "ALL";
        private string aboutFilter = "ALL";
        private readonly HashSet<string> selected = new();

        public override string Name => "STATEMENTS";
        public StatementsApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Testimony) { }

        protected override void Refresh()
        {
            if (Store.View == null || Root == null)
            {
                return;
            }

            Render();
            ReplaceActions("public_statement");
        }

        public static List<string> BuildRows(PlayerView view)
        {
            var names = view.Dossiers.ToDictionary(item => item.ActorId, item => item.Name);
            return view.Testimony.Select(entry =>
                $"{TimeFormat.Hhmm((int)entry.T)}  " +
                $"{(names.TryGetValue(entry.SpeakerId, out var name) ? name : entry.SpeakerId)}: " +
                $"{entry.ClaimText}"
            ).ToList();
        }

        private void Render()
        {
            var list = Root.Q<ScrollView>("list");
            list.Clear();
            var speakers = new List<string> { "ALL" };
            speakers.AddRange(Store.View.Dossiers.Select(item => item.Name));
            var speaker = new DropdownField("SPEAKER", speakers, 0);
            speaker.RegisterValueChangedCallback(change =>
            {
                speakerFilter = change.newValue;
                Render();
            });
            list.Add(speaker);

            var aboutValues = Store.View.Testimony
                .SelectMany(item => item.AboutIds)
                .Distinct()
                .Select(HumanizeActorIds)
                .OrderBy(value => value)
                .ToList();
            var aboutLabels = new List<string> { "ALL" };
            aboutLabels.AddRange(aboutValues);
            var about = new DropdownField("ABOUT", aboutLabels, 0);
            about.RegisterValueChangedCallback(change =>
            {
                aboutFilter = change.newValue;
                Render();
            });
            list.Add(about);

            var entries = Store.View.Testimony.Where(entry =>
                (speakerFilter == "ALL" ||
                 Store.View.Dossiers.FirstOrDefault(item =>
                     item.ActorId == entry.SpeakerId)?.Name == speakerFilter) &&
                (aboutFilter == "ALL" ||
                 entry.AboutIds.Any(item => HumanizeActorIds(item) == aboutFilter))
            ).ToList();
            foreach (var entry in entries)
            {
                var picked = selected.Contains(entry.Id);
                var button = new Button(() =>
                {
                    if (selected.Contains(entry.Id))
                    {
                        selected.Remove(entry.Id);
                    }
                    else
                    {
                        if (selected.Count == 2)
                        {
                            selected.Clear();
                        }
                        selected.Add(entry.Id);
                    }
                    Render();
                })
                {
                    text = $"{(picked ? "[SELECTED] " : string.Empty)}" +
                        $"{HumanizeActorIds(entry.SpeakerId)}  " +
                        $"{TimeFormat.Hhmm((int)entry.T)}: {entry.Line}\n" +
                        $"CLAIM: {HumanizeActorIds(entry.ClaimText)}"
                };
                button.AddToClassList("row");
                list.Add(button);
            }
            if (selected.Count == 2)
            {
                var comparison = new VisualElement();
                comparison.style.flexDirection = FlexDirection.Row;
                foreach (var entry in Store.View.Testimony.Where(item =>
                    selected.Contains(item.Id)))
                {
                    var column = new Label(
                        $"{HumanizeActorIds(entry.SpeakerId)} // " +
                        $"{TimeFormat.Hhmm((int)entry.T)}\n\n" +
                        $"{entry.Line}\n\n{entry.ClaimText}"
                    );
                    column.style.width = Length.Percent(50);
                    column.style.whiteSpace = WhiteSpace.Normal;
                    column.AddToClassList("row");
                    comparison.Add(column);
                }
                list.Add(new Label("SIDE-BY-SIDE COMPARISON"));
                list.Add(comparison);
            }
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
