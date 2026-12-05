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
    }
}
