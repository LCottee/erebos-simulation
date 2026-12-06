using System;
using System.Linq;
using System.Net.Http;
using System.Threading;
using HA.Core.Generated;
using HiddenAgenda.Net;
using HiddenAgenda.UI;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class LiveBackendSmokeTests
    {
        [UnityTest]
        public System.Collections.IEnumerator CreatesRunAndReceivesReadyView()
        {
            if (Environment.GetEnvironmentVariable("HA_LIVE_BACKEND") != "1")
            {
                Assert.Ignore("Set HA_LIVE_BACKEND=1 to run.");
                yield break;
            }

            var baseUrl = new Uri(
                Environment.GetEnvironmentVariable("HA_BACKEND_URL") ??
                "http://127.0.0.1:47613"
            );
            var token = Environment.GetEnvironmentVariable("HA_TOKEN");
            Assert.That(token, Is.Not.Null.And.Not.Empty);
            var root = new GameObject("Live Backend Smoke");
            var dispatcher = root.AddComponent<MainThreadDispatcher>();
            var store = new PlayerViewStore();
            var client = new BackendClient(baseUrl, token, new HttpClient());
            var stream = new EventStream(
                baseUrl,
                token,
                client,
                store,
                dispatcher
            );
            var lifetime = new CancellationTokenSource();
            RunCreated created = null;
            var observed = new System.Collections.Generic.List<object>();
            stream.EnvelopeReceived += payload =>
            {
                observed.Add(payload);
            };
            var create = client.CreateRun(new CreateRun
            {
                PlayerName = "Smoke",
                Seed = 3,
                AbandonActive = true
            }, lifetime.Token);
            while (!create.IsCompleted)
            {
                yield return null;
            }
            created = create.Result;
            var catchup = client.GetViewSince(created.RunId, 0, lifetime.Token);
            while (!catchup.IsCompleted)
            {
                yield return null;
            }
            Assert.That(catchup.Result.Envelopes, Has.Count.GreaterThan(0));
            var decoded = catchup.Result.Envelopes
                .Select(envelope => EnvelopeReader.Read(
                    EnvelopeReader.Serialize(envelope)
                ).Payload).ToList();
            Assert.That(decoded.Any(payload => payload is RunReadyPayload), Is.True);
            foreach (var envelope in catchup.Result.Envelopes)
            {
                stream.Dispatch(EnvelopeReader.Serialize(envelope));
            }
            var connection = stream.ConnectAsync(created.RunId, lifetime.Token);
            for (var frame = 0; frame < 10; frame++)
            {
                dispatcher.Drain();
                yield return null;
            }
            Assert.That(store.LastSeq, Is.EqualTo(2));
            Assert.That(connection.IsFaulted, Is.False);
            Assert.That(observed.Any(payload => payload is RunReadyPayload), Is.True,
                string.Join(", ", observed.Select(payload => payload.GetType().Name)));

            Assert.That(created.RunId, Is.Not.Null.And.Not.Empty);
            Assert.That(store.View, Is.Not.Null);
            Assert.That(store.View.Affordances, Is.Not.Null);
            Assert.That(store.View.Feeds, Has.Count.GreaterThan(0));
            var command = CommandBuilder.Build(
                store.View.Affordances.First(item => item.Verb == "wait"),
                null
            );
            var submitted = client.Submit(created.RunId, command, lifetime.Token);
            while (!submitted.IsCompleted)
            {
                yield return null;
            }
            Assert.That(submitted.Result.CostMin, Is.GreaterThan(0));
            lifetime.Cancel();
            UnityEngine.Object.DestroyImmediate(root);
            lifetime.Dispose();
        }
    }
}
