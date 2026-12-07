using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.SceneManagement;
using HA.Core.Generated;

namespace HiddenAgenda.Net
{
    public sealed class BootController : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        [SerializeField] private string statusText = "INITIALISING STATION SYSTEMS";

        private BackendProcess backend;

        public string StatusText => statusText;

        private IEnumerator Start()
        {
            if (config == null)
            {
                throw new InvalidOperationException("BootController requires ClientConfig.");
            }

            backend = new BackendProcess(config);
            try
            {
                backend.Launch();
            }
            catch (BackendBootException exception)
            {
                statusText = exception.Message;
                yield break;
            }

            var healthDeadline = Time.realtimeSinceStartup + config.healthTimeoutS;
            while (Time.realtimeSinceStartup < healthDeadline)
            {
                using var request = UnityWebRequest.Get(
                    new Uri(backend.BaseUrl, "v1/health").ToString()
                );
                request.timeout = Mathf.Max(1, (int)config.healthRequestTimeoutS);
                request.SetRequestHeader("Authorization", $"Bearer {backend.Token}");
                request.SetRequestHeader("X-HA-Protocol", "1");
                yield return request.SendWebRequest();
                if (request.result == UnityWebRequest.Result.Success)
                {
                    var health = EnvelopeReader.Deserialize<Health>(
                        request.downloadHandler.text
                    );
                    if (health.Status == HealthStatus.Ready)
                    {
                        if (health.Llama.Status == LlamaStatusStatus.Missing)
                        {
                            statusText = BackendProcess.PayloadMissing;
                            yield break;
                        }
                        if (health.Llama.Status == LlamaStatusStatus.Error)
                        {
                            statusText = BackendProcess.PayloadFailedIntegrity;
                            yield break;
                        }
                        if (health.Llama.Status == LlamaStatusStatus.Ready)
                        {
                            yield return StartSession();
                            yield break;
                        }
                        statusText = BackendProcess.BringingSystemsOnline;
                    }
                }

                yield return new WaitForSeconds(config.healthPollS);
            }

            statusText = "BACKEND START TIMED OUT";
        }

        private IEnumerator StartSession()
        {
            var session = GameObject.FindAnyObjectByType<GameSession>();
            if (session == null)
            {
                var root = new GameObject("Game Session");
                session = root.AddComponent<GameSession>();
            }
            session.Initialize(backend);
            SceneManager.LoadScene("MainMenu");
            yield break;
        }

        private async void OnApplicationQuit()
        {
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
