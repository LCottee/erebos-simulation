using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Newtonsoft.Json.Linq;

namespace HiddenAgenda.Dev
{
    public sealed class DevClient
    {
        private readonly HttpClient http;
        private readonly Uri baseUrl;
        private readonly string token;

        public DevClient(Uri baseUrl, string token, HttpClient http = null)
        {
            this.baseUrl = baseUrl;
            this.token = token;
            this.http = http ?? new HttpClient();
        }

        public async Task<JObject> Truth(
            string runId,
            CancellationToken cancellationToken
        )
        {
            return JObject.Parse(await Get(
                $"v1/dev/runs/{Uri.EscapeDataString(runId)}/truth",
                cancellationToken
            ));
        }

        public async Task<JObject> Actor(
            string runId,
            string actorId,
            CancellationToken cancellationToken
        )
        {
            return JObject.Parse(await Get(
                $"v1/dev/runs/{Uri.EscapeDataString(runId)}/actors/" +
                Uri.EscapeDataString(actorId),
                cancellationToken
            ));
        }

        public async Task<JArray> Llm(
            string runId,
            CancellationToken cancellationToken
        )
        {
            return JArray.Parse(await Get(
                $"v1/dev/runs/{Uri.EscapeDataString(runId)}/llm",
                cancellationToken
            ));
        }

        public async Task<List<JObject>> Actors(
            string runId,
            IEnumerable<string> actorIds,
            CancellationToken cancellationToken
        )
        {
            var actors = new List<JObject>();
            foreach (var actorId in actorIds)
            {
                var actor = await Actor(runId, actorId, cancellationToken);
                actor["actor_id"] = actorId;
                actors.Add(actor);
            }
            return actors;
        }

        private async Task<string> Get(
            string path,
            CancellationToken cancellationToken
        )
        {
            using var request = new HttpRequestMessage(
                HttpMethod.Get,
                new Uri(baseUrl, path)
            );
            request.Headers.TryAddWithoutValidation(
                "Authorization",
                $"Bearer {token}"
            );
            request.Headers.TryAddWithoutValidation("X-HA-Protocol", "1");
            using var response = await http.SendAsync(
                request,
                cancellationToken
            );
            response.EnsureSuccessStatusCode();
            return await response.Content.ReadAsStringAsync();
        }
    }
}
