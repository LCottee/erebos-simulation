using System;
using System.Collections.Generic;
using HA.Core.Generated;

namespace HiddenAgenda.Presentation
{
    public sealed class TimeLapseQueue
    {
        private readonly float minimumSeconds;
        private readonly float maximumSeconds;
        private readonly Queue<LogLine> arrived = new();

        public string ActionId { get; private set; }
        public bool Open { get; private set; }
        public bool Interrupted { get; private set; }
        public int ArrivedCount => arrived.Count;

        public TimeLapseQueue(float minimumSeconds, float maximumSeconds)
        {
            this.minimumSeconds = minimumSeconds;
            this.maximumSeconds = maximumSeconds;
        }

        public void Start(ActionAcceptedPayload accepted)
        {
            ActionId = accepted.ActionId;
            Open = true;
            Interrupted = false;
            arrived.Clear();
        }

        public void Enqueue(LogLine line)
        {
            if (Open)
            {
                arrived.Enqueue(line);
            }
        }

        public bool Complete(ActionCompletedPayload completed)
        {
            if (!Open || completed.ActionId != ActionId)
            {
                return false;
            }

            Open = false;
            return true;
        }

        public bool Interrupt(ActionInterruptedPayload interrupted)
        {
            if (!Open || interrupted.ActionId != ActionId)
            {
                return false;
            }

            Interrupted = true;
            Open = false;
            arrived.Clear();
            return true;
        }

        public float DurationSeconds =>
            Math.Clamp(arrived.Count * 0.25f, minimumSeconds, maximumSeconds);

        public LogLine Dequeue()
        {
            return arrived.Count == 0 ? null : arrived.Dequeue();
        }

        public List<LogLine> SkipArrived()
        {
            var skipped = new List<LogLine>();
            while (arrived.Count > 0)
            {
                skipped.Add(arrived.Dequeue());
            }

            return skipped;
        }
    }
}
