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
        private TextMesh caption;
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
            CreateCaption();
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

        public void SetCaption(string text)
        {
            if (caption == null)
            {
                CreateCaption();
            }
            caption.text = text;
        }

        public void TriggerTracking(float strength = 1f)
        {
            tracking = Mathf.Clamp01(strength);
        }

        public float Tracking => tracking;

        public string Timestamp(string cameraId, string location, int minutes)
        {
            return $"{cameraId.ToUpperInvariant()} {location.ToUpperInvariant()} {TimeFormat.Hhmm(minutes)}";
        }

        private void ApplyProperties()
        {
            targetRenderer.GetPropertyBlock(properties);
            properties.Clear();
            if (feedTexture != null)
            {
                properties.SetTexture(MainTexture, feedTexture);
            }
            properties.SetFloat(IntensityId, intensity);
            properties.SetFloat(ScanlineDensity, scanlineDensity);
            properties.SetFloat(Noise, noise);
            properties.SetFloat(TrackingRoll, intensity <= 0.2f ? 0f : tracking);
            properties.SetFloat(Chroma, chroma);
            properties.SetFloat(Vignette, vignette);
            properties.SetFloat(Signal, signal && feedTexture != null ? 1f : 0f);
            targetRenderer.SetPropertyBlock(properties);
        }

        private void CreateCaption()
        {
            var existing = transform.Find("Feed Timestamp");
            if (existing != null)
            {
                caption = existing.GetComponent<TextMesh>();
            }
            if (caption == null)
            {
                var text = new GameObject("Feed Timestamp");
                text.transform.SetParent(transform, false);
                text.transform.localPosition = new Vector3(-0.46f, -0.43f, -0.012f);
                text.transform.localScale = new Vector3(0.9f, 0.9f, 1f);
                caption = text.AddComponent<TextMesh>();
                caption.anchor = TextAnchor.LowerLeft;
                caption.fontSize = 24;
                caption.characterSize = 0.028f;
                caption.color = new Color(0.5f, 0.75f, 0.56f);
            }
        }
    }
}
