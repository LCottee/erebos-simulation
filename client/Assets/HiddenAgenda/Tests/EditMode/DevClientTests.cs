#if HA_DEV
using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using HiddenAgenda.Dev;
using NUnit.Framework;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class DevClientTests
    {
        [Test]
        public void ReadsAllThreeDevViewsWithHeaders()
        {
            var requests = new List<HttpRequestMessage>();
            var handler = new RecordingHandler(request =>
            {
                requests.Add(request);
                return request.RequestUri.AbsolutePath.EndsWith("/llm")
                    ? "[]"
                    : "{}";
            });
            var client = new DevClient(
                new Uri("http://127.0.0.1:47613/"),
                "secret-token",
                new HttpClient(handler)
            );

            Task.WaitAll(
                client.Truth("run:test", CancellationToken.None),
                client.Actor("run:test", "char:brandt", CancellationToken.None),
                client.Llm("run:test", CancellationToken.None)
            );

            Assert.That(requests, Has.Count.EqualTo(3));
            Assert.That(
                requests.Exists(request =>
                    request.RequestUri.AbsolutePath.EndsWith("/truth")
                ),
                Is.True
            );
            Assert.That(
                requests.Exists(request =>
                    request.RequestUri.AbsolutePath.EndsWith("/actors/char%3Abrandt")
                ),
                Is.True
            );
            Assert.That(
                requests.Exists(request =>
                    request.RequestUri.AbsolutePath.EndsWith("/llm")
                ),
                Is.True
            );
            foreach (var request in requests)
            {
                Assert.That(
                    request.Headers.Authorization.Parameter,
                    Is.EqualTo("secret-token")
                );
                Assert.That(
                    request.Headers.GetValues("X-HA-Protocol"),
                    Is.EqualTo(new[] { "1" })
                );
            }
            #endif
        }

        private sealed class RecordingHandler : HttpMessageHandler
        {
            private readonly Func<HttpRequestMessage, string> reply;

            public RecordingHandler(Func<HttpRequestMessage, string> reply)
            {
                this.reply = reply;
            }

            protected override Task<HttpResponseMessage> SendAsync(
                HttpRequestMessage request,
                CancellationToken cancellationToken
            )
            {
                return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = new StringContent(reply(request))
                });
            }
        }
    }
}
