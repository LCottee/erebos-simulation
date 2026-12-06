using System;
using System.Collections;
using System.Threading;
using HiddenAgenda.Net;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class BackendProcessTests
    {
        [Test]
        public void ArgumentsNeverContainTheSessionToken()
        {
            const string token = "super-secret-token";
            var arguments = BackendProcess.BuildArguments(
                47613,
                42,
                "C:/runs",
                "C:/models"
            );

            Assert.That(arguments, Does.Not.Contain(token));
            Assert.That(arguments, Does.Contain("--parent-pid 42"));
        }

        [Test]
        public void DevBackendOnlyAcceptsLoopbackUrls()
        {
            var allowed = BackendProcess.IsLoopbackUrl(
                "http://127.0.0.1:47613",
                out _
            );
            var rejected = BackendProcess.IsLoopbackUrl(
                "http://example.com:47613",
                out _
            );

            Assert.That(allowed, Is.True);
            Assert.That(rejected, Is.False);
        }

        [UnityTest, Timeout(300000)]
        public IEnumerator StartsPackagedBackendAndShutsItDown()
        {
            if (Environment.GetEnvironmentVariable("HA_LIVE_PACKAGED") != "1")
            {
                Assert.Ignore("Set HA_LIVE_PACKAGED=1 to run.");
                yield break;
            }

            var backend = new BackendProcess(
                ScriptableObject.CreateInstance<ClientConfig>()
            );
            var lifetime = new CancellationTokenSource();
            var starting = backend.StartAsync(lifetime.Token);
            while (!starting.IsCompleted)
            {
                yield return null;
            }
            Assert.That(starting.Result, Is.Null);
            Assert.That(backend.Client, Is.Not.Null);
            var shutdown = backend.ShutdownAsync();
            while (!shutdown.IsCompleted)
            {
                yield return null;
            }
            lifetime.Dispose();
        }
    }
}
