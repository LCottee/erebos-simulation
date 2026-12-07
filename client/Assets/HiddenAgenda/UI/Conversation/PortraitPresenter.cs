using HA.Core.Generated;
using UnityEngine;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public abstract class PortraitPresenter : MonoBehaviour
    {
        public abstract void Show(
            VisualElement host,
            string actorId,
            Emotion? emotion
        );
    }

    public sealed class SpritePortraitPresenter : PortraitPresenter
    {
        [SerializeField] private PortraitSet portraits;

        public void Configure(PortraitSet set)
        {
            portraits = set;
        }

        public override void Show(
            VisualElement host,
            string actorId,
            Emotion? emotion
        )
        {
            var sprite = portraits?.Find(actorId, emotion) ??
                portraits?.FindCorrupted(actorId);
            host.style.backgroundImage = sprite == null
                ? StyleKeyword.Null
                : new StyleBackground(sprite);
        }
    }
}
