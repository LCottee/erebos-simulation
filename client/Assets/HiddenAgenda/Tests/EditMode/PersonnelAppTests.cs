using System.IO;
using System.Reflection;
using HA.Core.Generated;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;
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
            Assert.That(rows[0], Does.Contain(view.Dossiers[0].Name));
            Assert.That(rows[0], Does.Not.Contain(view.Dossiers[0].ActorId));
        }

        [Test]
        public void OpensPublicDossierAndOnlyThatPersonsTestimony()
        {
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/player_view_start.json")
            );
            var view = EnvelopeReader.Deserialize<PlayerView>(File.ReadAllText(path));
            var person = view.Dossiers[0];
            view.Testimony.Add(new TestimonyEntry
            {
                SpeakerId = person.ActorId,
                Line = "I saw the delivery.",
                T = 480
            });
            view.Testimony.Add(new TestimonyEntry
            {
                SpeakerId = view.Dossiers[1].ActorId,
                Line = "Another person's account.",
                T = 490
            });
            var store = new PlayerViewStore();
            store.Reset(view);
            var tree = AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(
                "Assets/HiddenAgenda/UI/Terminal/Apps/App.uxml"
            );
            using var app = new PersonnelApp(store, tree);
            var root = app.Build();
            var button = root.Query<Button>().First();
            var invoke = typeof(Clickable).GetMethod("Invoke", BindingFlags.Instance | BindingFlags.NonPublic);
            invoke.Invoke(button.clickable, new object[] { null });

            Assert.That(root.Q<Label>("personnel-bio").text, Is.EqualTo(person.PublicBio));
            var labels = root.Query<Label>().ToList();
            Assert.That(labels.Exists(label => label.text.Contains("I saw the delivery.")), Is.True);
            Assert.That(labels.Exists(label => label.text.Contains("Another person's account.")), Is.False);
            invoke.Invoke(root.Query<Button>().First().clickable, new object[] { null });
            Assert.That(root.Q<Label>("personnel-bio"), Is.Null);
            Assert.That(root.Query<Button>().ToList(), Has.Count.EqualTo(view.Dossiers.Count));
        }

        [Test]
        public void StatementsUseDisplayNames()
        {
            var view = LoadFixture();
            var speaker = view.Dossiers[0];
            view.Testimony.Add(new TestimonyEntry
            {
                Id = "claim:test",
                SpeakerId = speaker.ActorId,
                ClaimText = "The sample moved.",
                Line = "I saw it moved.",
                T = 420
            });

            var rows = StatementsApp.BuildRows(view);

            Assert.That(rows, Has.Count.EqualTo(1));
            Assert.That(rows[0], Does.Contain(speaker.Name));
            Assert.That(rows[0], Does.Not.Contain(speaker.ActorId));
        }

        [Test]
        public void CamnetShowsReelOverwriteCountdown()
        {
            var text = CamnetApp.FormatReel(
                new ReelStatus
                {
                    TFrom = 300,
                    TTo = 360,
                    OverwritesT = 720
                },
                480
            );

            Assert.That(text, Does.Contain("REC 05:00-06:00"));
            Assert.That(text, Does.Contain("OVERWRITE 240m"));
        }

        private static PlayerView LoadFixture()
        {
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/player_view_start.json")
            );
            return EnvelopeReader.Deserialize<PlayerView>(File.ReadAllText(path));
        }
    }
}
