using System;
using System.Collections.Generic;
using HA.Core.Generated;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class ParamPicker
    {
        private readonly VisualElement root;
        private readonly Dictionary<Name, Func<object>> readers = new();

        public ParamPicker(VisualElement host)
        {
            root = host;
            root.style.display = DisplayStyle.None;
        }

        public void Show(Affordance affordance, Action<CommandParams> submitted)
        {
            root.Clear();
            readers.Clear();
            root.style.display = DisplayStyle.Flex;
            root.Add(new Label(affordance.Label));
            var preview = affordance.Cost?.Minutes ?? affordance.Cost?.Each;
            if (preview.HasValue)
            {
                root.Add(new Label($"+{preview.Value} min"));
            }
            foreach (var parameter in affordance.Params)
            {
                var row = new VisualElement();
                row.style.flexDirection = FlexDirection.Row;
                row.Add(new Label(parameter.Name.ToString()));
                row.Add(CreateInput(parameter));
                root.Add(row);
            }

            root.Add(new Button(() =>
            {
                try
                {
                    var values = new Dictionary<Name, object>();
                    foreach (var reader in readers)
                    {
                        values[reader.Key] = reader.Value();
                    }
                    submitted(CommandBuilder.Build(
                        affordance,
                        values
                    ).Params);
                    root.style.display = DisplayStyle.None;
                }
                catch (ArgumentException error)
                {
                    root.Add(new Label(error.Message));
                }
            }) { text = "CONFIRM" });
            root.Add(new Button(Close) { text = "CANCEL" });
        }

        public void Close()
        {
            root.Clear();
            readers.Clear();
            root.style.display = DisplayStyle.None;
        }

        private VisualElement CreateInput(
            ParamSpec parameter,
            Action<Name, Func<object>> register = null
        )
        {
            register ??= (name, reader) => readers[name] = reader;
            var labels = new List<string>();
            foreach (var option in parameter.Options ?? new List<ParamOption>())
            {
                labels.Add(option.Label);
            }

            switch (parameter.Kind)
            {
                case ParamSpecKind.Bool:
                    var toggle = new Toggle();
                    register(parameter.Name, () => toggle.value);
                    return toggle;
                case ParamSpecKind.Int:
                    var number = new IntegerField
                    {
                        value = (int)(parameter.MinValue ?? 0)
                    };
                    register(parameter.Name, () => number.value);
                    return number;
                case ParamSpecKind.Text:
                    var text = new TextField
                    {
                        maxLength = (int)(parameter.MaxLength ?? 400)
                    };
                    register(parameter.Name, () => text.value);
                    return text;
                case ParamSpecKind.IdList:
                    if (parameter.MaxItems == 1)
                    {
                        var single = new DropdownField(labels, 0);
                        register(parameter.Name, () =>
                            new List<string> { parameter.Options[single.index].Value });
                        return single;
                    }
                    var list = new ScrollView();
                    var toggles = new List<Toggle>();
                    foreach (var option in parameter.Options)
                    {
                        var entry = new Toggle(option.Label) { userData = option.Value };
                        toggles.Add(entry);
                        list.Add(entry);
                    }
                    register(parameter.Name, () =>
                    {
                        var selected = new List<string>();
                        foreach (var entry in toggles)
                        {
                            if (entry.value)
                            {
                                selected.Add((string)entry.userData);
                            }
                        }
                        return selected;
                    });
                    return list;
                case ParamSpecKind.Demand:
                    var kinds = parameter.DemandKinds ?? new List<DemandSpec>();
                    var demandLabels = new List<string>();
                    foreach (var kind in kinds)
                    {
                        demandLabels.Add(kind.Label);
                    }
                    var demandKind = new DropdownField(demandLabels, 0);
                    var fields = new VisualElement();
                    var fieldReaders = new Dictionary<Name, Func<object>>();
                    void ShowFields()
                    {
                        fields.Clear();
                        fieldReaders.Clear();
                        var demand = kinds[demandKind.index];
                        foreach (var field in demand.Fields)
                        {
                            var row = new VisualElement();
                            row.Add(new Label(field.Name.ToString()));
                            row.Add(CreateInput(
                                field,
                                (name, reader) => fieldReaders[name] = reader
                            ));
                            fields.Add(row);
                        }
                    }
                    demandKind.RegisterValueChangedCallback(_ => ShowFields());
                    if (kinds.Count > 0)
                    {
                        ShowFields();
                    }
                    register(parameter.Name, () =>
                    {
                        var selected = kinds[demandKind.index];
                        var values = new Dictionary<Name, object>();
                        foreach (var reader in fieldReaders)
                        {
                            values[reader.Key] = reader.Value();
                        }
                        return CommandBuilder.BuildDemand(selected, values);
                    });
                    var demandRoot = new VisualElement();
                    demandRoot.Add(demandKind);
                    demandRoot.Add(fields);
                    return demandRoot;
                default:
                    var dropdown = new DropdownField(labels, 0);
                    register(parameter.Name, () =>
                        parameter.Options[dropdown.index].Value);
                    return dropdown;
            }
        }
    }
}
