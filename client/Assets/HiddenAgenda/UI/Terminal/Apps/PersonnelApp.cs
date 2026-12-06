using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class PersonnelApp : TerminalApp
    {
        private string selectedActorId;
        public override string Name => "PERSONNEL";

        public PersonnelApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Dossiers, ViewSlice.Testimony)
        {
        }

        public static List<string> BuildRows(PlayerView view)
        {
            return view.Dossiers.Select(dossier =>
                $"{dossier.Name}  {dossier.PublicRole}"
            ).ToList();
        }

        protected override void Refresh()
        {
            if (Store.View == null || Root == null)
            {
                return;
            }

            var list = Root.Q<ScrollView>("list");
            list.Clear();
            var dossier = Store.View.Dossiers.FirstOrDefault(item =>
                item.ActorId == selectedActorId
            );
            if (dossier == null)
            {
                selectedActorId = null;
                foreach (var person in Store.View.Dossiers)
                {
                    var button = new Button(() =>
                    {
                        selectedActorId = person.ActorId;
                        Refresh();
                    }) { text = $"{person.Name}  {person.PublicRole}" };
                    button.AddToClassList("personnel-button");
                    list.Add(button);
                }
                ReplaceActions("converse", "read_dossier", "restrain");
                return;
            }

            var back = new Button(() =>
            {
                selectedActorId = null;
                Refresh();
            }) { text = "BACK TO PERSONNEL" };
            back.AddToClassList("personnel-button");
            list.Add(back);
            var name = new Label($"{dossier.Name}  {dossier.PublicRole}") { name = "personnel-name" };
            name.AddToClassList("row");
            list.Add(name);
            var bio = new Label(dossier.PublicBio) { name = "personnel-bio" };
            bio.AddToClassList("row");
            list.Add(bio);
            var access = new Label($"ACCESS: {string.Join(", ", dossier.AccessPublic)}");
            access.AddToClassList("row");
            list.Add(access);
            list.Add(new Label("TESTIMONY"));
            var testimony = Store.View.Testimony.Where(entry => entry.SpeakerId == dossier.ActorId)
                .ToList();
            if (testimony.Count == 0)
            {
                list.Add(new Label("No testimony recorded."));
            }
            foreach (var entry in testimony)
            {
                var line = new Label($"{TimeFormat.Hhmm((int)entry.T)}  {entry.Line}");
                line.AddToClassList("row");
                list.Add(line);
            }
            ReplaceActions("converse", "read_dossier", "restrain");
        }
    }
}
