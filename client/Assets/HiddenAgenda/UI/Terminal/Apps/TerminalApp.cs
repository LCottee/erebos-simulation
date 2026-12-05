using System;
using System.Collections.Generic;
using HA.Core.Generated;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public abstract class TerminalApp : IDisposable
    {
        protected readonly PlayerViewStore Store;
        private readonly HashSet<ViewSlice> watchedSlices;
        private readonly VisualTreeAsset tree;

        protected VisualElement Root;
        public abstract string Name { get; }

        protected TerminalApp(
            PlayerViewStore store,
            VisualTreeAsset tree,
            params ViewSlice[] watched
        )
        {
            Store = store;
            this.tree = tree;
            watchedSlices = new HashSet<ViewSlice>(watched);
            store.Changed += OnChanged;
        }

        public VisualElement Build()
        {
            Root = tree.Instantiate();
            Refresh();
            return Root;
        }

        public void Dispose()
        {
            Store.Changed -= OnChanged;
        }

        protected void ReplaceRows(params string[] rows)
        {
            var list = Root.Q<VisualElement>("list");
            list?.Clear();
            if (list == null)
            {
                return;
            }

            foreach (var row in rows)
            {
                list.Add(new Label(row) { name = "row" });
                list[list.childCount - 1].AddToClassList("row");
            }
        }

        private void OnChanged(ViewSlice slice)
        {
            if (watchedSlices.Contains(slice))
            {
                Refresh();
            }
        }

        protected abstract void Refresh();
    }
}
