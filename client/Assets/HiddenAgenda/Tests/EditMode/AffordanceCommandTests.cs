using System;
using System.Collections.Generic;
using System.IO;
using HA.Core.Generated;
using NUnit.Framework;
using HiddenAgenda.UI;
using UnityEngine;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class AffordanceCommandTests
    {
        [Test]
        public void EveryClickGetsANewCommandId()
        {
            var affordance = new Affordance
            {
                Id = "aff:test",
                Params = new List<ParamSpec>()
            };

            var first = CommandBuilder.Build(
                affordance,
                new Dictionary<Name, object>()
            );
            var second = CommandBuilder.Build(
                affordance,
                new Dictionary<Name, object>()
            );

            Assert.That(first.ClientCmdId, Is.Not.EqualTo(second.ClientCmdId));
        }

        [Test]
        public void TextParameterBuildsCommandValue()
        {
            var affordance = TextAffordance(10);

            var command = CommandBuilder.Build(
                affordance,
                new Dictionary<Name, object> { { Name.Text, "hi" } }
            );

            Assert.That(command.Params.Text, Is.EqualTo("hi"));
        }

        [Test]
        public void TextTooLongIsRejected()
        {
            var error = Assert.Throws<ArgumentException>(() =>
                CommandBuilder.Build(
                    TextAffordance(2),
                    new Dictionary<Name, object> { { Name.Text, "long" } }
                )
            );

            Assert.That(error.Message, Does.Contain("exceeds"));
        }

        [Test]
        public void EveryFixtureAffordanceHasDefaultParameters()
        {
            var path = Path.GetFullPath(
                Path.Combine(
                    Application.dataPath,
                    "../../fixtures/client/player_view_start.json"
                )
            );
            var view = EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(path)
            );

            foreach (var affordance in view.Affordances)
            {
                Assert.DoesNotThrow(() => CommandBuilder.Build(affordance));
            }
        }

        [Test]
        public void CameraListHonoursMaxItems()
        {
            var affordance = new Affordance
            {
                Id = "aff:watch",
                Params = new List<ParamSpec>
                {
                    new()
                    {
                        Name = Name.Cameras,
                        Kind = ParamSpecKind.IdList,
                        MaxItems = 1
                    }
                }
            };

            Assert.Throws<ArgumentOutOfRangeException>(() =>
                CommandBuilder.Build(
                    affordance,
                    new Dictionary<Name, object>
                    {
                        [Name.Cameras] = new List<string> { "cam:01", "cam:02" }
                    }
                )
            );
        }

        private static Affordance TextAffordance(long maximum)
        {
            return new Affordance
            {
                Id = "aff:text",
                Params = new List<ParamSpec>
                {
                    new()
                    {
                        Name = Name.Text,
                        Kind = ParamSpecKind.Text,
                        MaxLength = maximum
                    }
                }
            };
        }
    }
}
