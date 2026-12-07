using HiddenAgenda.Net;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace HiddenAgenda.Dev
{
    public static class DevSessionBridge
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Register()
        {
            SceneManager.sceneLoaded += (_, _) => Connect();
            Connect();
        }

        private static void Connect()
        {
            var session = GameSession.Current;
            if (session == null ||
                !session.IsLive ||
                string.IsNullOrEmpty(session.RunId))
            {
                return;
            }
            var existing = Object.FindAnyObjectByType<GodView>();
            if (existing != null)
            {
                return;
            }
            var root = new GameObject("God View [DEV]");
            root.AddComponent<UIDocument>();
            var view = root.AddComponent<GodView>();
            view.Connect(session.BaseUrl, session.Token, session.RunId);
            Object.DontDestroyOnLoad(root);
        }
    }
}
