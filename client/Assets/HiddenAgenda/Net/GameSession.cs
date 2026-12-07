using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using HA.Core.Generated;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace HiddenAgenda.Net
{
    public sealed class GameSession : MonoBehaviour
    {
        public static GameSession Current { get; private set; }

        private BackendProcess backend;
        private MainThreadDispatcher dispatcher;
        private EventStream stream;
        private CancellationTokenSource streamLifetime;

        public BackendClient Client => backend?.Client;
        public Uri BaseUrl => backend?.BaseUrl;
        public string Token => backend?.Token;
        public PlayerViewStore Store { get; } = new();
        public string RunId { get; private set; }
        public string SelectedCamera { get; private set; }
        public bool IsLive => backend != null;

        public event Action<RunReadyPayload> RunReady;
        public event Action<RunEndedPayload> RunEnded;
        public event Action<object> EnvelopeReceived;

        public void Dispatch(string json)
        {
            stream?.Dispatch(json);
        }

        public void SelectFeed(string cameraId)
        {
            SelectedCamera = cameraId;
            FeedSelectionChanged?.Invoke();
        }

        public event System.Action FeedSelectionChanged;

        public void Initialize(BackendProcess process)
        {
            backend = process;
            dispatcher ??= GetComponent<MainThreadDispatcher>();
            if (dispatcher == null)
            {
                dispatcher = gameObject.AddComponent<MainThreadDispatcher>();
            }
            Store.Changed += OnViewChanged;
        }

        public async Task<IReadOnlyList<RunMeta>> ListRuns(
            CancellationToken cancellationToken = default
        )
        {
            return (await Client.ListRuns(cancellationToken)).Runs;
        }

        public async Task StartNewRun(
            string playerName,
            long? seed,
            CancellationToken cancellationToken = default
        )
        {
            var created = await Client.CreateRun(
                new CreateRun
                {
                    PlayerName = playerName,
                    Seed = seed,
                    AbandonActive = true
                },
                cancellationToken
            );
            await Connect(created.RunId, cancellationToken);
        }

        public async Task ContinueRun(
            string runId,
            CancellationToken cancellationToken = default
        )
        {
            var view = await Client.Resume(runId, cancellationToken);
            RunId = runId;
            Store.Reset(view);
            await ConnectStream(cancellationToken);
        }

        public async Task Shutdown()
        {
            streamLifetime?.Cancel();
            streamLifetime?.Dispose();
            streamLifetime = null;
            if (backend != null)
            {
                await backend.ShutdownAsync();
            }
        }

        private async Task Connect(
            string runId,
            CancellationToken cancellationToken
        )
        {
            RunId = runId;
            await ConnectStream(cancellationToken);
        }

        private Task ConnectStream(CancellationToken cancellationToken)
        {
            streamLifetime?.Cancel();
            streamLifetime?.Dispose();
            streamLifetime = CancellationTokenSource.CreateLinkedTokenSource(
                cancellationToken
            );
            stream = new EventStream(
                backend.BaseUrl,
                backend.Token,
                Client,
                Store,
                dispatcher
            );
            stream.EnvelopeReceived += Observe;
            return Task.Run(() => stream.ConnectAsync(
                RunId,
                streamLifetime.Token
            ).ContinueWith(task =>
            {
                if (task.Exception != null)
                {
                    Debug.LogException(task.Exception.InnerException);
                }
            }));
        }

        private void Observe(object payload)
        {
            EnvelopeReceived?.Invoke(payload);
            switch (payload)
            {
                case RunReadyPayload ready:
                    RunReady?.Invoke(ready);
                    SceneManager.LoadScene("ControlRoom");
                    break;
                case RunEndedPayload ended:
                    RunEnded?.Invoke(ended);
                    SceneManager.LoadScene("Debrief");
                    break;
            }
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (slice != ViewSlice.Me || Store.View?.Me == null)
            {
                return;
            }

            var location = Store.View.Me.Location;
            var body = location.StartsWith("loc:", StringComparison.Ordinal)
                ? location.Substring(4)
                : location;
            var words = body.Split('_');
            var sceneName = string.Empty;
            foreach (var word in words)
            {
                if (word.Length > 0)
                {
                    sceneName += char.ToUpperInvariant(word[0]) + word.Substring(1);
                }
            }

            var current = SceneManager.GetActiveScene().name;
            if (Application.CanStreamedLevelBeLoaded(sceneName) &&
                current != sceneName)
            {
                SceneManager.LoadScene(sceneName);
            }
            else if (current == "LabB" && sceneName != "LabB")
            {
                SceneManager.LoadScene("ControlRoom");
            }
        }

        private void Awake()
        {
            if (Current != null && Current != this)
            {
                Destroy(gameObject);
                return;
            }

            Current = this;
            DontDestroyOnLoad(gameObject);
        }

        private async void OnApplicationQuit()
        {
            await Shutdown();
        }
    }
}
