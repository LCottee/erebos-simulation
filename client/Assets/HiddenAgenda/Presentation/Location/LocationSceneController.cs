using System.Collections.Generic;
using Unity.Cinemachine;
using UnityEngine;
using UnityEngine.InputSystem;

namespace HiddenAgenda.Presentation
{
    public sealed class LocationSceneController : MonoBehaviour
    {
        [SerializeField] private Camera raycastCamera;
        [SerializeField] private List<CinemachineCamera> shots = new();

        private int activeShot;
        private Hotspot hovered;

        public void Configure(Camera source, List<CinemachineCamera> values)
        {
            raycastCamera = source;
            shots = values;
            Select(0);
        }

        private void Update()
        {
            var keyboard = Keyboard.current;
            if (keyboard?.leftArrowKey.wasPressedThisFrame == true)
            {
                Select(activeShot - 1);
            }
            else if (keyboard?.rightArrowKey.wasPressedThisFrame == true)
            {
                Select(activeShot + 1);
            }

            var mouse = Mouse.current;
            if (mouse == null)
            {
                return;
            }

            var ray = raycastCamera.ScreenPointToRay(mouse.position.ReadValue());
            Hotspot next = null;
            if (Physics.Raycast(ray, out var hit))
            {
                next = hit.collider.GetComponent<Hotspot>();
            }

            if (next != hovered)
            {
                hovered?.SetHovered(false);
                hovered = next;
                hovered?.SetHovered(true);
            }

            if (mouse.leftButton.wasPressedThisFrame)
            {
                hovered?.Click();
            }
        }

        private void Select(int index)
        {
            if (shots.Count == 0)
            {
                return;
            }

            activeShot = (index + shots.Count) % shots.Count;
            for (var shotIndex = 0; shotIndex < shots.Count; shotIndex++)
            {
                shots[shotIndex].Priority = shotIndex == activeShot ? 20 : 10;
            }
        }
    }
}
