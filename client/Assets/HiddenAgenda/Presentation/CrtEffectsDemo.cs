using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class CrtEffectsDemo : MonoBehaviour
    {
        [SerializeField] private CrtFeedMaterial feed;

        private EffectsSettings settings;

        public void SetFeed(CrtFeedMaterial value)
        {
            feed = value;
        }

        private void Awake()
        {
            settings = new EffectsSettings();
            if (feed != null)
            {
                feed.Intensity = settings.Intensity;
            }
        }

        private void OnGUI()
        {
            GUI.Label(new Rect(20, 20, 240, 24), "Effects intensity");
            var intensity = GUI.HorizontalSlider(
                new Rect(20, 48, 240, 20),
                settings.Intensity,
                0f,
                1f
            );
            if (!Mathf.Approximately(intensity, settings.Intensity))
            {
                settings.SetIntensity(intensity);
                feed.Intensity = intensity;
            }
        }
    }
}
