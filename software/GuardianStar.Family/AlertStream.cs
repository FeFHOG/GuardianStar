using System.Net.WebSockets;
using System.Runtime.CompilerServices;
using System.Text.Json;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

internal static class AlertStream
{
    public static async IAsyncEnumerable<TimelineItem> Read(ClientWebSocket socket,
        [EnumeratorCancellation] CancellationToken token)
    {
        var bytes = new byte[8192];
        using var message = new MemoryStream();
        while (socket.State == WebSocketState.Open && !token.IsCancellationRequested)
        {
            var fragment = await socket.ReceiveAsync(bytes.AsMemory(), token);
            if (fragment.MessageType == WebSocketMessageType.Close) yield break;
            message.Write(bytes, 0, fragment.Count);
            if (message.Length > 10_000_000) throw new InvalidDataException("Event too large");
            if (!fragment.EndOfMessage) continue;
            var item = JsonSerializer.Deserialize<TimelineItem>(message.ToArray(), Wire.Json)
                ?? throw new InvalidDataException("Empty event");
            message.SetLength(0);
            yield return item;
        }
    }
}
