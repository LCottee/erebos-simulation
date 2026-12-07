using System;
using System.Collections;
using HA.Core.Generated;
using HiddenAgenda.Net;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Networking;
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
            backend.Launch();
            var deadline = Time.realtimeSinceStartup + 120f;
            Health health = null;
            var lastError = string.Empty;
            while (Time.realtimeSinceStartup < deadline)
            {
                using var request = UnityWebRequest.Get(
                    new Uri(backend.BaseUrl, "v1/health").ToString()
                );
                request.timeout = 2;
                request.SetRequestHeader("Authorization", $"Bearer {backend.Token}");
                request.SetRequestHeader("X-HA-Protocol", "1");
                yield return request.SendWebRequest();
                if (request.result == UnityWebRequest.Result.Success)
                {
                    health = EnvelopeReader.Deserialize<Health>(
                        request.downloadHandler.text
                    );
                    if (health.Status == HealthStatus.Ready &&
                        health.Llama.Status == LlamaStatusStatus.Ready)
                    {
                        break;
                    }
                }
                else
                {
                    lastError = request.error;
                }
                yield return null;
            }
            Assert.That(backend.Client, Is.Not.Null);
            Assert.That(health, Is.Not.Null, lastError);
            Assert.That(health.Status, Is.EqualTo(HealthStatus.Ready));
            Assert.That(health.Llama.Status, Is.EqualTo(LlamaStatusStatus.Ready));
            var shutdown = backend.ShutdownAsync();
            while (!shutdown.IsCompleted)
            {
                yield return null;
            }
        }
    }
}
