using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;

namespace HiddenAgenda.UI
{
    public sealed class TranscriptEntry
    {
        public string SpeakerId { get; }
        public string Text { get; private set; }
        public Emotion? Emotion { get; private set; }
        public IReadOnlyList<string> TakenAs { get; private set; }
        public bool Provisional { get; private set; }

        public TranscriptEntry(DialogueLine line, bool provisional)
        {
            SpeakerId = line.SpeakerId;
            Text = line.Text;
            Emotion = line.Emotion;
            TakenAs = line.TakenAs ?? new List<string>();
            Provisional = provisional;
        }

        public void Append(string token)
        {
            Text += token;
        }

        public void Replace(DialogueLine line)
        {
            Text = line.Text;
            Emotion = line.Emotion;
            TakenAs = line.TakenAs ?? new List<string>();
            Provisional = false;
        }
    }

    public sealed class TranscriptModel
    {
        public List<TranscriptEntry> Entries { get; } = new();

        public void Reset(IEnumerable<DialogueLine> lines)
        {
            Entries.Clear();
            foreach (var line in lines)
            {
                Entries.Add(new TranscriptEntry(line, false));
            }
        }

        public void Token(DialogueTokenPayload payload)
        {
            var entry = Entries.LastOrDefault(item =>
                item.Provisional && item.SpeakerId == payload.SpeakerId
            );
            if (entry == null)
            {
                entry = new TranscriptEntry(
                    new DialogueLine
                    {
                        ConversationId = payload.ConversationId,
                        SpeakerId = payload.SpeakerId,
                        Text = string.Empty,
                        Channel = "stream"
                    },
                    true
                );
                Entries.Add(entry);
            }

            entry.Append(payload.Token);
        }

        public void Line(DialogueLine line)
        {
            var entry = Entries.LastOrDefault(item =>
                item.Provisional && item.SpeakerId == line.SpeakerId
            );
            if (entry != null)
            {
                entry.Replace(line);
                return;
            }

            Entries.Add(new TranscriptEntry(line, false));
        }
    }
}
