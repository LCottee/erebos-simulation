using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using HA.Core.Generated;
using UnityEngine;

namespace HiddenAgenda.Net
{
    public sealed class EventStream
    {
        private static readonly TimeSpan SilenceTimeout = TimeSpan.FromSeconds(40);
        private static readonly TimeSpan[] Backoff =
        {
            TimeSpan.FromSeconds(0.5),
            TimeSpan.FromSeconds(1),
            TimeSpan.FromSeconds(2),
            TimeSpan.FromSeconds(5)
        };

        private readonly Uri baseUrl;
        private readonly string token;
        private readonly BackendClient client;
        private readonly PlayerViewStore store;
        private readonly MainThreadDispatcher dispatcher;
        private string currentRunId;
        private CancellationToken lifetimeToken;
        private int resyncing;

        public event Action<object> EnvelopeReceived;

        public EventStream(
            Uri baseUrl,
            string token,
            BackendClient client,
            PlayerViewStore store,
            MainThreadDispatcher dispatcher
        )
        {
            this.baseUrl = baseUrl;
            this.token = token;
            this.client = client;
            this.store = store;
            this.dispatcher = dispatcher;
        }

        public async Task ConnectAsync(
            string runId,
            CancellationToken cancellationToken
        )
        {
            currentRunId = runId;
            lifetimeToken = cancellationToken;
            var attempt = 0;
            while (!cancellationToken.IsCancellationRequested)
            {
                using var socket = new ClientWebSocket();
                socket.Options.SetRequestHeader("Authorization", $"Bearer {token}");
                socket.Options.SetRequestHeader("X-HA-Protocol", "1");
                try
                {
                    await socket.ConnectAsync(
                        StreamUri(runId),
                        cancellationToken
                    );
                    attempt = 0;
                    await Resync(runId, cancellationToken);
                    await ReceiveLoop(socket, cancellationToken);
                }
                catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
                {
                }
                catch (WebSocketException exception)
                {
                    Debug.LogWarning($"WebSocket disconnected: {exception.Message}");
                }
                catch (HttpRequestException exception)
                {
                    Debug.LogWarning($"WebSocket connection failed: {exception.Message}");
                }
                catch (BackendError exception)
                {
                    Debug.LogWarning($"WebSocket catch-up failed: {exception.Message}");
                }

                if (cancellationToken.IsCancellationRequested)
                {
                    return;
                }

                var delay = Backoff[Math.Min(attempt, Backoff.Length - 1)];
                attempt++;
                await Task.Delay(delay, cancellationToken);
            }
        }

        private Uri StreamUri(string runId)
        {
            var builder = new UriBuilder(baseUrl);
            builder.Scheme = baseUrl.Scheme == Uri.UriSchemeHttps ? "wss" : "ws";
            builder.Path = $"/v1/runs/{Uri.EscapeDataString(runId)}/stream";
            return builder.Uri;
        }

        private async Task ReceiveLoop(
            ClientWebSocket socket,
            CancellationToken cancellationToken
        )
        {
            var buffer = new byte[8192];
            while (
                !cancellationToken.IsCancellationRequested &&
                socket.State == WebSocketState.Open
            )
            {
                using var timeout = CancellationTokenSource.CreateLinkedTokenSource(
                    cancellationToken
                );
                timeout.CancelAfter(SilenceTimeout);
                using var message = new MemoryStream();
                WebSocketReceiveResult result;
                do
                {
                    result = await socket.ReceiveAsync(
                        new ArraySegment<byte>(buffer),
                        timeout.Token
                    );
                    if (result.MessageType == WebSocketMessageType.Close)
                    {
                        return;
                    }

                    message.Write(buffer, 0, result.Count);
                } while (!result.EndOfMessage);

                Dispatch(Encoding.UTF8.GetString(message.ToArray()));
            }
        }

        private async Task Resync(
            string runId,
            CancellationToken cancellationToken
        )
        {
            var since = await client.GetViewSince(
                runId,
                store.LastSeq,
                cancellationToken
            );
            if (since.Gap && since.View != null)
            {
                dispatcher.Enqueue(() => store.Reset(since.View));
                return;
            }

            foreach (var envelope in since.Envelopes)
            {
                Dispatch(EnvelopeReader.Serialize(envelope));
            }
        }

        public void Dispatch(string json)
        {
            var (header, payload) = EnvelopeReader.Read(json);
            dispatcher.Enqueue(() =>
            {
                if (!store.Accept(header.Seq))
                {
                    if (store.HasGap(header.Seq))
                    {
                        RequestResync();
                    }
                    return;
                }

                if (payload is RunReadyPayload ready)
                {
                    store.Reset(ready.View, header.Seq);
                    EnvelopeReceived?.Invoke(payload);
                }
                else if (payload is ViewDelta delta)
                {
                    store.Apply(delta);
                }
                else
                {
                    EnvelopeReceived?.Invoke(payload);
                }
            });
        }

        private void RequestResync()
        {
            if (string.IsNullOrEmpty(currentRunId) ||
                lifetimeToken.IsCancellationRequested ||
                Interlocked.Exchange(ref resyncing, 1) != 0)
            {
                return;
            }

            _ = ResyncAfterGap();
        }

        private async Task ResyncAfterGap()
        {
            try
            {
                await Resync(currentRunId, lifetimeToken);
            }
            catch (OperationCanceledException) when (lifetimeToken.IsCancellationRequested)
            {
            }
            catch (BackendError exception)
            {
                Debug.LogWarning($"WebSocket catch-up failed: {exception.Message}");
            }
            catch (HttpRequestException exception)
            {
                Debug.LogWarning($"WebSocket catch-up failed: {exception.Message}");
            }
            finally
            {
                Interlocked.Exchange(ref resyncing, 0);
            }
        }
    }
}
