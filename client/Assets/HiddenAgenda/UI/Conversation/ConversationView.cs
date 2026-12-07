using System;
using System.Collections;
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
        [SerializeField] private PortraitPresenter portraitPresenter;

        private readonly TranscriptModel transcript = new();
        private VisualElement root;
        private TextField input;
        private ConversationSlice open;
        private bool wasOpen;
        private string closingPartner;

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
            if (portraitPresenter == null)
            {
                portraitPresenter = GetComponent<PortraitPresenter>();
            }
            if (portraitPresenter == null)
            {
                var spritePresenter =
                    gameObject.AddComponent<SpritePortraitPresenter>();
                spritePresenter.Configure(portraits);
                portraitPresenter = spritePresenter;
            }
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
            input.RegisterCallback<KeyDownEvent>(OnInputKey);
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
                if (open != null)
                {
                    StopAllCoroutines();
                    wasOpen = true;
                    closingPartner = open.PartnerName;
                    root.style.display = DisplayStyle.Flex;
                    transcript.Reset(open.Lines);
                    input.maxLength = (int)open.InputMaxChars;
                    root.Q<Label>("partner").text = open.PartnerName;
                    root.Q<Label>("patience").text =
                        open.PartnerPatience?.ToString().ToUpperInvariant() ?? "PATIENT";
                    var portraitAngle =
                        open.PartnerPatience == PartnerPatience.Leaving
                            ? 18f
                            : open.PartnerPatience == PartnerPatience.Short ? 7f : 0f;
                    root.Q<VisualElement>("portrait").style.rotate =
                        new Rotate(Angle.Degrees(portraitAngle));
                    root.Q<VisualElement>("portrait").style.display =
                        open.ShowPortrait ? DisplayStyle.Flex : DisplayStyle.None;
                    root.Q<Label>("waveform").style.display =
                        open.ShowPortrait ? DisplayStyle.None : DisplayStyle.Flex;
                    root.Q<Label>("cost").text = CostText();
                    root.Q<VisualElement>("input-row").style.display =
                        DisplayStyle.Flex;
                    SetPortrait(open.PartnerId, Emotion.Neutral);
                    DrawTranscript();
                }
                else if (wasOpen)
                {
                    root.style.display = DisplayStyle.Flex;
                    root.Q<VisualElement>("input-row").style.display =
                        DisplayStyle.None;
                    DrawExitNote();
                    wasOpen = false;
                    StartCoroutine(HideAfterExit());
                }
                else
                {
                    root.style.display = DisplayStyle.None;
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
                line.text = $"{DisplayName(entry.SpeakerId)}: {entry.Text}";
                line.AddToClassList("line");
                list.Add(line);
                foreach (var takenAs in entry.TakenAs)
                {
                    var note = new Button(() => Clarify()) { text = takenAs };
                    note.AddToClassList("taken-as");
                    list.Add(note);
                }
            }
            var commitments = storeHost.Store.View?.Me?.Commitments?.Where(item =>
                item.CreditorId == open?.PartnerId ||
                item.DebtorId == open?.PartnerId
            );
            if (commitments != null)
            {
                foreach (var commitment in commitments)
                {
                    var due = commitment.DueT.HasValue
                        ? "DUE " + TimeFormat.Hhmm((int)commitment.DueT.Value)
                        : "NO DUE TIME";
                    var stamp = new Label(
                        $"PROMISE // {commitment.Text}  {due}"
                    );
                    stamp.AddToClassList("taken-as");
                    list.Add(stamp);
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
            if (portraits != null && sprite == null)
            {
                sprite = portraits.FindCorrupted(actorId);
            }
            var portrait = root.Q<VisualElement>("portrait");
            portrait.Clear();
            portrait.style.backgroundImage =
                sprite == null ? StyleKeyword.Null : new StyleBackground(sprite);
            if (portraitPresenter != null)
            {
                portraitPresenter.Show(portrait, actorId, emotion);
            }
            portrait.style.backgroundColor = emotion switch
            {
                Emotion.Fear => new Color(0.18f, 0.22f, 0.24f),
                Emotion.Frown => new Color(0.2f, 0.18f, 0.16f),
                Emotion.Anger => new Color(0.28f, 0.09f, 0.07f),
                Emotion.Shock => new Color(0.2f, 0.24f, 0.3f),
                _ => new Color(0.06f, 0.07f, 0.08f)
            };
            if (sprite == null && portrait.childCount == 0)
            {
                var label = new Label(DisplayName(actorId));
                label.style.color = new Color(0.5f, 0.75f, 0.56f);
                label.style.whiteSpace = WhiteSpace.Normal;
                label.style.unityTextAlign = TextAnchor.MiddleCenter;
                label.style.flexGrow = 1;
                portrait.Add(label);
            }
        }

        private string DisplayName(string actorId)
        {
            var view = storeHost.Store.View;
            if (actorId == view?.Me?.Id)
            {
                return view.Me.Name;
            }
            return view?.Dossiers.FirstOrDefault(item =>
                item.ActorId == actorId
            )?.Name ?? actorId;
        }

        private string CostText()
        {
            var say = Affordance("say");
            var minutes = say?.Cost?.Minutes;
            return minutes.HasValue
                ? $"+{minutes.Value} MIN / EXCHANGE"
                : "NO SAY AFFORDANCE";
        }

        private void DrawExitNote()
        {
            var note = new Label(
                $"{closingPartner} has had enough of your questions for now."
            );
            note.AddToClassList("line");
            root.Q<ScrollView>("transcript").Add(note);
        }

        private IEnumerator HideAfterExit()
        {
            yield return new WaitForSecondsRealtime(1.5f);
            if (open == null)
            {
                root.style.display = DisplayStyle.None;
            }
        }

        private void OnInputKey(KeyDownEvent key)
        {
            if (key.keyCode == KeyCode.Return &&
                key.modifiers != EventModifiers.Shift)
            {
                key.StopPropagation();
                Send();
            }
        }

        private void OnDestroy()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
            }
        }
    }
}
