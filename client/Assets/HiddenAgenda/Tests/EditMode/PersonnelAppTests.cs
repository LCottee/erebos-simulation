using System.IO;
using HA.Core.Generated;
using NUnit.Framework;
using UnityEngine;
using HiddenAgenda.UI;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class PersonnelAppTests
    {
        [Test]
        public void BuildsOneRowPerDossier()
        {
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/player_view_start.json")
            );
            var view = EnvelopeReader.Deserialize<PlayerView>(File.ReadAllText(path));

            var rows = PersonnelApp.BuildRows(view);

            Assert.That(rows, Has.Count.EqualTo(view.Dossiers.Count));
        }
    }
}
