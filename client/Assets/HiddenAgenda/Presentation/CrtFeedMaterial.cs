using System;
using UnityEngine;

namespace HiddenAgenda.Presentation
{
    [RequireComponent(typeof(Renderer))]
    public sealed class CrtFeedMaterial : MonoBehaviour
    {
        private static readonly int MainTexture = Shader.PropertyToID("_MainTex");
        private static readonly int IntensityId = Shader.PropertyToID("_Intensity");
        private static readonly int ScanlineDensity = Shader.PropertyToID("_ScanlineDensity");
        private static readonly int Noise = Shader.PropertyToID("_Noise");
        private static readonly int TrackingRoll = Shader.PropertyToID("_TrackingRoll");
        private static readonly int Chroma = Shader.PropertyToID("_Chroma");
        private static readonly int Vignette = Shader.PropertyToID("_Vignette");
        private static readonly int Signal = Shader.PropertyToID("_Signal");

        [SerializeField] private RenderTexture feedTexture;
        [SerializeField] private float intensity = 0.7f;
        [SerializeField] private float scanlineDensity = 240f;
        [SerializeField] private float noise = 0.08f;
        [SerializeField] private float chroma = 1.5f;
        [SerializeField] private float vignette = 0.8f;
        [SerializeField] private bool signal = true;

        private Renderer targetRenderer;
        private MaterialPropertyBlock properties;
        private float tracking;

        public RenderTexture FeedTexture
        {
            get => feedTexture;
            set => feedTexture = value;
        }

        public float Intensity
        {
            get => intensity;
            set => intensity = Mathf.Clamp01(value);
        }

        private void Awake()
        {
            targetRenderer = GetComponent<Renderer>();
            properties = new MaterialPropertyBlock();
            ApplyProperties();
        }

        private void Update()
        {
            if (tracking > 0f)
            {
                tracking = Mathf.MoveTowards(tracking, 0f, Time.unscaledDeltaTime * 2f);
            }

            ApplyProperties();
        }

        public void SetSignal(bool available)
        {
            signal = available;
        }

        public void TriggerTracking(float strength = 1f)
        {
            tracking = Mathf.Clamp01(strength);
        }

        public string Timestamp(string cameraId, string location, int minutes)
        {
            return $"{cameraId.ToUpperInvariant()} {location.ToUpperInvariant()} {TimeFormat.Hhmm(minutes)}";
        }

        private void ApplyProperties()
        {
            targetRenderer.GetPropertyBlock(properties);
            properties.Clear();
            properties.SetTexture(MainTexture, feedTexture);
            properties.SetFloat(IntensityId, intensity);
            properties.SetFloat(ScanlineDensity, scanlineDensity);
            properties.SetFloat(Noise, noise);
            properties.SetFloat(TrackingRoll, intensity <= 0.2f ? 0f : tracking);
            properties.SetFloat(Chroma, chroma);
            properties.SetFloat(Vignette, vignette);
            properties.SetFloat(Signal, signal ? 1f : 0f);
            targetRenderer.SetPropertyBlock(properties);
        }
    }
}
