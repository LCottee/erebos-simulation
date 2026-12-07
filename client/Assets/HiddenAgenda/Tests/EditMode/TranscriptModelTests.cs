using System.IO;
using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using NUnit.Framework;
using UnityEngine;
using HiddenAgenda.UI;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class TranscriptModelTests
    {
        [Test]
        public void AuthoritativeLineReplacesStreamedTokens()
        {
            var model = new TranscriptModel();
            model.Token(Token("Hel"));
            model.Token(Token("lo"));

            model.Line(Line("Hello."));

            Assert.That(model.Entries, Has.Count.EqualTo(1));
            Assert.That(model.Entries[0].Text, Is.EqualTo("Hello."));
        }

        [Test]
        public void FixtureStreamYieldsTwoNpcLines()
        {
            var path = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client/stream.jsonl")
            );
            var model = new TranscriptModel();
            foreach (var json in File.ReadAllLines(path))
            {
                var (_, payload) = EnvelopeReader.Read(json);
                if (payload is DialogueTokenPayload token)
                {
                    model.Token(token);
                }
                else if (payload is DialogueLine line)
                {
                    model.Line(line);
                }
            }

            Assert.That(model.Entries.Count(entry =>
                entry.SpeakerId != "char:player" && !entry.Provisional
            ), Is.EqualTo(2));
        }

        [Test]
        public void PortraitSetFallsBackToNeutralForEveryExpression()
        {
            var portraits = ScriptableObject.CreateInstance<PortraitSet>();
            var neutral = Sprite.Create(
                Texture2D.whiteTexture,
                new Rect(0, 0, 1, 1),
                Vector2.zero
            );

            Assert.That(
                portraits.ConfigureActor("char:test", neutral),
                Is.True
            );
            foreach (var emotion in new[]
            {
                Emotion.Neutral,
                Emotion.Smile,
                Emotion.Frown,
                Emotion.Fear,
                Emotion.Anger,
                Emotion.Shock
            })
            {
                Assert.That(portraits.Find("char:test", emotion), Is.SameAs(neutral));
            }
            Assert.That(portraits.FindCorrupted("char:test"), Is.SameAs(neutral));
            Object.DestroyImmediate(neutral);
            Object.DestroyImmediate(portraits);
        }

        [Test]
        public void SuppliedPortraitSetIsCompleteForTheCast()
        {
            var set = UnityEditor.AssetDatabase.LoadAssetAtPath<PortraitSet>(
                "Assets/HiddenAgenda/UI/Conversation/PortraitSet.asset"
            );

            Assert.That(set, Is.Not.Null);
            foreach (var actor in new[]
            {
                "char:brandt",
                "char:hale",
                "char:okafor",
                "char:quinlan",
                "char:reyes",
                "char:vahl"
            })
            {
                Assert.That(set.IsComplete(actor), Is.True, actor);
                Assert.That(set.Find(actor, Emotion.Frown), Is.Not.Null, actor);
            }
        }

        private static DialogueTokenPayload Token(string text)
        {
            return new DialogueTokenPayload
            {
                ConversationId = "conversation:test",
                SpeakerId = "char:vahl",
                Index = 0,
                Token = text
            };
        }

        private static DialogueLine Line(string text)
        {
            return new DialogueLine
            {
                ConversationId = "conversation:test",
                SpeakerId = "char:vahl",
                Text = text,
                Channel = "in_person",
                Emotion = Emotion.Frown
            };
        }
    }
}
