using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class EffectsSettings
    {
        private const string Key = "hidden-agenda.effects-intensity";

        public float Intensity { get; private set; }

        public EffectsSettings()
        {
            Intensity = Mathf.Clamp01(PlayerPrefs.GetFloat(Key, 0.7f));
        }

        public void SetIntensity(float value)
        {
            Intensity = Mathf.Clamp01(value);
            PlayerPrefs.SetFloat(Key, Intensity);
            PlayerPrefs.Save();
        }
    }
}
