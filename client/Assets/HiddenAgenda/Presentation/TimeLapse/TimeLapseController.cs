using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;
using HiddenAgenda.Net;

namespace HiddenAgenda.Presentation
{
    [RequireComponent(typeof(UIDocument))]
    [RequireComponent(typeof(AudioSource))]
    public sealed class TimeLapseController : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        private readonly List<LogLine> visibleLines = new();

        private TimeLapseQueue queue;
        private float lineInterval;
        private float elapsed;
        private bool running;
        private bool interrupted;
        private StoreHost storeHost;
        private UIDocument document;
        private AudioSource audioSource;
        private VisualElement root;
        private Label headline;
        private Label clock;
        private Label message;
        private ScrollView lines;
        private VisualElement redSweep;
        private VisualElement blackout;
        private float holdUntil;
        private float sweep;

        public void Configure(ClientConfig values)
        {
            config = values;
            queue = new TimeLapseQueue(
                config.timelapseMinS,
                config.timelapseMaxS
            );
            storeHost = Object.FindAnyObjectByType<StoreHost>();
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
                storeHost.Store.Changed += OnViewChanged;
            }
            BuildOverlay();
        }

        public void Observe(object payload)
        {
            if (queue == null)
            {
                Configure(config);
            }

            switch (payload)
            {
                case ActionAcceptedPayload accepted:
                    queue.Start(accepted);
                    Begin();
                    break;
                case LogLine line:
                    if (!running)
                    {
                        visibleLines.Add(line);
                        break;
                    }
                    queue.Enqueue(line);
                    lineInterval = queue.DurationSeconds /
                        Mathf.Max(1, queue.ArrivedCount);
                    break;
                case ActionCompletedPayload completed:
                    if (queue.Complete(completed))
                    {
                        Finish();
                        break;
                    }
                    break;
                case ActionInterruptedPayload actionInterrupted:
                    if (queue.Interrupt(actionInterrupted))
                    {
                        interrupted = true;
                        message.text = actionInterrupted.Alert?.Text ??
                            "ACTION INTERRUPTED";
                        PlayKlaxon();
                        FocusAlertCamera(actionInterrupted.Alert);
                        Finish();
                    }
                    break;
            }
        }

        private void Update()
        {
            if (!running)
            {
                if (holdUntil <= Time.unscaledTime)
                {
                    Draw();
                }
                else
                {
                    Draw();
                }
                return;
            }

            if (Mouse.current?.leftButton.wasPressedThisFrame == true ||
                Keyboard.current?.spaceKey.wasPressedThisFrame == true)
            {
                foreach (var line in queue.SkipArrived())
                {
                    visibleLines.Add(line);
                }
            }

            elapsed += Time.unscaledDeltaTime;
            if (elapsed >= lineInterval && queue.ArrivedCount > 0)
            {
                visibleLines.Add(queue.Dequeue());
                elapsed = 0f;
            }
            Draw();
        }

        private void Begin()
        {
            running = true;
            interrupted = false;
            visibleLines.Clear();
            elapsed = 0f;
            lineInterval = queue.DurationSeconds /
                Mathf.Max(1, queue.ArrivedCount);
            Application.targetFrameRate = config.frameCapWaiting;
            message.text = "WAITING FOR STATION  //  CLOCK ADVANCING";
            holdUntil = 0f;
            Draw();
        }

        private void Finish()
        {
            running = false;
            Application.targetFrameRate = config.frameCapInteractive;
            if (interrupted)
            {
                redSweep.style.display = DisplayStyle.Flex;
                sweep = 0f;
                holdUntil = Time.unscaledTime + config.timelapseHoldS;
                Draw();
                return;
            }

            foreach (var line in queue.SkipArrived())
            {
                visibleLines.Add(line);
            }
            holdUntil = Time.unscaledTime + config.timelapseHoldS;
            Draw();
        }

        private void BuildOverlay()
        {
            document = GetComponent<UIDocument>();
            if (document.panelSettings == null)
            {
                document.panelSettings = ScriptableObject.CreateInstance<PanelSettings>();
            }
            root = document.rootVisualElement;
            root.Clear();
            root.style.position = Position.Absolute;
            root.style.left = 0f;
            root.style.right = 0f;
            root.style.top = 0f;
            root.style.bottom = 0f;
            root.pickingMode = PickingMode.Ignore;
            headline = new Label();
            headline.style.color = new Color(0.88f, 0.63f, 0.25f);
            headline.style.fontSize = 22f;
            clock = new Label();
            clock.style.color = new Color(0.5f, 0.75f, 0.56f);
            message = new Label();
            message.style.color = new Color(0.79f, 0.84f, 0.81f);
            message.style.whiteSpace = WhiteSpace.Normal;
            lines = new ScrollView();
            var panel = new VisualElement();
            panel.style.position = Position.Absolute;
            panel.style.left = 28f;
            panel.style.right = 28f;
            panel.style.bottom = 24f;
            panel.style.minHeight = 110f;
            panel.style.paddingLeft = 14f;
            panel.style.paddingRight = 14f;
            panel.style.paddingTop = 10f;
            panel.style.paddingBottom = 10f;
            panel.style.backgroundColor = new Color(0.027f, 0.031f, 0.039f, 0.94f);
            panel.Add(headline);
            panel.Add(clock);
            panel.Add(message);
            panel.Add(lines);
            redSweep = new VisualElement();
            redSweep.style.position = Position.Absolute;
            redSweep.style.top = 0f;
            redSweep.style.bottom = 0f;
            redSweep.style.width = 180f;
            redSweep.style.backgroundColor = new Color(0.76f, 0.12f, 0.08f, 0.18f);
            redSweep.style.display = DisplayStyle.None;
            blackout = new VisualElement();
            blackout.style.position = Position.Absolute;
            blackout.style.left = 0f;
            blackout.style.right = 0f;
            blackout.style.top = 0f;
            blackout.style.bottom = 0f;
            blackout.style.backgroundColor = new Color(0f, 0f, 0f, 0.88f);
            blackout.style.display = DisplayStyle.None;
            root.Add(blackout);
            root.Add(redSweep);
            root.Add(panel);
            root.style.display = DisplayStyle.None;
            audioSource = GetComponent<AudioSource>();
            OnViewChanged(ViewSlice.Me);
        }

        private void Draw()
        {
            if (root == null)
            {
                return;
            }
            var waiting = IsWaiting();
            var incapacitated = IsIncapacitated();
            var visible = running || holdUntil > Time.unscaledTime || waiting;
            root.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;
            if (!visible)
            {
                redSweep.style.display = DisplayStyle.None;
                blackout.style.display = DisplayStyle.None;
                return;
            }
            blackout.style.display = incapacitated
                ? DisplayStyle.Flex
                : DisplayStyle.None;
            headline.text = interrupted
                ? "ACTION INTERRUPTED"
                : incapacitated
                    ? "UNCONSCIOUS // AUDIO ONLY"
                : waiting
                    ? "STATION PROCESSING"
                    : "TIME-LAPSE";
            var view = storeHost?.Store?.View;
            clock.text = view?.Clock == null
                ? "CLOCK LINK LOST"
                : $"TIME // {TimeFormat.Hhmm((int)view.Clock.T)}";
            if (!running && !interrupted && waiting)
            {
                message.text = incapacitated
                    ? "RECOVERING  //  ONLY HEARD EVENTS ARE AVAILABLE"
                    : "NO COMMANDS  //  WAITING FOR THE STATION TO ADVANCE";
            }
            lines.Clear();
            var start = Mathf.Max(0, visibleLines.Count - 5);
            for (var index = start; index < visibleLines.Count; index++)
            {
                var line = visibleLines[index];
                var label = new Label(
                    $"{TimeFormat.Hhmm((int)line.T)}  {line.Text}"
                );
                label.style.whiteSpace = WhiteSpace.Normal;
                lines.Add(label);
            }
            if (redSweep.style.display == DisplayStyle.Flex)
            {
                sweep += Time.unscaledDeltaTime;
                redSweep.style.left = Mathf.Lerp(
                    -200f,
                    Screen.width + 40f,
                    sweep / Mathf.Max(0.1f, config.timelapseHoldS)
                );
            }
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (slice == ViewSlice.Me || slice == ViewSlice.Clock ||
                slice == ViewSlice.Mode || slice == ViewSlice.Affordances)
            {
                Draw();
            }
        }

        private bool IsWaiting()
        {
            var view = storeHost?.Store?.View;
            return view != null &&
                view.Mode == Mode.Resolving &&
                (view.Affordances == null || view.Affordances.Count == 0);
        }

        private bool IsIncapacitated()
        {
            var status = storeHost?.Store?.View?.Me?.Status;
            return status == "incapacitated" || status == "critical";
        }

        private void FocusAlertCamera(Alert alert)
        {
            var view = storeHost?.Store?.View;
            var presence = view?.Occupancy?.FirstOrDefault(item =>
                item.ActorId == alert?.ActorId && item.Live
            );
            if (presence == null)
            {
                return;
            }
            var feed = view.Feeds?.FirstOrDefault(item =>
                item.Location == presence.Location && item.Online
            );
            if (feed != null)
            {
                GameSession.Current?.SelectFeed(feed.Camera);
            }
        }

        private void PlayKlaxon()
        {
            var samples = Mathf.CeilToInt(
                AudioSettings.outputSampleRate * config.interruptToneS
            );
            var clip = AudioClip.Create(
                "Interrupt tone",
                samples,
                1,
                AudioSettings.outputSampleRate,
                false
            );
            var data = new float[samples];
            for (var index = 0; index < samples; index++)
            {
                var time = (float)index / AudioSettings.outputSampleRate;
                data[index] = Mathf.Sign(
                    Mathf.Sin(2f * Mathf.PI * config.interruptToneHz * time)
                ) * 0.12f;
            }
            clip.SetData(data, 0);
            audioSource.PlayOneShot(clip);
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
