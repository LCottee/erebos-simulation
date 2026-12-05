using System;
using System.Net;

namespace HiddenAgenda.Net
{
    public sealed class BackendError : Exception
    {
        public HttpStatusCode Status { get; }
        public string Code { get; }

        public BackendError(HttpStatusCode status, string code, string message)
            : base(message)
        {
            Status = status;
            Code = code;
        }
    }
}
