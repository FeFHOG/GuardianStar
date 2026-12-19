using System.Net.Http.Headers;
using System.Net.WebSockets;
using GuardianStar.Family;

var host = new Uri($"http://127.0.0.1:{int.Parse(args[0])}/v1/devices/test-board/");
var token = Environment.GetEnvironmentVariable("FamilyToken")!;
using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(20));
using var client = new HttpClient { BaseAddress = host };
client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
using var socket = new ClientWebSocket();
socket.Options.SetRequestHeader("Authorization", "Bearer " + token);
var uri = new UriBuilder(new Uri(host, $"updates?after={long.Parse(args[1])}")) { Scheme = "ws" };
await socket.ConnectAsync(uri.Uri, deadline.Token);
Console.WriteLine("READY");
string? pending = null;
await foreach (var item in AlertStream.Read(socket, deadline.Token))
{
    var e = item.Event;
    if (e.Kind == "alert_ack" && pending != null && e.Data.GetProperty("alert_id").GetString() == pending)
    {
        Console.WriteLine($"ACK {pending} {item.Cursor}");
        return;
    }
    if (e.Kind != "alert") continue;
    if (pending != null || item.AcknowledgedAtMs != null) throw new InvalidDataException("Unexpected duplicate");
    pending = e.EventId;
    Console.WriteLine($"{pending} {AlertText.Title(e)} {AlertText.Measurements(e)}");
    using var response = await client.PostAsync($"events/{Uri.EscapeDataString(pending)}/ack", null, deadline.Token);
    response.EnsureSuccessStatusCode();
}
throw new InvalidDataException("Missing acknowledgement");
