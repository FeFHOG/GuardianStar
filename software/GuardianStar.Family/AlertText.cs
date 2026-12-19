using System.Text.Json;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

internal static class AlertText
{
    private static string Sensor(DeviceEvent item) =>
        item.Data.TryGetProperty("sensor_type", out var field) && field.ValueKind == JsonValueKind.String
            ? field.GetString()! : "";

    public static bool Simulated(DeviceEvent item) =>
        item.Data.TryGetProperty("simulated", out var flag) && flag.ValueKind == JsonValueKind.True;

    public static string Heading(DeviceEvent item) => item.Kind switch
    {
        "contact_call" => "长辈请求联系",
        "contact_message" => "亲情消息",
        "care" => "关怀提醒",
        "memoir" => "本周回忆",
        "alert" => Sensor(item) switch
        {
            "FALL_DETECT" => "疑似跌倒",
            "PHYSICAL_SOS" => "SOS 求救",
            "GEOFENCE_EXIT" => "离开安全区域",
            "HEART_RATE_ALERT" => "心率异常",
            "POSSIBLE_LOST" => "可能迷路",
            _ => "设备安全告警"
        },
        _ => "设备消息"
    };

    public static string Title(DeviceEvent item) => Simulated(item)
        ? $"【模拟测试】{Heading(item)}"
        : item.Kind == "alert" ? $"{Heading(item)}，请尽快联系长辈" : Heading(item);

    public static IEnumerable<(string Label, string Value, string Unit)> Metrics(DeviceEvent item)
    {
        if (Sensor(item) != "FALL_DETECT" || !item.Data.TryGetProperty("metrics", out var data)
            || data.ValueKind != JsonValueKind.Object) yield break;
        foreach (var (key, label, unit) in new[] {
            ("impact_g", "冲击", " g"), ("tilt_angle_deg", "倾斜", "°"), ("still_sec", "静止", " 秒") })
            if (data.TryGetProperty(key, out var value) && value.ValueKind == JsonValueKind.Number
                && value.TryGetDouble(out var number) && double.IsFinite(number))
                yield return (label, number.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture), unit);
    }

    public static string? Measurements(DeviceEvent item)
    {
        var parts = Metrics(item).Select(m => m.Label + " " + m.Value + m.Unit).ToArray();
        return parts.Length > 0 ? string.Join(" · ", parts) : null;
    }
}
