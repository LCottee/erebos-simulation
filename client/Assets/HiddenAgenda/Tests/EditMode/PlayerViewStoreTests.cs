using System.Collections.Generic;
using System.IO;
using HA.Core.Generated;
using NUnit.Framework;
using UnityEngine;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class PlayerViewStoreTests
    {
        private static string FixturePath(string name)
        {
            return Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client", name)
            );
        }

        [Test]
        public void FixtureDeltasReachTheCommittedEndView()
        {
            var store = new PlayerViewStore();
            store.Reset(EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(FixturePath("player_view_start.json"))
            ));

            foreach (var line in File.ReadAllLines(FixturePath("stream.jsonl")))
            {
                var (header, payload) = EnvelopeReader.Read(line);
                if (store.Accept(header.Seq) && payload is ViewDelta delta)
                {
                    store.Apply(delta);
                }
            }

            var expected = EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(FixturePath("player_view_end.json"))
            );
            Assert.That(store.View.Clock.T, Is.EqualTo(expected.Clock.T));
            Assert.That(store.View.Affordances.Count, Is.EqualTo(expected.Affordances.Count));
        }

        [Test]
        public void DuplicateSequencesAreRejected()
        {
            var store = new PlayerViewStore();

            Assert.That(store.Accept(5), Is.True);
            Assert.That(store.Accept(5), Is.False);
        }

        [Test]
        public void SequenceGapsStayPendingUntilCatchUp()
        {
            var store = new PlayerViewStore();
            var view = EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(FixturePath("player_view_start.json"))
            );
            view.Seq = 10;
            store.Reset(view);

            Assert.That(store.Accept(12), Is.False);
            Assert.That(store.HasGap(12), Is.True);
            Assert.That(store.LastSeq, Is.EqualTo(10));
        }

        [Test]
        public void AnOlderSnapshotCannotRollBackTheSameRun()
        {
            var store = new PlayerViewStore();
            var view = EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(FixturePath("player_view_start.json"))
            );
            view.Seq = 10;
            store.Reset(view);
            var stale = EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(FixturePath("player_view_start.json"))
            );
            stale.Seq = 9;

            store.Reset(stale);

            Assert.That(store.LastSeq, Is.EqualTo(10));
            Assert.That(store.View, Is.SameAs(view));
        }

        [Test]
        public void ClearingConversationRaisesOneSliceChange()
        {
            var store = new PlayerViewStore();
            store.Reset(EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(FixturePath("player_view_start.json"))
            ));
            var changed = new List<ViewSlice>();
            store.Changed += changed.Add;
            var delta = new ViewDelta
            {
                Seq = store.View.Seq + 1,
                Patch = new PlayerViewPatch
                {
                    Cleared = new List<Cleared> { Cleared.Conversation }
                }
            };

            store.Apply(delta);

            Assert.That(store.View.Conversation, Is.Null);
            Assert.That(changed, Is.EqualTo(new[] { ViewSlice.Conversation }));
        }
    }
}
