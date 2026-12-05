using System.IO;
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
