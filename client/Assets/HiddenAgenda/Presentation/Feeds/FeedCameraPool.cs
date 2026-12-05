using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine;
using HiddenAgenda.Net;

namespace HiddenAgenda.Presentation
{
    public sealed class FeedCameraPool : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private List<FeedStage> stages = new();
        [SerializeField] private List<CrtFeedMaterial> monitors = new();
        [SerializeField] private List<Camera> cameras = new();
        [SerializeField] private List<RenderTexture> textures = new();

        public void Configure(
            ClientConfig settings,
            StoreHost host,
            List<FeedStage> values,
            List<CrtFeedMaterial> displayMonitors
        )
        {
            config = settings;
            storeHost = host;
            stages = values;
            monitors = displayMonitors;
            BuildPool();
        }

        private void OnEnable()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed += OnViewChanged;
            }
        }

        private void OnDisable()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
            }
        }

        private void BuildPool()
        {
            cameras.Clear();
            textures.Clear();
            for (var index = 0; index < config.maxFeedCameras; index++)
            {
                var slot = new GameObject($"Feed Camera {index + 1}");
                slot.transform.SetParent(transform);
                var camera = slot.AddComponent<Camera>();
                var texture = new RenderTexture(320, 240, 16)
                {
                    name = $"Feed Camera {index + 1}"
                };
                camera.targetTexture = texture;
                camera.enabled = false;
                cameras.Add(camera);
                textures.Add(texture);
            }
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (slice != ViewSlice.Feeds || storeHost.Store.View == null)
            {
                return;
            }

            foreach (var camera in cameras)
            {
                camera.enabled = false;
            }

            var visible = storeHost.Store.View.Feeds
                .Where(feed => feed.Watching)
                .Take(config.maxFeedCameras + 1)
                .ToList();
            for (var index = 0; index < visible.Count; index++)
            {
                Assign(index, visible[index]);
            }
        }

        private void Assign(int index, FeedSlice feed)
        {
            var monitorIndex = Mathf.Min(index, monitors.Count - 1);
            if (monitorIndex < 0)
            {
                return;
            }

            var stage = stages.FirstOrDefault(item => item.LocationId == feed.Location);
            var camera = index < cameras.Count ? cameras[index] : cameras[cameras.Count - 1];
            var texture = index < textures.Count ? textures[index] : textures[textures.Count - 1];
            monitors[monitorIndex].FeedTexture = texture;
            monitors[monitorIndex].SetSignal(feed.Online);
            if (!feed.Online || stage == null)
            {
                camera.enabled = false;
                return;
            }

            camera.enabled = true;
            camera.transform.SetPositionAndRotation(
                stage.Camera.transform.position,
                stage.Camera.transform.rotation
            );
            camera.cullingMask = stage.Camera.cullingMask;
        }
    }
}
