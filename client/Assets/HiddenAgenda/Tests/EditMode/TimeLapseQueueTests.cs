using System.IO;
using HA.Core.Generated;
using NUnit.Framework;
using UnityEngine;
using HiddenAgenda.Presentation;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class TimeLapseQueueTests
    {
        [Test]
        public void FixtureTimelapsesCloseAtEachCompletion()
        {
            var queue = new TimeLapseQueue(1f, 3f);
            var opened = 0;
            var closed = 0;
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/stream.jsonl")
            );
            foreach (var json in File.ReadAllLines(path))
            {
                var (_, payload) = EnvelopeReader.Read(json);
                if (payload is ActionAcceptedPayload accepted)
                {
                    queue.Start(accepted);
                    opened++;
                }
                else if (payload is ActionCompletedPayload completed &&
                         queue.Complete(completed))
                {
                    closed++;
                }
            }

            Assert.That(opened, Is.EqualTo(closed));
        }

        [Test]
        public void SkipOnlyDequeuesLinesThatArrived()
        {
            var queue = new TimeLapseQueue(1f, 3f);
            queue.Start(new ActionAcceptedPayload { ActionId = "action:1" });
            queue.Enqueue(new LogLine { Text = "one" });

            var skipped = queue.SkipArrived();

            Assert.That(skipped, Has.Count.EqualTo(1));
            Assert.That(queue.SkipArrived(), Is.Empty);
        }
    }
}
