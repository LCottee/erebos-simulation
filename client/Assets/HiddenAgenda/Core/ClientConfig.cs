using UnityEngine;

namespace HiddenAgenda
{
    [CreateAssetMenu(
        fileName = "ClientConfig",
        menuName = "Hidden Agenda/Client Config"
    )]
    public sealed class ClientConfig : ScriptableObject
    {
        [Min(0f)] public float healthTimeoutS = 120f;
        [Min(0f)] public float healthRequestTimeoutS = 2f;
        [Min(0f)] public float healthPollS = 0.25f;
        [Min(0f)] public float modelLoadTimeoutS = 120f;
        [Min(0f)] public float shutdownGraceS = 5f;
        [Min(1)] public int frameCapInteractive = 60;
        [Min(1)] public int frameCapWaiting = 30;
        [Min(1)] public int maxFeedCameras = 4;
        [Min(1)] public int feedWidth = 320;
        [Min(1)] public int feedHeight = 240;
        [Min(0f)] public float timelapseMinS = 1f;
        [Min(0f)] public float timelapseMaxS = 3f;
        [Min(0f)] public float timelapseHoldS = 1.5f;
        [Min(1f)] public float interruptToneHz = 660f;
        [Min(0f)] public float interruptToneS = 0.45f;
        [Min(1)] public int playerTextMax = 400;
        [Min(0f)] public float headYawMax = 3f;
        [Min(0f)] public float headPitchMax = 2f;
    }
}
