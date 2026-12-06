using System.Collections.Generic;
using System.Linq;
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
            EnsurePool();
            if (storeHost != null)
            {
                storeHost.Store.Changed += OnViewChanged;
                OnViewChanged(ViewSlice.Feeds);
            }
            if (GameSession.Current != null)
            {
                GameSession.Current.FeedSelectionChanged += RefreshFeeds;
            }
        }

        private void OnDisable()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
            }
            if (GameSession.Current != null)
            {
                GameSession.Current.FeedSelectionChanged -= RefreshFeeds;
            }
        }

        private void BuildPool()
        {
            cameras.Clear();
            textures.Clear();
            for (var index = 0; index < config.maxFeedCameras + 1; index++)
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

        private void EnsurePool()
        {
            var desired = config.maxFeedCameras + 1;
            while (cameras.Count < desired || textures.Count < desired)
            {
                var index = cameras.Count;
                var slot = new GameObject($"Feed Camera {index + 1}");
                slot.transform.SetParent(transform);
                var camera = slot.AddComponent<Camera>();
                var texture = new RenderTexture(
                    config.feedWidth,
                    config.feedHeight,
                    16
                ) { name = $"Feed Camera {index + 1}" };
                camera.targetTexture = texture;
                camera.enabled = false;
                cameras.Add(camera);
                textures.Add(texture);
            }
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if ((slice != ViewSlice.Feeds && slice != ViewSlice.Clock) ||
                storeHost.Store.View == null)
            {
                return;
            }

            foreach (var camera in cameras)
            {
                camera.enabled = false;
            }

            foreach (var monitor in monitors)
            {
                monitor.FeedTexture = null;
                monitor.SetSignal(false);
                monitor.SetCaption(string.Empty);
            }

            var smallMonitors = monitors.Where(monitor => monitor.name.StartsWith("Feed "))
                .OrderBy(monitor => monitor.name, System.StringComparer.Ordinal).ToList();
            var slot = 0;
            var minutes = (int)storeHost.Store.View.Clock.T;
            for (var index = 0; index < storeHost.Store.View.Feeds.Count && index < smallMonitors.Count; index++)
            {
                var feed = storeHost.Store.View.Feeds[index];
                var stage = stages.FirstOrDefault(item => item.LocationId == feed.Location);
                var status = !feed.Online
                    ? "NO SIGNAL"
                    : feed.Watching ? "LIVE" : "IDLE";
                smallMonitors[index].SetCaption(
                    $"{feed.Label} {TimeFormat.Hhmm(minutes)} {status}"
                );
                if (!feed.Watching || !feed.Online || stage == null ||
                    slot >= config.maxFeedCameras || slot >= cameras.Count || slot >= textures.Count)
                {
                    continue;
                }

                var camera = cameras[slot];
                smallMonitors[index].FeedTexture = textures[slot];
                smallMonitors[index].SetSignal(true);
                camera.enabled = true;
                camera.transform.SetPositionAndRotation(
                    stage.Camera.transform.position,
                    stage.Camera.transform.rotation
                );
                camera.cullingMask = stage.Camera.cullingMask;
                slot++;
            }

            var selected = storeHost.Store.View.Feeds.FirstOrDefault(feed =>
                feed.Watching &&
                feed.Online &&
                stages.Any(stage => stage.LocationId == feed.Location) &&
                feed.Camera == GameSession.Current?.SelectedCamera
            ) ?? storeHost.Store.View.Feeds.FirstOrDefault(feed =>
                feed.Watching && feed.Online &&
                stages.Any(stage => stage.LocationId == feed.Location)
            );
            var selectedMonitor = monitors.FirstOrDefault(monitor =>
                monitor.name == "Selected Feed"
            );
            if (selected == null || selectedMonitor == null || slot >= cameras.Count)
            {
                return;
            }

            var selectedStage = stages.FirstOrDefault(item =>
                item.LocationId == selected.Location
            );
            if (selectedStage == null)
            {
                return;
            }
            selectedMonitor.FeedTexture = textures[slot];
            selectedMonitor.SetSignal(true);
            selectedMonitor.SetCaption(
                $"{selected.Label} {TimeFormat.Hhmm(minutes)} LIVE"
            );
            cameras[slot].enabled = true;
            cameras[slot].transform.SetPositionAndRotation(
                selectedStage.Camera.transform.position,
                selectedStage.Camera.transform.rotation
            );
            cameras[slot].cullingMask = selectedStage.Camera.cullingMask;
        }

        private void RefreshFeeds()
        {
            OnViewChanged(ViewSlice.Feeds);
        }
    }
}
