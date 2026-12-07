using HiddenAgenda.Presentation;
using NUnit.Framework;
using UnityEngine;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class StandInTests
    {
        [Test]
        public void PlaceholderMovesBetweenSpotsAndReturnsToIdle()
        {
            var actor = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            var destination = new GameObject("Destination");
            destination.transform.position = actor.transform.position + Vector3.forward * 0.25f;
            var standIn = actor.AddComponent<StandIn>();
            standIn.MoveTo(destination.transform);
            for (var step = 0; step < 10; step++)
            {
                standIn.Step(0.1f);
            }

            Assert.That(
                Vector3.Distance(actor.transform.position, destination.transform.position),
                Is.LessThan(0.05f)
            );
            Assert.That(standIn.CurrentState, Is.EqualTo("idle"));
            Object.DestroyImmediate(actor);
            Object.DestroyImmediate(destination);
        }

        [Test]
        public void PlaceholderExposesAnimationStateWithoutAnimator()
        {
            var actor = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            var standIn = actor.AddComponent<StandIn>();

            standIn.Play("talk");

            Assert.That(standIn.CurrentState, Is.EqualTo("talk"));
            Object.DestroyImmediate(actor);
        }
    }
}
