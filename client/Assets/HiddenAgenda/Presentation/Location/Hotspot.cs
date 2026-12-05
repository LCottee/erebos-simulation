using System;
using System.Linq;
using UnityEngine;
using HiddenAgenda.Net;
using HiddenAgenda.UI;

namespace HiddenAgenda.Presentation
{
    public sealed class Hotspot : MonoBehaviour
    {
        [SerializeField] private string targetId;
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private AffordanceInvoker invoker;

        private Renderer targetRenderer;
        private Color baseColor;

        public string TargetId => targetId;
        public event Action<string> Clicked;

        public void Configure(
            string id,
            StoreHost host,
            AffordanceInvoker affordanceInvoker = null
        )
        {
            targetId = id;
            storeHost = host;
            invoker = affordanceInvoker;
        }

        private void Awake()
        {
            targetRenderer = GetComponent<Renderer>();
            if (targetRenderer != null)
            {
                baseColor = targetRenderer.material.color;
            }
        }

        public bool CanInteract()
        {
            return storeHost != null &&
                   storeHost.Store.View != null &&
                   storeHost.Store.View.Affordances.Any(item =>
                       item.TargetId == targetId
                   );
        }

        public void SetHovered(bool hovered)
        {
            if (targetRenderer == null)
            {
                return;
            }

            targetRenderer.material.color =
                hovered && CanInteract()
                    ? new Color(0.88f, 0.63f, 0.25f)
                    : baseColor;
        }

        public void Click()
        {
            if (CanInteract())
            {
                Clicked?.Invoke(targetId);
                invoker?.InvokeFor(targetId);
            }
        }
    }
}
