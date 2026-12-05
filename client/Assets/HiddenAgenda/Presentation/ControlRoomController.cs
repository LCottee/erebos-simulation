using System.Collections.Generic;
using Unity.Cinemachine;
using UnityEngine;
using UnityEngine.InputSystem;

namespace HiddenAgenda.Presentation
{
    public sealed class ControlRoomController : MonoBehaviour
    {
        [SerializeField] private Camera sourceCamera;
        [SerializeField] private CinemachineCamera seatedCamera;
        [SerializeField] private List<LookTarget> targets = new();

        public bool IsSeated => activeTarget == null;
        private LookTarget activeTarget;

        public void SetSeatedCamera(Camera source, CinemachineCamera seated)
        {
            sourceCamera = source;
            seatedCamera = seated;
        }

        public void SetTargets(List<LookTarget> values)
        {
            targets = values;
        }

        private void Start()
        {
            ReturnToSeat();
        }

        private void Update()
        {
            var mouse = Mouse.current;
            if (mouse == null)
            {
                return;
            }

            if (mouse.rightButton.wasPressedThisFrame ||
                Keyboard.current?.escapeKey.wasPressedThisFrame == true)
            {
                ReturnToSeat();
                return;
            }

            if (!mouse.leftButton.wasPressedThisFrame)
            {
                return;
            }

            var ray = sourceCamera.ScreenPointToRay(mouse.position.ReadValue());
            if (!Physics.Raycast(ray, out var hit))
            {
                return;
            }

            foreach (var target in targets)
            {
                if (hit.collider == target.Hotspot)
                {
                    Activate(target);
                    return;
                }
            }
        }

        public void Activate(LookTarget target)
        {
            if (activeTarget == target)
            {
                ReturnToSeat();
                return;
            }

            activeTarget = target;
            seatedCamera.Priority = 10;
            foreach (var lookTarget in targets)
            {
                lookTarget.Camera.Priority =
                    lookTarget == activeTarget ? 20 : 10;
            }

            Debug.Log($"LOOK TARGET: {target.TargetName}");
        }

        public void ReturnToSeat()
        {
            activeTarget = null;
            seatedCamera.Priority = 20;
            foreach (var target in targets)
            {
                target.Camera.Priority = 10;
            }
        }
    }
}
