using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class StandIn : MonoBehaviour
    {
        [SerializeField] private string actorId;
        [SerializeField] private Animator animator;
        [SerializeField] private float moveSpeed = 1.5f;

        private Transform target;
        private Vector3 baseScale;
        private Quaternion baseRotation;
        private string currentState = "idle";

        public string ActorId => actorId;
        public string CurrentState => currentState;

        public void Configure(string actor)
        {
            actorId = actor;
        }

        private void Awake()
        {
            baseScale = transform.localScale;
            baseRotation = transform.localRotation;
        }

        public void MoveTo(Transform destination)
        {
            target = destination;
            if (target != null)
            {
                Play("walk");
            }
        }

        public void Play(string state)
        {
            currentState = state;
            if (animator != null && animator.runtimeAnimatorController != null)
            {
                animator.CrossFade(state, 0.1f);
            }
        }

        private void Update()
        {
            AnimatePlaceholder();
            Step(Time.deltaTime);
        }

        public void Step(float deltaTime)
        {
            if (target == null)
            {
                return;
            }

            transform.position = Vector3.MoveTowards(
                transform.position,
                target.position,
                moveSpeed * deltaTime
            );
            if (Vector3.Distance(transform.position, target.position) < 0.02f)
            {
                target = null;
                Play("idle");
            }
        }

        private void AnimatePlaceholder()
        {
            if (animator != null && animator.runtimeAnimatorController != null)
            {
                return;
            }

            var time = Time.time;
            var scale = baseScale;
            var rotation = baseRotation;
            switch (currentState)
            {
                case "walk":
                    rotation *= Quaternion.Euler(0f, Mathf.Sin(time * 4f) * 4f, 0f);
                    break;
                case "talk":
                case "gesture":
                    rotation *= Quaternion.Euler(0f, Mathf.Sin(time * 5f) * 8f, 0f);
                    break;
                case "work":
                case "search":
                    rotation *= Quaternion.Euler(8f + Mathf.Sin(time * 6f) * 6f, 0f, 0f);
                    break;
                case "sit":
                    scale.y *= 0.7f;
                    break;
                case "lie_down":
                case "die":
                    scale.y *= 0.45f;
                    rotation *= Quaternion.Euler(80f, 0f, 0f);
                    break;
                case "struggle":
                case "carry":
                    rotation *= Quaternion.Euler(
                        Mathf.Sin(time * 7f) * 7f,
                        Mathf.Sin(time * 5f) * 5f,
                        Mathf.Sin(time * 9f) * 4f
                    );
                    break;
            }
            transform.localScale = Vector3.Lerp(
                transform.localScale,
                scale,
                12f * Time.deltaTime
            );
            transform.localRotation = Quaternion.Slerp(
                transform.localRotation,
                rotation,
                12f * Time.deltaTime
            );
        }
    }
}
