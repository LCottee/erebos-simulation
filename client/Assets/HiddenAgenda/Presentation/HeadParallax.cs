using UnityEngine;
using UnityEngine.InputSystem;

namespace HiddenAgenda.Presentation
{
    public sealed class HeadParallax : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        [SerializeField] private ControlRoomController controller;

        private Quaternion baseRotation;

        private void Awake()
        {
            baseRotation = transform.localRotation;
        }

        public void Configure(ClientConfig values, ControlRoomController room)
        {
            config = values;
            controller = room;
        }

        private void Update()
        {
            var mouse = Mouse.current;
            if (config == null || controller == null || mouse == null || !controller.IsSeated)
            {
                transform.localRotation = baseRotation;
                return;
            }

            var position = mouse.position.ReadValue();
            var x = Mathf.Clamp(position.x / Screen.width * 2f - 1f, -1f, 1f);
            var y = Mathf.Clamp(position.y / Screen.height * 2f - 1f, -1f, 1f);
            var offset = Quaternion.Euler(
                -y * config.headPitchMax,
                x * config.headYawMax,
                0f
            );
            transform.localRotation = baseRotation * offset;
        }
    }
}
