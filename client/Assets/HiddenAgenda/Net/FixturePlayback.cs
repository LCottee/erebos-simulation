using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using HA.Core.Generated;
using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class FixturePlayback : MonoBehaviour
    {
        [SerializeField] private StoreHost storeHost;
        [SerializeField, Min(0f)] private float secondsPerEnvelope = 0.5f;
        [SerializeField] private bool autoReplay;

        public event Action<object> EnvelopeReceived;

        public void SetStoreHost(StoreHost host)
        {
            storeHost = host;
        }

        private IEnumerator Start()
        {
            if (GameSession.Current != null && GameSession.Current.IsLive)
            {
                yield break;
            }

            if (storeHost == null)
            {
                throw new InvalidOperationException("FixturePlayback requires a StoreHost.");
            }

            var fixtureDir = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client")
            );
            var start = EnvelopeReader.Deserialize<PlayerView>(
                File.ReadAllText(Path.Combine(fixtureDir, "player_view_start.json"))
            );
            storeHost.Store.Reset(start);
            if (autoReplay)
            {
                yield return ReplayStream();
            }
        }

        public void Replay()
        {
            StartCoroutine(ReplayStream());
        }

        private IEnumerator ReplayStream()
        {
            if (storeHost == null || storeHost.Store.View == null)
            {
                yield break;
            }
            var fixtureDir = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../fixtures/client")
            );
            foreach (var line in File.ReadAllLines(Path.Combine(fixtureDir, "stream.jsonl")))
            {
                yield return new WaitForSeconds(secondsPerEnvelope);
                var (header, payload) = EnvelopeReader.Read(line);
                if (!storeHost.Store.Accept(header.Seq))
                {
                    continue;
                }

                if (payload is ViewDelta delta)
                {
                    storeHost.Store.Apply(delta);
                }
                else
                {
                    EnvelopeReceived?.Invoke(payload);
                }
            }
        }
    }
}
