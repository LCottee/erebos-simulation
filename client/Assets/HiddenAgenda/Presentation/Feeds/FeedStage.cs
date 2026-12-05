using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace HiddenAgenda.Presentation
{
    [Serializable]
    public sealed class FeedSpot
    {
        [SerializeField] private string spotId;
        [SerializeField] private Transform transform;

        public string SpotId => spotId;
        public Transform Transform => transform;

        public FeedSpot(string spotId, Transform transform)
        {
            this.spotId = spotId;
            this.transform = transform;
        }
    }

    public sealed class FeedStage : MonoBehaviour
    {
        [SerializeField] private string locationId;
        [SerializeField] private Camera camera;
        [SerializeField] private List<FeedSpot> spots = new();

        public string LocationId => locationId;
        public Camera Camera => camera;
        public IReadOnlyList<FeedSpot> Spots => spots;

        public void Configure(string location, Camera stageCamera, List<FeedSpot> values)
        {
            locationId = location;
            camera = stageCamera;
            spots = values;
        }

        public Transform Spot(string spotId)
        {
            return spots.FirstOrDefault(spot => spot.SpotId == spotId)?.Transform;
        }
    }
}
