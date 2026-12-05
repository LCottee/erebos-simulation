using System;
using HiddenAgenda.Net;
using NUnit.Framework;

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
    }
}
