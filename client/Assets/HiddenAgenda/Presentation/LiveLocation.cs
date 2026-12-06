using System.Collections.Generic;
using HA.Core.Generated;
using HiddenAgenda.Net;
using HiddenAgenda.UI;
using UnityEngine;

namespace HiddenAgenda.Presentation
{
    public sealed class LiveLocation : MonoBehaviour
    {
        [SerializeField] private ClientConfig config;
        [SerializeField] private StoreHost storeHost;
        [SerializeField] private ConversationView conversation;
        [SerializeField] private TimeLapseController timeLapse;
        [SerializeField] private AffordanceInvoker invoker;

        public void Configure(
            ClientConfig values,
            StoreHost host,
            ConversationView conversationView,
            TimeLapseController timeLapseController,
            AffordanceInvoker actionInvoker
        )
        {
            config = values;
            storeHost = host;
            conversation = conversationView;
            timeLapse = timeLapseController;
            invoker = actionInvoker;
        }

        private void Start()
        {
            timeLapse.Configure(config);
            var session = GameSession.Current;
            if (session == null || !session.IsLive)
            {
                var fixture = FindAnyObjectByType<FixturePlayback>();
                if (fixture != null)
                {
                    fixture.EnvelopeReceived += Observe;
                }
                return;
            }

            invoker.AutoConnect();
            session.EnvelopeReceived += Observe;
            conversation.SendRequested += (affordance, text) =>
                invoker.Invoke(affordance, new Dictionary<Name, object>
                {
                    [Name.Text] = text
                });
            conversation.EndRequested += affordance => invoker.Invoke(affordance);
            conversation.ClarifyRequested += affordance => invoker.Invoke(affordance);
        }

        private void Observe(object payload)
        {
            conversation.Observe(payload);
            timeLapse.Observe(payload);
        }

        private void OnDestroy()
        {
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
