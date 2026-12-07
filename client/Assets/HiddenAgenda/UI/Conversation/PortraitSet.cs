using System;
using System.Collections.Generic;
using HA.Core.Generated;
using UnityEngine;

namespace HiddenAgenda.UI
{
    [Serializable]
    public sealed class PortraitActor
    {
        public string ActorId;
        public Sprite Neutral;
        public Sprite Smile;
        public Sprite Frown;
        public Sprite Fear;
        public Sprite Anger;
        public Sprite Shock;
        public Sprite Corrupted;
    }

    [CreateAssetMenu(
        fileName = "PortraitSet",
        menuName = "Hidden Agenda/Portrait Set"
    )]
    public sealed class PortraitSet : ScriptableObject
    {
        [SerializeField] private List<PortraitActor> actors = new();

        public IReadOnlyList<PortraitActor> Actors => actors;

        public bool ConfigureActor(
            string actorId,
            Sprite neutral,
            Sprite smile = null,
            Sprite frown = null,
            Sprite fear = null,
            Sprite anger = null,
            Sprite shock = null,
            Sprite corrupted = null
        )
        {
            var actor = actors.Find(item => item.ActorId == actorId);
            if (actor == null)
            {
                actor = new PortraitActor { ActorId = actorId };
                actors.Add(actor);
            }
            actor.Neutral = neutral;
            actor.Smile = smile ?? neutral;
            actor.Frown = frown ?? neutral;
            actor.Fear = fear ?? neutral;
            actor.Anger = anger ?? neutral;
            actor.Shock = shock ?? neutral;
            actor.Corrupted = corrupted ?? neutral;
            return IsComplete(actor);
        }

        public bool IsComplete(string actorId)
        {
            return IsComplete(actors.Find(item => item.ActorId == actorId));
        }

        private static bool IsComplete(PortraitActor actor)
        {
            return actor != null &&
                actor.Neutral != null &&
                actor.Smile != null &&
                actor.Frown != null &&
                actor.Fear != null &&
                actor.Anger != null &&
                actor.Shock != null &&
                actor.Corrupted != null;
        }

        public Sprite Find(string actorId, Emotion? emotion)
        {
            var actor = actors.Find(item => item.ActorId == actorId);
            if (actor == null)
            {
                return null;
            }

            return emotion switch
            {
                Emotion.Smile => actor.Smile,
                Emotion.Frown => actor.Frown,
                Emotion.Fear => actor.Fear,
                Emotion.Anger => actor.Anger,
                Emotion.Shock => actor.Shock,
                _ => actor.Neutral
            };
        }

        public Sprite FindCorrupted(string actorId)
        {
            return actors.Find(item => item.ActorId == actorId)?.Corrupted;
        }
    }
}
