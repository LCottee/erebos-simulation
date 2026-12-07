using System.Linq;
using System.Collections.Generic;
using HA.Core.Generated;
using HiddenAgenda.Net;
using UnityEngine;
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
            var reels = Store.View.Reels
                .GroupBy(reel => reel.Camera)
                .ToDictionary(group => group.Key, group => group.Last());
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
                });
                var reelText = reels.TryGetValue(feed.Camera, out var reel)
                    ? FormatReel(reel, Store.View.Clock.T)
                    : string.Empty;
                row.text = $"{feed.Label}  {status}{reelText}";
                row.SetEnabled(feed.Online && (watch != null || feed.Watching));
                row.AddToClassList("row");
                list.Add(row);
            }
            ReplaceActions("monitor_feeds", "wait");
        }

        public static string FormatReel(ReelStatus reel, long now)
        {
            return $"  REC {TimeFormat.Hhmm((int)reel.TFrom)}-" +
                $"{TimeFormat.Hhmm((int)reel.TTo)}  " +
                $"OVERWRITE {Mathf.Max(0, (int)(reel.OverwritesT - now))}m";
        }
    }
}
