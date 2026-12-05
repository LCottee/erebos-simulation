using System;
using System.Net;
using System.Collections.Generic;
using HA.Core.Generated;

namespace HiddenAgenda.Net
{
    public sealed class BackendError : Exception
    {
        public HttpStatusCode Status { get; }
        public string Code { get; }
        public List<Affordance> Affordances { get; }

        public BackendError(
            HttpStatusCode status,
            string code,
            string message,
            List<Affordance> affordances = null
        )
            : base(message)
        {
            Status = status;
            Code = code;
            Affordances = affordances;
        }
    }
}
