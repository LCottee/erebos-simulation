using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class PersonnelApp : TerminalApp
    {
        public override string Name => "PERSONNEL";

        public PersonnelApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Dossiers, ViewSlice.Testimony)
        {
        }

        public static List<string> BuildRows(PlayerView view)
        {
            return view.Dossiers.Select(dossier =>
                $"{dossier.ActorId}  {dossier.Name}  {dossier.PublicRole}"
            ).ToList();
        }

        protected override void Refresh()
        {
            if (Store.View == null || Root == null)
            {
                return;
            }

            ReplaceRows(BuildRows(Store.View).ToArray());
        }
    }
}
