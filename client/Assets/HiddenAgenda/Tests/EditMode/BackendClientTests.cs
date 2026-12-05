using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using HA.Core.Generated;
using HiddenAgenda.Net;
using NUnit.Framework;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class BackendClientTests
    {
        [Test]
        public void ConflictThrowsAParsedBackendError()
        {
            var handler = new StubHandler(
                HttpStatusCode.Conflict,
                "{\"error\":{\"code\":\"run_active\",\"message\":\"Finish the current run.\"}}"
            );
            var client = new BackendClient(
                new System.Uri("http://127.0.0.1:47613"),
                "token",
                new HttpClient(handler)
            );

            var error = Assert.ThrowsAsync<BackendError>(async () => await client.Health());

            Assert.That(error.Code, Is.EqualTo("run_active"));
            Assert.That(error.Status, Is.EqualTo(HttpStatusCode.Conflict));
        }

        [Test]
        public async Task SendsBearerAndProtocolHeadersOnEveryRequest()
        {
            var handler = new StubHandler(
                HttpStatusCode.OK,
                "{\"protocol\":1,\"status\":\"ready\",\"version\":\"0.1\",\"llama\":{\"status\":\"missing\",\"model_id\":null,\"error\":null}}"
            );
            var client = new BackendClient(
                new System.Uri("http://127.0.0.1:47613"),
                "secret-token",
                new HttpClient(handler)
            );

            await client.Health();

            Assert.That(
                handler.Request.Headers.Authorization.ToString(),
                Is.EqualTo("Bearer secret-token")
            );
            Assert.That(
                handler.Request.Headers.GetValues("X-HA-Protocol"),
                Does.Contain("1")
            );
        }

        [Test]
        public void ReplayRejectsOneDuplicateSequence()
        {
            var store = new PlayerViewStore();
            var applied = 0;
            foreach (var seq in new long[] { 3, 4, 4, 5 })
            {
                if (store.Accept(seq))
                {
                    applied++;
                }
            }

            Assert.That(applied, Is.EqualTo(3));
            Assert.That(store.LastSeq, Is.EqualTo(5));
        }

        private sealed class StubHandler : HttpMessageHandler
        {
            private readonly HttpStatusCode status;
            private readonly string json;

            public HttpRequestMessage Request { get; private set; }

            public StubHandler(HttpStatusCode status, string json)
            {
                this.status = status;
                this.json = json;
            }

            protected override Task<HttpResponseMessage> SendAsync(
                HttpRequestMessage request,
                CancellationToken cancellationToken
            )
            {
                Request = request;
                return Task.FromResult(
                    new HttpResponseMessage(status)
                    {
                        Content = new StringContent(json)
                    }
                );
            }
        }
    }
}
