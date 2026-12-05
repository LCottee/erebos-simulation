using System;
using System.Collections.Generic;
using HA.Core.Generated;
using UnityEngine.UIElements;

namespace HiddenAgenda.UI
{
    public sealed class AffordancePicker
    {
        private readonly VisualElement root;
        private readonly Dictionary<Name, Func<object>> readers = new();

        public AffordancePicker(VisualElement host)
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
            }) { text = "CONFIRM" });
        }

        private VisualElement CreateInput(ParamSpec parameter)
        {
            var labels = new List<string>();
            foreach (var option in parameter.Options ?? new List<ParamOption>())
            {
                labels.Add(option.Label);
            }

            switch (parameter.Kind)
            {
                case ParamSpecKind.Bool:
                    var toggle = new Toggle();
                    readers[parameter.Name] = () => toggle.value;
                    return toggle;
                case ParamSpecKind.Int:
                    var number = new IntegerField
                    {
                        value = (int)(parameter.MinValue ?? 0)
                    };
                    readers[parameter.Name] = () => number.value;
                    return number;
                case ParamSpecKind.Text:
                    var text = new TextField
                    {
                        maxLength = (int)(parameter.MaxLength ?? 400)
                    };
                    readers[parameter.Name] = () => text.value;
                    return text;
                case ParamSpecKind.IdList:
                    var list = new ScrollView();
                    var toggles = new List<Toggle>();
                    foreach (var option in parameter.Options)
                    {
                        var entry = new Toggle(option.Label) { userData = option.Value };
                        toggles.Add(entry);
                        list.Add(entry);
                    }
                    readers[parameter.Name] = () =>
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
                    };
                    return list;
                case ParamSpecKind.Demand:
                    var demandKind = new DropdownField(labels, 0);
                    readers[parameter.Name] = () => new DemandDto
                    {
                        Kind = parameter.DemandKinds.Count == 0
                            ? string.Empty
                            : parameter.DemandKinds[demandKind.index].Kind
                    };
                    return demandKind;
                default:
                    var dropdown = new DropdownField(labels, 0);
                    readers[parameter.Name] = () =>
                        parameter.Options[dropdown.index].Value;
                    return dropdown;
            }
        }
    }
}
