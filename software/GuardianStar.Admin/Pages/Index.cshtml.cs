using GuardianStar.Contracts;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using System.Text.Json;
using System.Text.Json.Nodes;

public class Dashboard(Target[] targets, CloudClient cloud, ILogger<Dashboard> logger) : PageModel
{
    public Target[] Targets => targets;
    public Target Device { get; private set; } = null!;
    public DeviceStatus? Status { get; private set; }
    public List<TimelineItem> Items { get; private set; } = [];
    public JsonObject Profile { get; private set; } = new();
    public long Version { get; private set; }
    public int Pending => Items.Count(i => i.AcknowledgedAtMs == null);
    public string Tab => Request.Query["tab"].FirstOrDefault() ?? "overview";
    public string Filter => Request.Query["filter"].FirstOrDefault() ?? "all";
    public int Number => int.TryParse(Request.Query["number"], out var n) ? n : 1;
    [TempData] public string? Notice { get; set; }
    public bool Unavailable { get; private set; }
    public DateTime Today => DateTime.UtcNow.AddHours(8).Date;
    public static DateTime Local(long ms) => DateTimeOffset.FromUnixTimeMilliseconds(Math.Clamp(ms,0,253402271999999)).UtcDateTime.AddHours(8);
    public static string Time(long? ms) => ms is > 0 ? Local(ms.Value).ToString("MM-dd HH:mm:ss") : "暂无记录";
    public static string Value(TimelineItem? item, string key) =>
        item?.Event.Data.TryGetProperty(key, out var value) == true ? value.ToString() : "—";
    public static string Kind(TimelineItem item) => Value(item, "sensor_type") switch
    {
        "PHYSICAL_SOS" => "紧急求助", "FALL_DETECT" => "跌倒告警",
        "GEOFENCE_EXIT" => "离开围栏", "HEART_RATE_ALERT" => "心率异常",
        "POSSIBLE_LOST" => "可能迷路", _ => "设备告警"
    };

    private bool Select(string? id)
    {
        var found = targets.FirstOrDefault(t => t.Id == id);
        if (found is null) return false;
        Device = found;
        cloud.Select(found);
        return true;
    }

    public async Task<IActionResult> OnGetAsync(string? id)
    {
        if (!Select(id ?? targets[0].Id) || Tab is not ("overview" or "alerts" or "tracks" or "settings")
            || Number is < 1 or > 100000 || Filter is not ("all" or "pending" or "done")) return BadRequest();
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(HttpContext.RequestAborted);
        deadline.CancelAfter(TimeSpan.FromSeconds(15));
        try
        {
            Status = await cloud.Get<DeviceStatus>("status", deadline.Token);
            if (Tab == "settings")
            {
                var config = await cloud.Get<ProfileUpdate>("profile", deadline.Token);
                Version = config.ProfileVersion;
                Profile = JsonNode.Parse(config.Profile.GetRawText())!.AsObject();
            }
            else Items = await cloud.Events(Tab == "tracks" ? "track" : "alert", deadline.Token);
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException or JsonException)
        {
            Unavailable = true;
            logger.LogWarning("Cloud read failed for {Device}: {Error}", Device.Id, e.GetType().Name);
        }
        return Page();
    }

    public async Task<IActionResult> OnPostLogoutAsync()
    {
        await HttpContext.SignOutAsync();
        return RedirectToPage("/Login");
    }

    public async Task<IActionResult> OnPostAckAsync(string id, string incident)
    {
        if (!Select(id) || string.IsNullOrWhiteSpace(incident) || incident.Length > 100 || incident is "." or ".."
            || incident.IndexOfAny(['/', '\\']) >= 0) return BadRequest();
        try
        {
            await cloud.Acknowledge(incident, HttpContext.RequestAborted);
            logger.LogInformation("Admin acknowledged {Device} event {Incident}", id, incident.ReplaceLineEndings(""));
            Notice = "已确认响应，设备将在下次同步时收到通知。";
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException)
        {
            Notice = "无法核实响应结果，请刷新告警记录后再试。";
        }
        return RedirectToPage(new { id, tab = "alerts", filter = Filter is "pending" or "done" ? Filter : "all" });
    }

    public async Task<IActionResult> OnPostSaveAsync(string id, long version, string? home, string? phone,
        string? terms, bool enabled, double? lat, double? lon, int? radius)
    {
        if (!Select(id) || !ModelState.IsValid || !Request.Form.ContainsKey("home") ||
            !Request.Form.ContainsKey("phone") || !Request.Form.ContainsKey("terms") || !Request.Form.ContainsKey("version") ||
            home?.Length > 200 || phone?.Length > 40 || terms?.Length > 2000 ||
            enabled && (lat is null or < -90 or > 90 || lon is null or < -180 or > 180 ||
                !double.IsFinite(lat.Value) || !double.IsFinite(lon.Value) || radius is null or < 20))
            return BadRequest("配置无效，请检查坐标和半径。");
        var words = (terms ?? "").Split(['，', ','], StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries);
        if (words.Length > 100) return BadRequest("最多填写 100 个话题。");
        try
        {
            var current = await cloud.Get<ProfileUpdate>("profile", HttpContext.RequestAborted);
            var data = JsonNode.Parse(current.Profile.GetRawText())!.AsObject();
            data["home_address"] = home ?? "";
            data["elder_phone"] = phone ?? "";
            data["taboo_terms"] = JsonSerializer.SerializeToNode(words);
            if (!enabled) data.Remove("geofence");
            else
            {
                var fence = data["geofence"] as JsonObject ?? new JsonObject();
                fence["center"] = new JsonObject { ["lat"] = lat, ["lon"] = lon };
                fence["radius_m"] = radius;
                data["geofence"] = fence;
            }
            if (version != current.ProfileVersion || !await cloud.Save(
                new ProfileUpdate(JsonSerializer.SerializeToElement(data), version), HttpContext.RequestAborted))
                Notice = "配置已被其他人修改。本次未保存，请核对最新内容。";
            else
            {
                logger.LogInformation("Admin updated {Device} from version {Version}", id, version);
                Notice = "已保存至云端，设备将在下次同步时读取配置。";
            }
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException or JsonException)
        {
            Notice = "无法核实保存结果，请刷新并核对配置版本。";
        }
        return RedirectToPage(new { id, tab = "settings" });
    }
}
