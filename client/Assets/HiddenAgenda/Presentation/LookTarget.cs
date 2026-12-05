using System;
using Unity.Cinemachine;
using UnityEngine;

namespace HiddenAgenda.Presentation
{
    [Serializable]
    public sealed class LookTarget
    {
        [SerializeField] private string targetName;
        [SerializeField] private CinemachineCamera camera;
        [SerializeField] private Collider hotspot;

        public string TargetName => targetName;
        public CinemachineCamera Camera => camera;
        public Collider Hotspot => hotspot;

        public LookTarget(string targetName, CinemachineCamera camera, Collider hotspot)
        {
            this.targetName = targetName;
            this.camera = camera;
            this.hotspot = hotspot;
        }
    }
}
