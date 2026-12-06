using System;
using HA.Core.Generated;
using HiddenAgenda.Net;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class NotesApp : TerminalApp
    {
        public override string Name => "NOTES";
        protected override string EmptyMessage => "NO NOTES RECORDED";

        public NotesApp(PlayerViewStore store, VisualTreeAsset tree)
            : base(store, tree, ViewSlice.Notes)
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
            var input = new TextField
            {
                multiline = true,
                value = Store.View.Notes.Text
            };
            input.style.flexGrow = 1;
            list.Add(input);
            var actions = Root.Q<VisualElement>("actions");
            actions.Clear();
            actions.Add(new Button(() => _ = Save(input.value)) { text = "SAVE NOTES" });
        }

        private async System.Threading.Tasks.Task Save(string text)
        {
            var session = GameSession.Current;
            if (session?.Client == null)
            {
                return;
            }

            var notes = new PlayerNotes
            {
                Text = text,
                Board = Store.View.Notes.Board
            };
            try
            {
                await session.Client.PutNotes(session.RunId, notes);
            }
            catch (BackendError error)
            {
                ReplaceRows($"NOTES NOT SAVED: {error.Message}");
            }
        }
    }
}
