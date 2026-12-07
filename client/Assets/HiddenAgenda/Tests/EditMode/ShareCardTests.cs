using System.Collections.Generic;
using System.IO;
using HA.Core.Generated;
using HiddenAgenda.UI;
using NUnit.Framework;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class ShareCardTests
    {
        [Test]
        public void ExportsAWindowsSafePng()
        {
            var output = ShareCardExporter.Export(
                new ShareCard
                {
                    Headline = "THE RELIEF AIRCRAFT LANDED",
                    PortraitIds = new List<string>(),
                    Twists = new List<string> { "THE SAMPLE WAS MOVED" }
                },
                "run:test-share",
                3
            );

            Assert.That(File.Exists(output), Is.True);
            Assert.That(Path.GetFileName(output), Does.Not.Contain(":"));
            var bytes = File.ReadAllBytes(output);
            Assert.That(bytes.Length, Is.GreaterThan(1000));
            Assert.That(bytes[1], Is.EqualTo((byte)'P'));
            Assert.That(bytes[2], Is.EqualTo((byte)'N'));
            File.Delete(output);
        }
    }
}
