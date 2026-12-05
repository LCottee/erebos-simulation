using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class StandIn : MonoBehaviour
    {
        [SerializeField] private string actorId;
        [SerializeField] private Animator animator;
        [SerializeField] private float moveSpeed = 1.5f;

        private Transform target;

        public string ActorId => actorId;

        public void Configure(string actor)
        {
            actorId = actor;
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
            if (animator != null && animator.runtimeAnimatorController != null)
            {
                animator.CrossFade(state, 0.1f);
            }
        }

        private void Update()
        {
            if (target == null)
            {
                return;
            }

            transform.position = Vector3.MoveTowards(
                transform.position,
                target.position,
                moveSpeed * Time.deltaTime
            );
            if (Vector3.Distance(transform.position, target.position) < 0.02f)
            {
                target = null;
                Play("idle");
            }
        }
    }
}
