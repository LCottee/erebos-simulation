using System;
using System.Collections.Generic;
using HA.Core.Generated;

namespace HiddenAgenda
{
    public sealed class PlayerViewStore
    {
        private static readonly ViewSlice[] AllSlices =
        {
            ViewSlice.Mode,
            ViewSlice.Clock,
            ViewSlice.Me,
            ViewSlice.StationRecord,
            ViewSlice.Reaction,
            ViewSlice.Feeds,
            ViewSlice.Occupancy,
            ViewSlice.LogsRead,
            ViewSlice.Messages,
            ViewSlice.Dossiers,
            ViewSlice.Evidence,
            ViewSlice.Testimony,
            ViewSlice.Journal,
            ViewSlice.Overheard,
            ViewSlice.RadioLog,
            ViewSlice.SignalLog,
            ViewSlice.Reels,
            ViewSlice.Affordances,
            ViewSlice.Conversation,
            ViewSlice.Meeting,
            ViewSlice.Alerts,
            ViewSlice.Notes
        };

        public PlayerView View { get; private set; }
        public long LastSeq { get; private set; }
        public event Action<ViewSlice> Changed;

        public void Reset(PlayerView view, long? sequence = null)
        {
            var next = sequence ?? view.Seq;
            if (View != null && View.RunId == view.RunId && next < LastSeq)
            {
                return;
            }
            View = view;
            LastSeq = next;
            foreach (var slice in AllSlices)
            {
                Changed?.Invoke(slice);
            }
        }

        public bool Accept(long? seq)
        {
            if (!seq.HasValue)
            {
                return true;
            }

            if (seq.Value <= LastSeq)
            {
                return false;
            }
            if (View != null && seq.Value > LastSeq + 1)
            {
                return false;
            }

            LastSeq = seq.Value;
            return true;
        }

        public bool HasGap(long? seq)
        {
            return View != null && seq.HasValue && seq.Value > LastSeq + 1;
        }

        public void Apply(ViewDelta delta)
        {
            var changed = new HashSet<ViewSlice>();
            ApplyPatch(delta.Patch, changed);
            ApplyAppend(delta.Patch.Append, changed);
            ApplyCleared(delta.Patch.Cleared, changed);
            View.Seq = delta.Seq;
            foreach (var slice in changed)
            {
                Changed?.Invoke(slice);
            }
        }

        private void ApplyPatch(PlayerViewPatch patch, HashSet<ViewSlice> changed)
        {
            if (patch.Mode.HasValue)
            {
                View.Mode = patch.Mode.Value;
                changed.Add(ViewSlice.Mode);
            }

            if (patch.Clock != null)
            {
                View.Clock = patch.Clock;
                changed.Add(ViewSlice.Clock);
            }

            if (patch.Me != null)
            {
                View.Me = patch.Me;
                changed.Add(ViewSlice.Me);
            }

            if (patch.StationRecord != null)
            {
                View.StationRecord = patch.StationRecord;
                changed.Add(ViewSlice.StationRecord);
            }

            if (patch.Reaction != null)
            {
                View.Reaction = patch.Reaction;
                changed.Add(ViewSlice.Reaction);
            }

            if (patch.Feeds != null)
            {
                View.Feeds = patch.Feeds;
                changed.Add(ViewSlice.Feeds);
            }

            if (patch.Occupancy != null)
            {
                View.Occupancy = patch.Occupancy;
                changed.Add(ViewSlice.Occupancy);
            }

            if (patch.LogsRead != null)
            {
                View.LogsRead = patch.LogsRead;
                changed.Add(ViewSlice.LogsRead);
            }

            if (patch.Messages != null)
            {
                View.Messages = patch.Messages;
                changed.Add(ViewSlice.Messages);
            }

            if (patch.Dossiers != null)
            {
                View.Dossiers = patch.Dossiers;
                changed.Add(ViewSlice.Dossiers);
            }

            if (patch.Evidence != null)
            {
                View.Evidence = patch.Evidence;
                changed.Add(ViewSlice.Evidence);
            }

            if (patch.Reels != null)
            {
                View.Reels = patch.Reels;
                changed.Add(ViewSlice.Reels);
            }

            if (patch.Affordances != null)
            {
                View.Affordances = patch.Affordances;
                changed.Add(ViewSlice.Affordances);
            }

            if (patch.Conversation != null)
            {
                View.Conversation = patch.Conversation;
                changed.Add(ViewSlice.Conversation);
            }

            if (patch.Meeting != null)
            {
                View.Meeting = patch.Meeting;
                changed.Add(ViewSlice.Meeting);
            }

            if (patch.Alerts != null)
            {
                View.Alerts = patch.Alerts;
                changed.Add(ViewSlice.Alerts);
            }
        }

        private void ApplyAppend(AppendPatch append, HashSet<ViewSlice> changed)
        {
            if (append == null)
            {
                return;
            }

            if (append.Journal != null && append.Journal.Count > 0)
            {
                View.Journal.AddRange(append.Journal);
                changed.Add(ViewSlice.Journal);
            }

            if (append.Overheard != null && append.Overheard.Count > 0)
            {
                View.Overheard.AddRange(append.Overheard);
                changed.Add(ViewSlice.Overheard);
            }

            if (append.RadioLog != null && append.RadioLog.Count > 0)
            {
                View.RadioLog.AddRange(append.RadioLog);
                changed.Add(ViewSlice.RadioLog);
            }

            if (append.SignalLog != null && append.SignalLog.Count > 0)
            {
                View.SignalLog.AddRange(append.SignalLog);
                changed.Add(ViewSlice.SignalLog);
            }

            if (append.Testimony != null && append.Testimony.Count > 0)
            {
                View.Testimony.AddRange(append.Testimony);
                changed.Add(ViewSlice.Testimony);
            }
        }

        private void ApplyCleared(List<Cleared> cleared, HashSet<ViewSlice> changed)
        {
            if (cleared == null)
            {
                return;
            }

            foreach (var slice in cleared)
            {
                switch (slice)
                {
                    case Cleared.Conversation:
                        View.Conversation = null;
                        changed.Add(ViewSlice.Conversation);
                        break;
                    case Cleared.Meeting:
                        View.Meeting = null;
                        changed.Add(ViewSlice.Meeting);
                        break;
                    case Cleared.Reaction:
                        View.Reaction = null;
                        changed.Add(ViewSlice.Reaction);
                        break;
                }
            }
        }
    }
}
