using System;
using System.Collections.Generic;
using System.Linq;
using HA.Core.Generated;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public abstract class TerminalApp : IDisposable
    {
        protected readonly PlayerViewStore Store;
        private readonly HashSet<ViewSlice> watchedSlices;
        private readonly VisualTreeAsset tree;
        private AffordanceInvoker invoker;

        protected VisualElement Root;
        public abstract string Name { get; }
        protected virtual string EmptyMessage => $"NO {Name} DATA";

        protected TerminalApp(
            PlayerViewStore store,
            VisualTreeAsset tree,
            params ViewSlice[] watched
        )
        {
            Store = store;
            this.tree = tree;
            watchedSlices = new HashSet<ViewSlice>(watched);
            watchedSlices.Add(ViewSlice.Affordances);
            store.Changed += OnChanged;
        }

        public VisualElement Build()
        {
            Root = tree.Instantiate();
            Root.style.flexGrow = 1;
            Refresh();
            return Root;
        }

        public void Dispose()
        {
            Store.Changed -= OnChanged;
        }

        public void SetInvoker(AffordanceInvoker value)
        {
            invoker = value;
        }

        protected void Invoke(Affordance affordance)
        {
            invoker?.Invoke(affordance);
        }

        protected void Invoke(
            Affordance affordance,
            Dictionary<Name, object> values
        )
        {
            invoker?.Invoke(affordance, values);
        }

        protected void ReplaceActions(params string[] verbs)
        {
            if (Root == null)
            {
                return;
            }

            var actions = Root.Q<VisualElement>("actions");
            actions?.Clear();
            if (actions == null || invoker == null || Store.View == null)
            {
                return;
            }

            var allowed = new HashSet<string>(verbs);
            foreach (var affordance in Store.View.Affordances.Where(item =>
                allowed.Contains(item.Verb)))
            {
                var cost = affordance.Cost?.Minutes ?? affordance.Cost?.Each;
                var label = cost.HasValue
                    ? $"+{cost} min  {affordance.Label}"
                    : affordance.Label;
                actions.Add(new Button(() => invoker.Invoke(affordance))
                {
                    text = label
                });
            }
        }

        protected void ReplaceRows(params string[] rows)
        {
            var list = Root.Q<VisualElement>("list");
            list?.Clear();
            if (list == null)
            {
                return;
            }

            var visibleRows = rows.Where(row => !string.IsNullOrWhiteSpace(row)).ToArray();
            if (visibleRows.Length == 0)
            {
                var empty = new Label(EmptyMessage);
                empty.AddToClassList("muted");
                list.Add(empty);
                return;
            }

            foreach (var row in visibleRows)
            {
                list.Add(new Label(row) { name = "row" });
                list[list.childCount - 1].AddToClassList("row");
            }
        }

        protected string HumanizeActorIds(string text)
        {
            var view = Store.View;
            if (view == null || string.IsNullOrEmpty(text))
            {
                return text;
            }

            var result = view.Dossiers.Aggregate(
                text,
                (current, dossier) => current.Replace(dossier.ActorId, dossier.Name)
            );
            return view.Me != null
                ? result.Replace(view.Me.Id, view.Me.Name)
                : result;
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
