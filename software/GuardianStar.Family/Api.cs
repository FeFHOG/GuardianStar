using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Net.WebSockets;
using System.Text.Json;
using Android.Content;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

internal sealed record Connection(string Server, string Device, string Token)
{
    public Uri Endpoint(string path)
    {
        var host = new Uri(Server.TrimEnd('/') + "/", UriKind.Absolute);
        if (host.Scheme != "https" || host.UserInfo.Length != 0)
            throw new ArgumentException("服务器须使用 HTTPS");
        return new Uri(host, $"v1/devices/{Uri.EscapeDataString(Device)}/{path}");
    }

    public static ISharedPreferences Preferences(Context context) =>
        context.GetSharedPreferences("guardian-connection", FileCreationMode.Private)!;

    public static Connection Load(Context context, bool phone = false)
    {
        var preferences = Preferences(context);
        return new(preferences.GetString("server", "")!, preferences.GetString("device", "guardian-01")!,
            preferences.GetString(phone ? "device_token" : "family_token", "")!);
    }
}

internal sealed class Api(Connection connection)
{
    private static readonly HttpClient Http = new(new HttpClientHandler { AllowAutoRedirect = false })
    { Timeout = TimeSpan.FromSeconds(12) };

    public static async Task<Connection> Pair(string? qr)
    {
        const string prefix = "GS1:";
        const string server = "https://8.159.144.2";
        if (qr is null || !qr.StartsWith(prefix, StringComparison.Ordinal) || qr.Length != 52
            || !qr[4..].All(char.IsAsciiHexDigit))
            throw new InvalidOperationException("请使用守护星家属绑定二维码。");
        using var body = new ByteArrayContent(JsonSerializer.SerializeToUtf8Bytes(new { code = qr[4..] }));
        body.Headers.ContentType = new MediaTypeHeaderValue("application/json");
        using var response = await Http.PostAsync(server + "/v1/pair", body);
        if (response.StatusCode == HttpStatusCode.Unauthorized)
            throw new InvalidOperationException("绑定码已使用或过期，请申请新码。");
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        if (result.ValueKind != JsonValueKind.Object ||
            !result.TryGetProperty("device", out var id) || id.ValueKind != JsonValueKind.String ||
            !result.TryGetProperty("token", out var token) || token.ValueKind != JsonValueKind.String ||
            string.IsNullOrWhiteSpace(id.GetString()) || string.IsNullOrWhiteSpace(token.GetString()))
            throw new InvalidOperationException("绑定服务返回的信息不完整，请重新申请绑定码。");
        return new Connection(server, id.GetString()!, token.GetString()!);
    }

    public async Task<T> Get<T>(string path, CancellationToken token = default) =>
        await Send<T>(HttpMethod.Get, path, null, token);

    public async Task<T> Send<T>(HttpMethod method, string path, object? content, CancellationToken token = default)
    {
        using var request = new HttpRequestMessage(method, connection.Endpoint(path));
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", connection.Token);
        if (content is not null)
            request.Content = JsonContent.Create(content, options: Wire.Json);
        using var response = await Http.SendAsync(request, token);
        if (response.StatusCode == HttpStatusCode.Conflict)
            throw new InvalidOperationException("家属配置已更新，请重新加载后再保存。");
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<T>(Wire.Json, token))!;
    }

    public ClientWebSocket Socket()
    {
        var socket = new ClientWebSocket();
        socket.Options.SetRequestHeader("Authorization", "Bearer " + connection.Token);
        return socket;
    }

    public Uri SocketEndpoint(string path) => new UriBuilder(connection.Endpoint(path)) { Scheme = "wss" }.Uri;
}
