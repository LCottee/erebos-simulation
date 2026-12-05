using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class NotesApp : TerminalApp
    {
        public override string Name => "NOTES";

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

            ReplaceRows(Store.View.Notes.Text);
        }
    }
}
