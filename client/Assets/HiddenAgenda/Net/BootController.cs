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
    }
}
