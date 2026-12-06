using System;
using System.Threading;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace HiddenAgenda.Net
{
    public sealed class BootController : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        [SerializeField] private string statusText = "INITIALISING STATION SYSTEMS";

        private BackendProcess backend;
        private CancellationTokenSource lifetime;

        public string StatusText => statusText;

        private async void Start()
        {
            if (config == null)
            {
                throw new InvalidOperationException("BootController requires ClientConfig.");
            }

            backend = new BackendProcess(config);
            lifetime = new CancellationTokenSource();
            try
            {
                var failure = await backend.StartAsync(lifetime.Token);
                if (failure != null)
                {
                    statusText = failure;
                    return;
                }

                var session = GameObject.FindAnyObjectByType<GameSession>();
                if (session == null)
                {
                    var root = new GameObject("Game Session");
                    session = root.AddComponent<GameSession>();
                }
                session.Initialize(backend);
                SceneManager.LoadScene("MainMenu");
            }
            catch (BackendBootException exception)
            {
                statusText = exception.Message;
            }
        }

        private async void OnApplicationQuit()
        {
            lifetime?.Cancel();
            if (backend != null)
            {
                await backend.ShutdownAsync();
            }
        }

        private void OnGUI()
        {
            var style = new GUIStyle(GUI.skin.label)
            {
                alignment = TextAnchor.MiddleCenter,
                fontSize = 18
            };
            style.normal.textColor = new Color(0.5f, 0.75f, 0.56f);
            GUI.Label(
                new Rect(0f, Screen.height * 0.42f, Screen.width, 80f),
                statusText,
                style
            );
        }
    }
}
