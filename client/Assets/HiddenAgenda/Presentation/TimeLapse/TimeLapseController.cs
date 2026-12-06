using System.Collections.Generic;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.InputSystem;

namespace HiddenAgenda.Presentation
{
    public sealed class TimeLapseController : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        private readonly List<LogLine> visibleLines = new();

        private TimeLapseQueue queue;
        private float lineInterval;
        private float elapsed;
        private bool running;
        private bool interrupted;

        public void Configure(ClientConfig values)
        {
            config = values;
            queue = new TimeLapseQueue(
                config.timelapseMinS,
                config.timelapseMaxS
            );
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
                    }
                    break;
                case ActionInterruptedPayload actionInterrupted:
                    if (queue.Interrupt(actionInterrupted))
                    {
                        interrupted = true;
                        Finish();
                    }
                    break;
            }
        }

        private void Update()
        {
            if (!running)
            {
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
        }

        private void Finish()
        {
            running = false;
            Application.targetFrameRate = config.frameCapInteractive;
            if (interrupted)
            {
                Debug.LogWarning("ACTION INTERRUPTED: KLAXON / RED SWEEP");
                return;
            }

            foreach (var line in queue.SkipArrived())
            {
                visibleLines.Add(line);
            }
        }

        private void OnGUI()
        {
            if (!running && visibleLines.Count == 0)
            {
                return;
            }

            var area = new Rect(20, Screen.height - 170, 620, 150);
            GUILayout.BeginArea(area, "TIMELAPSE");
            foreach (var line in visibleLines.GetRange(
                Mathf.Max(0, visibleLines.Count - 5),
                Mathf.Min(5, visibleLines.Count)
            ))
            {
                GUILayout.Label(
                    $"{TimeFormat.Hhmm((int)line.T)}  {line.Text}"
                );
            }
            GUILayout.EndArea();
        }
    }

}
