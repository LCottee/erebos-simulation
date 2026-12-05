using System.Linq;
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

            var rows = Store.View.Feeds.Select(feed =>
                $"{feed.Camera}  {feed.Label}  " +
                (feed.Online ? "ONLINE" : "NO SIGNAL")
            );
            ReplaceRows(rows.ToArray());
        }
    }
}
