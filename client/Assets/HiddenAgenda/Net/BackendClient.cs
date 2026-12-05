using System;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using HA.Core.Generated;

namespace HiddenAgenda.Net
{
    public sealed class BackendClient
    {
        private readonly Uri baseUrl;
        private readonly string token;
        private readonly HttpClient http;

        public BackendClient(Uri baseUrl, string token, HttpClient http)
        {
            this.baseUrl = new Uri(baseUrl.ToString().TrimEnd('/') + "/");
            this.token = token;
            this.http = http;
        }

        public Task<Health> Health(CancellationToken cancellationToken = default)
        {
            return Send<Health>(
                HttpMethod.Get,
                "v1/health",
                null,
                cancellationToken
            );
        }

        public Task<RunCreated> CreateRun(
            CreateRun request,
            CancellationToken cancellationToken = default
        )
        {
            return Send<RunCreated>(
                HttpMethod.Post,
                "v1/runs",
                request,
                cancellationToken
            );
        }

        public Task<RunList> ListRuns(CancellationToken cancellationToken = default)
        {
            return Send<RunList>(
                HttpMethod.Get,
                "v1/runs",
                null,
                cancellationToken
            );
        }

        public Task<RunMeta> GetRun(
            string runId,
            CancellationToken cancellationToken = default
        )
        {
            return Send<RunMeta>(
                HttpMethod.Get,
                $"v1/runs/{Uri.EscapeDataString(runId)}",
                null,
                cancellationToken
            );
        }

        public Task<PlayerView> Resume(
            string runId,
            CancellationToken cancellationToken = default
        )
        {
            return Send<PlayerView>(
                HttpMethod.Post,
                $"v1/runs/{Uri.EscapeDataString(runId)}/resume",
                null,
                cancellationToken
            );
        }

        public Task<PlayerView> GetView(
            string runId,
            CancellationToken cancellationToken = default
        )
        {
            return Send<PlayerView>(
                HttpMethod.Get,
                $"v1/runs/{Uri.EscapeDataString(runId)}/view",
                null,
                cancellationToken
            );
        }

        public Task<ViewSince> GetViewSince(
            string runId,
            long sequence,
            CancellationToken cancellationToken = default
        )
        {
            return Send<ViewSince>(
                HttpMethod.Get,
                $"v1/runs/{Uri.EscapeDataString(runId)}/view?since={sequence}",
                null,
                cancellationToken
            );
        }

        public Task<CommandAccepted> Submit(
            string runId,
            Command command,
            CancellationToken cancellationToken = default
        )
        {
            return Send<CommandAccepted>(
                HttpMethod.Post,
                $"v1/runs/{Uri.EscapeDataString(runId)}/actions",
                command,
                cancellationToken
            );
        }

        public Task<PlayerNotes> PutNotes(
            string runId,
            PlayerNotes notes,
            CancellationToken cancellationToken = default
        )
        {
            return Send<PlayerNotes>(
                HttpMethod.Put,
                $"v1/runs/{Uri.EscapeDataString(runId)}/notes",
                notes,
                cancellationToken
            );
        }

        public Task<DebriefManifest> GetDebriefManifest(
            string runId,
            CancellationToken cancellationToken = default
        )
        {
            return Send<DebriefManifest>(
                HttpMethod.Get,
                $"v1/runs/{Uri.EscapeDataString(runId)}/debrief",
                null,
                cancellationToken
            );
        }

        public Task<DebriefSection> GetDebriefSection(
            string runId,
            string name,
            CancellationToken cancellationToken = default
        )
        {
            return Send<DebriefSection>(
                HttpMethod.Get,
                $"v1/runs/{Uri.EscapeDataString(runId)}/debrief/sections/{Uri.EscapeDataString(name)}",
                null,
                cancellationToken
            );
        }

        public Task Shutdown(CancellationToken cancellationToken = default)
        {
            return SendNoContent(
                HttpMethod.Post,
                "v1/system/shutdown",
                cancellationToken
            );
        }

        internal HttpRequestMessage CreateRequest(
            HttpMethod method,
            string path,
            object body
        )
        {
            var request = new HttpRequestMessage(method, new Uri(baseUrl, path));
            request.Headers.TryAddWithoutValidation("Authorization", $"Bearer {token}");
            request.Headers.TryAddWithoutValidation("X-HA-Protocol", "1");
            if (body != null)
            {
                request.Content = new StringContent(
                    EnvelopeReader.Serialize(body),
                    Encoding.UTF8,
                    "application/json"
                );
            }

            return request;
        }

        private async Task<T> Send<T>(
            HttpMethod method,
            string path,
            object body,
            CancellationToken cancellationToken
        )
        {
            using var request = CreateRequest(method, path, body);
            using var response = await http.SendAsync(request, cancellationToken);
            var json = await response.Content.ReadAsStringAsync();
            ThrowForError(response.StatusCode, json);
            return EnvelopeReader.Deserialize<T>(json);
        }

        private async Task SendNoContent(
            HttpMethod method,
            string path,
            CancellationToken cancellationToken
        )
        {
            using var request = CreateRequest(method, path, null);
            using var response = await http.SendAsync(request, cancellationToken);
            var json = await response.Content.ReadAsStringAsync();
            ThrowForError(response.StatusCode, json);
        }

        private static void ThrowForError(HttpStatusCode status, string json)
        {
            if ((int)status is >= 200 and <= 299)
            {
                return;
            }

            var body = EnvelopeReader.Deserialize<ErrorBody>(json);
            throw new BackendError(
                status,
                body.Error.Code,
                body.Error.Message,
                body.Error.Affordances
            );
        }
    }
}
