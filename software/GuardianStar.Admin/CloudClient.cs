using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using System.Text.RegularExpressions;
using GuardianStar.Contracts;

public sealed class Target
{
    public string Id { get; init; } = "";
    public string Name { get; init; } = "";
    public string Url { get; init; } = "";
    public string Token { get; init; } = "";
    public bool Valid() => Regex.IsMatch(Id, @"^[a-zA-Z0-9_-]{1,80}\z") && Token.Length >= 24 &&
        Uri.TryCreate(Url, UriKind.Absolute, out var uri) && uri.UserInfo + uri.Query + uri.Fragment == "" &&
        (uri.Scheme == "https" || uri.Scheme == "http" && uri.IsLoopback);
}

public sealed class CloudClient(IHttpClientFactory factory)
{
    private readonly HttpClient client = factory.CreateClient("cloud");

    public void Select(Target target)
    {
        client.BaseAddress = new Uri($"{target.Url.TrimEnd('/')}/v1/devices/{target.Id}/");
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", target.Token);
    }

    public async Task<T> Get<T>(string path, CancellationToken ct) =>
        await client.GetFromJsonAsync<T>(path, Wire.Json, ct) ?? throw new JsonException();

    public async Task<List<TimelineItem>> Events(string kind, CancellationToken ct)
    {
        List<TimelineItem> items = [];
        long cursor = 0;
        while (true)
        {
            var batch = await Get<TimelineItem[]>($"events?kind={kind}&after={cursor}", ct);
            foreach (var item in batch)
            {
                if (item.Cursor <= cursor || item.Event.Kind != kind) throw new JsonException();
                cursor = item.Cursor;
                items.Add(item);
            }
            if (batch.Length < 100) break;
        }
        return items.OrderByDescending(i => i.Event.TimestampMs).ToList();
    }

    public async Task Acknowledge(string id, CancellationToken ct)
    {
        using var result = await client.PostAsync($"events/{Uri.EscapeDataString(id)}/ack", null, ct);
        result.EnsureSuccessStatusCode();
    }

    public async Task<bool> Save(ProfileUpdate update, CancellationToken ct)
    {
        using var result = await client.PutAsJsonAsync("profile", update, Wire.Json, ct);
        if (result.StatusCode == HttpStatusCode.Conflict) return false;
        result.EnsureSuccessStatusCode();
        return true;
    }
}
