using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using HA.Core.Generated;
using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class BackendProcess
    {
        public const string StationAlreadyInUse = "STATION ALREADY IN USE";
        public const string PayloadMissing = "PAYLOAD MISSING";
        public const string PayloadFailedIntegrity = "PAYLOAD FAILED INTEGRITY";
        public const string BringingSystemsOnline = "BRINGING SYSTEMS ONLINE";

        private readonly ClientConfig config;
        private readonly string executable;
        private readonly string dataDirectory;
        private readonly string modelsDirectory;
        private readonly string logPath;
        private Process process;
        private FileStream logStream;
        private StreamWriter logWriter;

        public string Token { get; private set; }
        public Uri BaseUrl { get; private set; }
        public BackendClient Client { get; private set; }

        public BackendProcess(ClientConfig config)
        {
            this.config = config;
            var backendDirectory = Path.Combine(
                Application.streamingAssetsPath,
                "backend"
            );
            var executableName =
                Application.platform == RuntimePlatform.WindowsPlayer ||
                Application.platform == RuntimePlatform.WindowsEditor
                    ? "hidden-agenda-backend.exe"
                    : "hidden-agenda-backend";
            executable = Path.Combine(backendDirectory, executableName);
            dataDirectory = Path.Combine(Application.persistentDataPath, "runs");
            modelsDirectory = Path.Combine(backendDirectory, "models");
            logPath = Path.Combine(Application.persistentDataPath, "logs", "backend.log");
        }

        public async Task<string> StartAsync(CancellationToken cancellationToken)
        {
            Launch();
            var usingDevBackend = TryUseDevBackend(out _, out _);
            var health = await WaitForHealth(cancellationToken);
            if (usingDevBackend && health.Llama.Status == LlamaStatusStatus.Missing)
            {
                return null;
            }
            if (health.Llama.Status == LlamaStatusStatus.Missing)
            {
                return PayloadMissing;
            }

            if (health.Llama.Status == LlamaStatusStatus.Error)
            {
                return PayloadFailedIntegrity;
            }

            if (health.Llama.Status == LlamaStatusStatus.Loading)
            {
                return await WaitForModel(cancellationToken);
            }

            return null;
        }

        public void Launch()
        {
            var usingDevBackend = TryUseDevBackend(
                out var devUrl,
                out var devToken
            );
            if (usingDevBackend)
            {
                BaseUrl = devUrl;
                Token = devToken;
                Client = CreateHttpClient();
            }
            else
            {
                LaunchPackagedBackend();
            }
        }

        public async Task ShutdownAsync()
        {
            if (Client != null)
            {
                try
                {
                    await Client.Shutdown();
                }
                catch (HttpRequestException)
                {
                }
                catch (BackendError)
                {
                }
            }

            if (process == null)
            {
                DisposeLog();
                return;
            }

            var deadline = DateTime.UtcNow.AddSeconds(config.shutdownGraceS);
            while (!process.HasExited && DateTime.UtcNow < deadline)
            {
                await Task.Yield();
            }

            if (!process.HasExited)
            {
                KillProcessTree();
                await Task.Yield();
            }

            DisposeLog();
        }

        public static string BuildArguments(
            int port,
            int parentPid,
            string dataDirectory,
            string modelsDirectory
        )
        {
            return
                $"--port {port} --parent-pid {parentPid} " +
                $"--data-dir {Quote(dataDirectory)} " +
                $"--models-dir {Quote(modelsDirectory)}";
        }

        public static bool IsLoopbackUrl(string value, out Uri url)
        {
            if (!Uri.TryCreate(value, UriKind.Absolute, out url))
            {
                return false;
            }

            return
                (url.Scheme == Uri.UriSchemeHttp || url.Scheme == Uri.UriSchemeHttps) &&
                (url.Host == "127.0.0.1" || url.Host == "localhost" || url.Host == "::1");
        }

        private void LaunchPackagedBackend()
        {
            var port = FindFreePort();
            Token = GenerateToken();
            BaseUrl = new Uri($"http://127.0.0.1:{port}");
            Directory.CreateDirectory(dataDirectory);
            Directory.CreateDirectory(Path.GetDirectoryName(logPath)!);
            var isWindows =
                Application.platform == RuntimePlatform.WindowsPlayer ||
                Application.platform == RuntimePlatform.WindowsEditor;
            var arguments = BuildArguments(
                port,
                Process.GetCurrentProcess().Id,
                dataDirectory,
                modelsDirectory
            );
            var modelId = SmallestEligibleModel();
            if (!isWindows || modelId == null)
            {
                var start = new ProcessStartInfo
                {
                    FileName = executable,
                    Arguments = arguments,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    CreateNoWindow = true
                };
                start.Environment["HA_TOKEN"] = Token;
                if (modelId != null)
                {
                    start.Environment["HA_PROVIDER"] = "local";
                    start.Environment["HA_LOCAL_MODEL_ID"] = modelId;
                    start.Environment["HA_HARDWARE_TIER"] = "min";
                }
                process = Process.Start(start);
            }
            else
            {
                var start = new ProcessStartInfo
                {
                    FileName = executable,
                    Arguments = arguments,
                    UseShellExecute = true,
                    WindowStyle = ProcessWindowStyle.Hidden
                };
                var previous = CaptureBackendEnvironment();
                try
                {
                    Environment.SetEnvironmentVariable("HA_TOKEN", Token);
                    Environment.SetEnvironmentVariable("HA_PROVIDER", "local");
                    Environment.SetEnvironmentVariable("HA_LOCAL_MODEL_ID", modelId);
                    Environment.SetEnvironmentVariable("HA_HARDWARE_TIER", "min");
                    process = Process.Start(start);
                }
                finally
                {
                    RestoreBackendEnvironment(previous);
                }
            }
            if (process == null)
            {
                throw new InvalidOperationException("The backend process did not start.");
            }

            if (!isWindows)
            {
                logStream = new FileStream(
                    logPath,
                    FileMode.Append,
                    FileAccess.Write,
                    FileShare.ReadWrite
                );
                logWriter = new StreamWriter(logStream, Encoding.UTF8) { AutoFlush = true };
                process.OutputDataReceived += (_, args) => WriteLog(args.Data);
                process.ErrorDataReceived += (_, args) => WriteLog(args.Data);
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
            }
            Client = CreateHttpClient();
        }

        private static Dictionary<string, string> CaptureBackendEnvironment()
        {
            var values = new Dictionary<string, string>();
            foreach (var name in new[]
            {
                "HA_TOKEN",
                "HA_PROVIDER",
                "HA_LOCAL_MODEL_ID",
                "HA_HARDWARE_TIER"
            })
            {
                values[name] = Environment.GetEnvironmentVariable(name);
            }
            return values;
        }

        private static void RestoreBackendEnvironment(
            Dictionary<string, string> previous
        )
        {
            foreach (var value in previous)
            {
                Environment.SetEnvironmentVariable(value.Key, value.Value);
            }
        }

        private async Task<Health> WaitForHealth(
            CancellationToken cancellationToken
        )
        {
            var deadline = TimeSpan.FromSeconds(config.healthTimeoutS);
            var elapsed = TimeSpan.Zero;
            while (elapsed < deadline)
            {
                if (process != null && process.HasExited && process.ExitCode == 3)
                {
                    throw new BackendBootException(StationAlreadyInUse);
                }

                try
                {
                    var health = await ProbeHealth(cancellationToken);
                    if (health.Status == HealthStatus.Ready)
                    {
                        return health;
                    }
                }
                catch (WebException)
                {
                }
                catch (TaskCanceledException) when (!cancellationToken.IsCancellationRequested)
                {
                }

                await Task.Delay(
                    TimeSpan.FromSeconds(config.healthPollS),
                    cancellationToken
                );
                elapsed += TimeSpan.FromSeconds(config.healthPollS);
            }

            throw new BackendBootException("BACKEND START TIMED OUT");
        }

        private async Task<string> WaitForModel(
            CancellationToken cancellationToken
        )
        {
            var deadline = TimeSpan.FromSeconds(config.modelLoadTimeoutS);
            var elapsed = TimeSpan.Zero;
            while (elapsed < deadline)
            {
                var health = await ProbeHealth(cancellationToken);
                if (health.Llama.Status == LlamaStatusStatus.Ready)
                {
                    return null;
                }

                if (health.Llama.Status == LlamaStatusStatus.Missing)
                {
                    return PayloadMissing;
                }

                if (health.Llama.Status == LlamaStatusStatus.Error)
                {
                    return PayloadFailedIntegrity;
                }

                await Task.Delay(
                    TimeSpan.FromSeconds(config.healthPollS),
                    cancellationToken
                );
                elapsed += TimeSpan.FromSeconds(config.healthPollS);
            }

            return PayloadFailedIntegrity;
        }

        private static int FindFreePort()
        {
            var listener = new TcpListener(IPAddress.Loopback, 0);
            listener.Start();
            var port = ((IPEndPoint)listener.LocalEndpoint).Port;
            listener.Stop();
            return port;
        }

        private static string GenerateToken()
        {
            var bytes = new byte[32];
            using var random = RandomNumberGenerator.Create();
            random.GetBytes(bytes);
            var hex = new StringBuilder(bytes.Length * 2);
            foreach (var value in bytes)
            {
                hex.Append(value.ToString("x2"));
            }

            return hex.ToString();
        }

        private string SmallestEligibleModel()
        {
            var manifestPath = Path.Combine(modelsDirectory, "manifest.json");
            if (!File.Exists(manifestPath))
            {
                return null;
            }

            var manifest = JsonUtility.FromJson<ModelManifest>(
                File.ReadAllText(manifestPath)
            );
            if (manifest?.models == null)
            {
                return null;
            }

            var available = new System.Collections.Generic.List<ModelManifestEntry>();
            foreach (var model in manifest.models)
            {
                if (File.Exists(Path.Combine(modelsDirectory, model.filename)))
                {
                    available.Add(model);
                }
            }
            var minimumVram = available.Count == 0
                ? 0
                : available.Min(model => model.min_vram_gb);
            var selected = available
                .Where(model => model.min_vram_gb == minimumVram)
                .OrderBy(model => model.size_bytes)
                .FirstOrDefault();
            return selected?.model_id;
        }

        private static string Quote(string value)
        {
            return "\"" + value.Replace("\"", "\\\"") + "\"";
        }

        private BackendClient CreateHttpClient()
        {
            return new BackendClient(
                BaseUrl,
                Token,
                new HttpClient
                {
                    Timeout = TimeSpan.FromSeconds(config.healthRequestTimeoutS)
                }
            );
        }

        private Task<Health> ProbeHealth(CancellationToken cancellationToken)
        {
            return Task.Run(() =>
            {
                var request = WebRequest.CreateHttp(new Uri(BaseUrl, "v1/health"));
                request.Headers["Authorization"] = $"Bearer {Token}";
                request.Headers["X-HA-Protocol"] = "1";
                request.Timeout = (int)TimeSpan
                    .FromSeconds(config.healthRequestTimeoutS)
                    .TotalMilliseconds;
                using var response = (HttpWebResponse)request.GetResponse();
                using var reader = new StreamReader(response.GetResponseStream());
                return EnvelopeReader.Deserialize<Health>(reader.ReadToEnd());
            }, cancellationToken);
        }

        private void WriteLog(string line)
        {
            if (line != null)
            {
                logWriter?.WriteLine(line);
            }
        }

        private void DisposeLog()
        {
            logWriter?.Dispose();
            logStream?.Dispose();
            logWriter = null;
            logStream = null;
        }

        private void KillProcessTree()
        {
            var killTree = process.GetType().GetMethod("Kill", new[] { typeof(bool) });
            if (killTree == null)
            {
                process.Kill();
                return;
            }

            killTree.Invoke(process, new object[] { true });
        }

        private static bool TryUseDevBackend(out Uri url, out string token)
        {
#if HA_DEV
            var external = Environment.GetEnvironmentVariable("HA_BACKEND_URL");
            if (external != null && IsLoopbackUrl(external, out url))
            {
                token = Environment.GetEnvironmentVariable("HA_TOKEN");
                return !string.IsNullOrEmpty(token);
            }
#endif
            url = null;
            token = null;
            return false;
        }
    }

    public sealed class BackendBootException : Exception
    {
        public BackendBootException(string message)
            : base(message)
        {
        }
    }

    [Serializable]
    public sealed class ModelManifest
    {
        public ModelManifestEntry[] models;
    }

    [Serializable]
    public sealed class ModelManifestEntry
    {
        public string model_id;
        public string filename;
        public long size_bytes;
        public int min_vram_gb;
    }
}
