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
            var catchupDeadline = Time.realtimeSinceStartup + 30f;
            while (!catchup.Result.Envelopes.Any(envelope =>
                       EnvelopeReader.Read(EnvelopeReader.Serialize(envelope)).Payload
                           is RunReadyPayload) &&
                   Time.realtimeSinceStartup < catchupDeadline)
            {
                yield return new WaitForSeconds(0.25f);
                catchup = client.GetViewSince(created.RunId, 0, lifetime.Token);
                while (!catchup.IsCompleted)
                {
                    yield return null;
                }
            }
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
            var converse = CommandBuilder.Build(
                store.View.Affordances.First(item =>
                    item.Verb == "converse"
                ),
                null
            );
            var submitted = client.Submit(created.RunId, converse, lifetime.Token);
            while (!submitted.IsCompleted)
            {
                yield return null;
            }
            Assert.That(submitted.Result.CostMin, Is.GreaterThan(0));
            var actionDeadline = Time.realtimeSinceStartup + 60f;
            PlayerView liveView = null;
            while (liveView?.Conversation == null &&
                   Time.realtimeSinceStartup < actionDeadline)
            {
                var waitingForConversation = client.GetView(
                    created.RunId,
                    lifetime.Token
                );
                while (!waitingForConversation.IsCompleted)
                {
                    yield return null;
                }
                liveView = waitingForConversation.Result;
                yield return new WaitForSeconds(0.25f);
            }
            Assert.That(liveView.Conversation, Is.Not.Null);
            var say = liveView.Affordances.First(item => item.Verb == "say");
            var sayCommand = CommandBuilder.Build(
                say,
                new System.Collections.Generic.Dictionary<HA.Core.Generated.Name, object>
                {
                    [HA.Core.Generated.Name.Text] = "Where were you at two?"
                }
            );
            var saying = client.Submit(created.RunId, sayCommand, lifetime.Token);
            while (!saying.IsCompleted)
            {
                yield return null;
            }
            actionDeadline = Time.realtimeSinceStartup + 60f;
            liveView = null;
            while ((liveView?.Conversation?.Lines?.Count ?? 0) == 0 &&
                   Time.realtimeSinceStartup < actionDeadline)
            {
                var waitingForReply = client.GetView(created.RunId, lifetime.Token);
                while (!waitingForReply.IsCompleted)
                {
                    yield return null;
                }
                liveView = waitingForReply.Result;
                yield return new WaitForSeconds(0.25f);
            }
            Assert.That(liveView.Conversation.Lines, Has.Count.GreaterThan(0));
            var end = liveView.Affordances.First(item =>
                item.Verb == "end_conversation"
            );
            var ending = client.Submit(
                created.RunId,
                CommandBuilder.Build(end),
                lifetime.Token
            );
            while (!ending.IsCompleted)
            {
                yield return null;
            }
            actionDeadline = Time.realtimeSinceStartup + 30f;
            do
            {
                var waitingForClose = client.GetView(created.RunId, lifetime.Token);
                while (!waitingForClose.IsCompleted)
                {
                    yield return null;
                }
                liveView = waitingForClose.Result;
                yield return new WaitForSeconds(0.25f);
            } while (liveView.Conversation != null &&
                     Time.realtimeSinceStartup < actionDeadline);
            Assert.That(liveView.Conversation, Is.Null);
            lifetime.Cancel();
            UnityEngine.Object.DestroyImmediate(root);
            lifetime.Dispose();
        }
    }
}
