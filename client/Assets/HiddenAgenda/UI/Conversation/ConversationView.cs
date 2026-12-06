using System;
using System.Linq;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.UIElements;
using HiddenAgenda.Net;

namespace HiddenAgenda.UI
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class ConversationView : MonoBehaviour
    {
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private VisualTreeAsset tree;
        [SerializeField] private StyleSheet styles;
        [SerializeField] private PortraitSet portraits;

        private readonly TranscriptModel transcript = new();
        private VisualElement root;
        private TextField input;
        private ConversationSlice open;

        public event Action<Affordance, string> SendRequested;
        public event Action<Affordance> EndRequested;
        public event Action<Affordance> ClarifyRequested;

        public void Configure(
            StoreHost host,
            VisualTreeAsset view,
            StyleSheet style,
            PortraitSet portraitSet
        )
        {
            storeHost = host;
            tree = view;
            styles = style;
            portraits = portraitSet;
        }

        private void Start()
        {
            var document = GetComponent<UIDocument>();
            document.visualTreeAsset = tree;
            root = document.rootVisualElement;
            root.styleSheets.Add(styles);
            input = root.Q<TextField>("player-input");
            root.Q<Button>("send").clicked += Send;
            root.Q<Button>("end").clicked += End;
            storeHost.Store.Changed += OnViewChanged;
            root.style.display = DisplayStyle.None;
            OnViewChanged(ViewSlice.Conversation);
            OnViewChanged(ViewSlice.Clock);
        }

        public void Observe(object payload)
        {
            switch (payload)
            {
                case DialogueTokenPayload token:
                    transcript.Token(token);
                    DrawTranscript();
                    break;
                case DialogueLine line:
                    transcript.Line(line);
                    if (line.Emotion.HasValue)
                    {
                        SetPortrait(line.SpeakerId, line.Emotion);
                    }
                    DrawTranscript();
                    break;
                case DialogueEmotionPayload emotion:
                    SetPortrait(emotion.SpeakerId, Enum.TryParse<Emotion>(
                        emotion.Emotion,
                        true,
                        out var parsed
                    ) ? parsed : Emotion.Neutral);
                    break;
            }
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (storeHost.Store.View == null)
            {
                return;
            }

            if (slice == ViewSlice.Conversation)
            {
                open = storeHost.Store.View.Conversation;
                root.style.display =
                    open == null ? DisplayStyle.None : DisplayStyle.Flex;
                if (open != null)
                {
                    transcript.Reset(open.Lines);
                    input.maxLength = (int)open.InputMaxChars;
                    root.Q<Label>("partner").text = open.PartnerName;
                    root.Q<Label>("patience").text =
                        open.PartnerPatience?.ToString().ToUpperInvariant() ?? "PATIENT";
                    root.Q<VisualElement>("portrait").style.display =
                        open.ShowPortrait ? DisplayStyle.Flex : DisplayStyle.None;
                    root.Q<Label>("waveform").style.display =
                        open.ShowPortrait ? DisplayStyle.None : DisplayStyle.Flex;
                    DrawTranscript();
                }
            }

            if (slice == ViewSlice.Clock && storeHost.Store.View != null)
            {
                root.Q<Label>("clock").text =
                    TimeFormat.Hhmm((int)storeHost.Store.View.Clock.T);
            }
        }

        private void DrawTranscript()
        {
            var list = root.Q<ScrollView>("transcript");
            list.Clear();
            foreach (var entry in transcript.Entries)
            {
                var line = new Label($"{entry.SpeakerId}: {entry.Text}");
                line.AddToClassList("line");
                list.Add(line);
                foreach (var takenAs in entry.TakenAs)
                {
                    var note = new Button(() => Clarify()) { text = takenAs };
                    note.AddToClassList("taken-as");
                    list.Add(note);
                }
            }
        }

        private void Send()
        {
            var action = Affordance("say");
            if (action != null && input.value.Length > 0)
            {
                SendRequested?.Invoke(action, input.value);
                input.value = string.Empty;
            }
        }

        private void End()
        {
            var action = Affordance("end_conversation");
            if (action != null)
            {
                EndRequested?.Invoke(action);
            }
        }

        private void Clarify()
        {
            var action = Affordance("clarify");
            if (action != null)
            {
                ClarifyRequested?.Invoke(action);
            }
        }

        private Affordance Affordance(string verb)
        {
            return storeHost.Store.View?.Affordances.FirstOrDefault(item =>
                item.Verb == verb &&
                (item.TargetId == null || item.TargetId == open?.PartnerId)
            );
        }

        private void SetPortrait(string actorId, Emotion? emotion)
        {
            var sprite = portraits?.Find(actorId, emotion);
            root.Q<VisualElement>("portrait").style.backgroundImage =
                sprite == null ? StyleKeyword.Null : new StyleBackground(sprite);
        }
    }
}
