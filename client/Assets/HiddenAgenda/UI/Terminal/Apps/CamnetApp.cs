using System.Linq;
using System.Collections.Generic;
using HA.Core.Generated;
using HiddenAgenda.Net;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class CamnetApp : TerminalApp
    {
        public override string Name => "CAMNET";

        public CamnetApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Feeds, ViewSlice.Reels)
        {
        }

        protected override void Refresh()
        {
            if (Store.View == null || Root == null)
            {
                return;
            }

            var list = Root.Q<ScrollView>("list");
            list.Clear();
            var watch = Store.View.Affordances.FirstOrDefault(item =>
                item.Verb == "watch_feed"
            );
            foreach (var feed in Store.View.Feeds)
            {
                var status = !feed.Online
                    ? "NO SIGNAL"
                    : watch == null
                        ? "TERMINAL REQUIRED"
                        : feed.Watching ? "WATCHING" : "NOT WATCHED";
                var row = new Button(() =>
                {
                    if (feed.Watching)
                    {
                        GameSession.Current?.SelectFeed(feed.Camera);
                        return;
                    }
                    if (watch != null)
                    {
                        Invoke(
                            watch,
                            new Dictionary<HA.Core.Generated.Name, object>
                            {
                                [HA.Core.Generated.Name.Cameras] =
                                    new List<string> { feed.Camera }
                            }
                        );
                    }
                }) { text = $"{feed.Label}  {status}" };
                row.SetEnabled(feed.Online && (watch != null || feed.Watching));
                row.AddToClassList("row");
                list.Add(row);
            }
            ReplaceActions("monitor_feeds", "wait");
        }
    }
}
