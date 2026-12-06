using System.Collections.Generic;
using HA.Core.Generated;
using HiddenAgenda.Net;
using HiddenAgenda.UI;
using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class LiveControlRoom : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private OccupancyDriver occupancy;
        [SerializeField] private ConversationView conversation;
        [SerializeField] private TimeLapseController timeLapse;
        [SerializeField] private AffordanceInvoker invoker;

        public void Configure(
            ClientConfig values,
            StoreHost host,
            OccupancyDriver occupancyDriver,
            ConversationView conversationView,
            TimeLapseController timeLapseController,
            AffordanceInvoker actionInvoker
        )
        {
            config = values;
            storeHost = host;
            occupancy = occupancyDriver;
            conversation = conversationView;
            timeLapse = timeLapseController;
            invoker = actionInvoker;
        }

        private void Start()
        {
            var session = GameSession.Current;
            timeLapse.Configure(config);
            storeHost.Store.Changed += OnViewChanged;
            if (session == null || !session.IsLive)
            {
                var fixture = FindAnyObjectByType<FixturePlayback>();
                if (fixture != null)
                {
                    fixture.EnvelopeReceived += Observe;
                }
                OnViewChanged(ViewSlice.Conversation);
                return;
            }

            invoker.AutoConnect();
            session.EnvelopeReceived += Observe;
            invoker.Failed += Debug.LogWarning;
            conversation.SendRequested += (affordance, text) =>
                invoker.Invoke(affordance, new Dictionary<Name, object>
                {
                    [Name.Text] = text
                });
            conversation.EndRequested += affordance => invoker.Invoke(affordance);
            conversation.ClarifyRequested += affordance => invoker.Invoke(affordance);
            OnViewChanged(ViewSlice.Conversation);
            storeHost.Store.Changed += OnViewChanged;
        }

        private void Observe(object payload)
        {
            occupancy.Observe(payload);
            conversation.Observe(payload);
            timeLapse.Observe(payload);
        }

        private void OnViewChanged(ViewSlice slice)
        {
            if (slice == ViewSlice.Conversation)
            {
                conversation.gameObject.SetActive(true);
            }
        }

        private void OnDestroy()
        {
            if (storeHost != null)
            {
                storeHost.Store.Changed -= OnViewChanged;
            }
            if (GameSession.Current != null)
            {
                GameSession.Current.EnvelopeReceived -= Observe;
            }
            var fixture = FindAnyObjectByType<FixturePlayback>();
            if (fixture != null)
            {
                fixture.EnvelopeReceived -= Observe;
            }
        }
    }
}
