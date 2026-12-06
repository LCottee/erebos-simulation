using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class StoreHost : MonoBehaviour
    {
        private readonly PlayerViewStore localStore = new();

        public PlayerViewStore Store =>
            GameSession.Current != null && GameSession.Current.IsLive
                ? GameSession.Current.Store
                : localStore;
    }
}
