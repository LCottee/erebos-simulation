using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using HA.Core.Generated;

namespace HiddenAgenda.UI
{
    public static class CommandBuilder
    {
        public static Command Build(
            Affordance affordance,
            Dictionary<Name, object> values = null
        )
        {
            var selected = values ?? new Dictionary<Name, object>();
            var parameters = new CommandParams { Cameras = new List<string>() };
            foreach (var parameter in affordance.Params ?? new List<ParamSpec>())
            {
                var value = selected.TryGetValue(parameter.Name, out var supplied)
                    ? supplied
                    : DefaultValue(parameter);
                Validate(parameter, value);
                Apply(parameters, parameter.Name, value);
            }

            return new Command
            {
                AffordanceId = affordance.Id,
                ClientCmdId = Guid.NewGuid().ToString(),
                Params = parameters
            };
        }

        private static object DefaultValue(ParamSpec parameter)
        {
            return parameter.Kind switch
            {
                ParamSpecKind.Bool => false,
                ParamSpecKind.Int => parameter.MinValue ?? 0,
                ParamSpecKind.Text => string.Empty,
                ParamSpecKind.IdList => new List<string>(),
                ParamSpecKind.Demand when
                    parameter.DemandKinds != null &&
                    parameter.DemandKinds.Count > 0 =>
                    DefaultDemand(parameter.DemandKinds[0]),
                _ when parameter.Options != null && parameter.Options.Count > 0 =>
                    parameter.Options[0].Value,
                _ => null
            };
        }

        private static DemandDto DefaultDemand(DemandSpec demand)
        {
            var result = new DemandDto { Kind = demand.Kind };
            foreach (var field in demand.Fields)
            {
                Apply(result, field.Name, DefaultValue(field));
            }
            return result;
        }

        public static DemandDto BuildDemand(
            DemandSpec demand,
            Dictionary<Name, object> values
        )
        {
            var result = new DemandDto { Kind = demand.Kind };
            foreach (var field in demand.Fields)
            {
                var value = values.TryGetValue(field.Name, out var supplied)
                    ? supplied
                    : DefaultValue(field);
                Validate(field, value);
                Apply(result, field.Name, value);
            }
            return result;
        }

        private static void Validate(ParamSpec parameter, object value)
        {
            var required = parameter.ParamSpecRequired ?? true;
            if (required && value == null)
            {
                throw new ArgumentException(
                    $"A value is required for {parameter.Name}."
                );
            }

            if (parameter.Kind == ParamSpecKind.Text)
            {
                var text = Convert.ToString(value, CultureInfo.InvariantCulture);
                if (parameter.MaxLength.HasValue &&
                    text.Length > parameter.MaxLength.Value)
                {
                    throw new ArgumentException(
                        $"{parameter.Name} exceeds {parameter.MaxLength} characters."
                    );
                }
            }

            if (parameter.Kind == ParamSpecKind.Int)
            {
                var number = Convert.ToInt64(value, CultureInfo.InvariantCulture);
                if (parameter.MinValue.HasValue && number < parameter.MinValue.Value ||
                    parameter.MaxValue.HasValue && number > parameter.MaxValue.Value)
                {
                    throw new ArgumentOutOfRangeException(
                        parameter.Name.ToString(),
                        $"Value must be between {parameter.MinValue} and {parameter.MaxValue}."
                    );
                }
            }

            if (parameter.Kind == ParamSpecKind.IdList &&
                parameter.MaxItems.HasValue &&
                ((IEnumerable<object>)value).Count() > parameter.MaxItems.Value)
            {
                throw new ArgumentOutOfRangeException(
                    parameter.Name.ToString(),
                    $"Select at most {parameter.MaxItems.Value}."
                );
            }
        }

        private static void Apply(CommandParams parameters, Name name, object value)
        {
            if (value == null)
            {
                return;
            }

            var text = Convert.ToString(value, CultureInfo.InvariantCulture);
            switch (name)
            {
                case Name.Target: parameters.Target = text; break;
                case Name.Item: parameters.Item = text; break;
                case Name.Record: parameters.Record = text; break;
                case Name.Location: parameters.Location = text; break;
                case Name.Container: parameters.Container = text; break;
                case Name.Door: parameters.Door = text; break;
                case Name.Secret: parameters.Secret = text; break;
                case Name.Leverage: parameters.Leverage = text; break;
                case Name.Successor: parameters.Successor = text; break;
                case Name.Text: parameters.Text = text; break;
                case Name.Choice: parameters.Choice = text; break;
                case Name.Cameras:
                    parameters.Cameras = ((IEnumerable<string>)value).ToList();
                    break;
                case Name.Charge:
                    parameters.Charge = Enum.TryParse<Charge>(
                        text,
                        true,
                        out var charge
                    ) ? charge : null;
                    break;
                case Name.VoteYes: parameters.VoteYes = Convert.ToBoolean(value); break;
                case Name.Minutes:
                    parameters.Minutes = Convert.ToInt64(value, CultureInfo.InvariantCulture);
                    break;
                case Name.TFrom:
                    parameters.TFrom = Convert.ToInt64(value, CultureInfo.InvariantCulture);
                    break;
                case Name.TTo:
                    parameters.TTo = Convert.ToInt64(value, CultureInfo.InvariantCulture);
                    break;
                case Name.Demand: parameters.Demand = (DemandDto)value; break;
            }
        }

        private static void Apply(DemandDto demand, Name name, object value)
        {
            if (value == null)
            {
                return;
            }

            var text = Convert.ToString(value, CultureInfo.InvariantCulture);
            switch (name)
            {
                case Name.Target: demand.Target = text; break;
                case Name.Item: demand.Item = text; break;
                case Name.Location: demand.Location = text; break;
                case Name.Door: demand.Door = text; break;
                case Name.Secret: demand.Secret = text; break;
                case Name.Choice: demand.AccessTag = text; break;
                case Name.VoteYes: demand.VoteYes = Convert.ToBoolean(value); break;
                case Name.Charge:
                    demand.Charge = Enum.TryParse<Charge>(
                        text,
                        true,
                        out var charge
                    ) ? charge : null;
                    break;
            }
        }
    }
}
