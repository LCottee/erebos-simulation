using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using HA.Core.Generated;
using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class MainMenuController : MonoBehaviour
    {
        private string playerName = "Ash";
        private string seedText = "3";
        private string status = "READY";
        private IReadOnlyList<RunMeta> runs = Array.Empty<RunMeta>();
        private CancellationTokenSource lifetime;
        private bool busy;

        private async void Start()
        {
            lifetime = new CancellationTokenSource();
            try
            {
                runs = await GameSession.Current.ListRuns(lifetime.Token);
            }
            catch (BackendError error)
            {
                status = error.Message;
            }
        }

        private void OnGUI()
        {
            var area = new Rect(
                Screen.width * 0.25f,
                Screen.height * 0.2f,
                Screen.width * 0.5f,
                Screen.height * 0.65f
            );
            GUILayout.BeginArea(area, "HIDDEN AGENDA // OPERATIONS");
            GUILayout.Label(status);
            GUILayout.Label("OPERATOR NAME");
            playerName = GUILayout.TextField(playerName, 32);
            GUILayout.Label("SEED (blank for random)");
            seedText = GUILayout.TextField(seedText, 20);
            GUI.enabled = !busy;
            if (GUILayout.Button("BEGIN NEW RUN"))
            {
                _ = BeginNewRun();
            }
            var active = runs.FirstOrDefault(run => run.Status == RunMetaStatus.Active);
            if (active != null && GUILayout.Button(
                $"CONTINUE {active.PlayerName} // {TimeFormat.Hhmm((int)active.T)}"
            ))
            {
                _ = Continue(active.RunId);
            }
            GUI.enabled = true;
            GUILayout.EndArea();
        }

        private async System.Threading.Tasks.Task BeginNewRun()
        {
            busy = true;
            status = "GENERATING SCENARIO";
            try
            {
                long? seed = null;
                if (!string.IsNullOrWhiteSpace(seedText))
                {
                    seed = long.Parse(seedText);
                }
                await GameSession.Current.StartNewRun(
                    playerName,
                    seed,
                    lifetime.Token
                );
            }
            catch (BackendError error)
            {
                status = error.Message;
                busy = false;
            }
            catch (FormatException)
            {
                status = "SEED MUST BE A NUMBER";
                busy = false;
            }
        }

        private async System.Threading.Tasks.Task Continue(string runId)
        {
            busy = true;
            status = "RESUMING RUN";
            try
            {
                await GameSession.Current.ContinueRun(runId, lifetime.Token);
                UnityEngine.SceneManagement.SceneManager.LoadScene("ControlRoom");
            }
            catch (BackendError error)
            {
                status = error.Message;
                busy = false;
            }
        }

        private void OnDestroy()
        {
            lifetime?.Cancel();
            lifetime?.Dispose();
        }
    }
}
