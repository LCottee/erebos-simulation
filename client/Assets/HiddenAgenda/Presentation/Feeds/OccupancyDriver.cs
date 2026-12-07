using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine;
using HiddenAgenda.Net;

namespace HiddenAgenda.Presentation
{
    public sealed class OccupancyDriver : MonoBehaviour
    {
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private List<FeedStage> stages = new();
        [SerializeField] private List<StandIn> standIns = new();

        public void Configure(
            StoreHost host,
            List<FeedStage> values,
            List<StandIn> actors
        )
        {
            storeHost = host;
            stages = values;
            standIns = actors;
        }

        private void OnEnable()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed += OnViewChanged;
                OnViewChanged(ViewSlice.Occupancy);
            }
        }

        private void OnDisable()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
            }
        }

        public void Observe(object payload)
        {
            if (payload is FeedCue cue)
            {
                var actor = standIns.FirstOrDefault(item => item.ActorId == cue.ActorId);
                actor?.Play(cue.Anim.ToString().ToLowerInvariant());
            }
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (slice != ViewSlice.Occupancy || storeHost.Store.View == null)
            {
                return;
            }

            foreach (var presence in storeHost.Store.View.Occupancy)
            {
                var actor = standIns.FirstOrDefault(item => item.ActorId == presence.ActorId);
                var stage = stages.FirstOrDefault(item =>
                    item.LocationId == presence.Location
                );
                if (actor != null)
                {
                    actor.gameObject.SetActive(stage != null && presence.Live);
                }
                if (actor != null && stage != null && presence.Live)
                {
                    actor.MoveTo(stage.Spot(presence.Spot));
                }
            }
        }
    }
}
