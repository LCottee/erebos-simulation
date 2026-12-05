using System.IO;
using HA.Core.Generated;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEngine;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class EnvelopeReaderTests
    {
        [Test]
        public void ReadsEveryRecordedEnvelopePayload()
        {
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/stream.jsonl")
            );
            foreach (var line in File.ReadAllLines(path))
            {
                var (_, payload) = EnvelopeReader.Read(line);
                Assert.That(payload, Is.Not.InstanceOf<JObject>());
            }
        }

        [Test]
        public void ReadsTheStartingPlayerView()
        {
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/player_view_start.json")
            );
            var view = EnvelopeReader.Deserialize<PlayerView>(File.ReadAllText(path));

            Assert.That(view.Clock.T, Is.GreaterThan(0));
        }

        [Test]
        public void KeepsUnknownEnvelopeTypesForForwardCompatibility()
        {
            const string json = "{\"seq\":1,\"t\":2,\"type\":\"future.event\",\"payload\":{\"value\":3}}";
            var (_, payload) = EnvelopeReader.Read(json);

            Assert.That(payload, Is.InstanceOf<JObject>());
        }
    }
}
