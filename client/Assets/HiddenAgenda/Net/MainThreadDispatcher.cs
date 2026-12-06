using System;
using System.Collections.Concurrent;
using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class MainThreadDispatcher : MonoBehaviour
    {
        private readonly ConcurrentQueue<Action> actions = new();

        public void Enqueue(Action action)
        {
            actions.Enqueue(action);
        }

        private void Update()
        {
            Drain();
        }

        public void Drain()
        {
            while (actions.TryDequeue(out var action))
            {
                action();
            }
        }
    }
}
