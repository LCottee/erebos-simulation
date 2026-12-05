using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class StoreHost : MonoBehaviour
    {
        public PlayerViewStore Store { get; } = new();
    }
}
