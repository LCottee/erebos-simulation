using System.Linq;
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
            foreach (var feed in Store.View.Feeds)
            {
                var status = !feed.Online
                    ? "NO SIGNAL"
                    : feed.Watching ? "WATCHING" : "NOT WATCHED";
                var row = new Button(() =>
                {
                    GameSession.Current?.SelectFeed(feed.Camera);
                }) { text = $"{feed.Label}  {status}" };
                row.AddToClassList("row");
                list.Add(row);
            }
            ReplaceActions("watch_feed", "monitor_feeds", "wait");
        }
    }
}
