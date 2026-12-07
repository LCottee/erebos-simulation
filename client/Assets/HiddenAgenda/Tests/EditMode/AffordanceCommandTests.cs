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

        [Test]
        public void EveryParameterKindBuildsACommand()
        {
            var affordance = new Affordance
            {
                Id = "aff:all-kinds",
                Params = new List<ParamSpec>
                {
                    new() { Name = Name.Target, Kind = ParamSpecKind.Id },
                    new() { Name = Name.Choice, Kind = ParamSpecKind.Choice },
                    new() { Name = Name.Minutes, Kind = ParamSpecKind.Int, MinValue = 15, MaxValue = 60 },
                    new() { Name = Name.VoteYes, Kind = ParamSpecKind.Bool },
                    new() { Name = Name.Text, Kind = ParamSpecKind.Text, MaxLength = 20 },
                    new() { Name = Name.Cameras, Kind = ParamSpecKind.IdList, MaxItems = 2 },
                    new()
                    {
                        Name = Name.Demand,
                        Kind = ParamSpecKind.Demand,
                        DemandKinds = new List<DemandSpec>
                        {
                            new()
                            {
                                Kind = "give_item",
                                Label = "Give item",
                                Fields = new List<ParamSpec>
                                {
                                    new() { Name = Name.Item, Kind = ParamSpecKind.Id }
                                }
                            }
                        }
                    }
                }
            };
            var demand = CommandBuilder.BuildDemand(
                affordance.Params[^1].DemandKinds[0],
                new Dictionary<Name, object> { [Name.Item] = "item:key" }
            );

            var command = CommandBuilder.Build(
                affordance,
                new Dictionary<Name, object>
                {
                    [Name.Target] = "char:brandt",
                    [Name.Choice] = "clear",
                    [Name.Minutes] = 30,
                    [Name.VoteYes] = true,
                    [Name.Text] = "hello",
                    [Name.Cameras] = new List<string> { "cam:02" },
                    [Name.Demand] = demand
                }
            );

            Assert.That(command.Params.Target, Is.EqualTo("char:brandt"));
            Assert.That(command.Params.Minutes, Is.EqualTo(30));
            Assert.That(command.Params.VoteYes, Is.True);
            Assert.That(command.Params.Cameras, Has.Count.EqualTo(1));
            Assert.That(command.Params.Demand.Item, Is.EqualTo("item:key"));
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
