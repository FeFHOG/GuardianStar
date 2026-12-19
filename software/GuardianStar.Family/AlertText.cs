using System.Text.Json;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

internal static class AlertText
{
    private static string Sensor(DeviceEvent item) =>
        item.Data.TryGetProperty("sensor_type", out var field) && field.ValueKind == JsonValueKind.String
            ? field.GetString()! : "";

    public static string Title(DeviceEvent item) => item.Kind == "alert" ? Sensor(item) switch
    {
        "FALL_DETECT" => "长辈可能跌倒，请尽快联系",
        "PHYSICAL_SOS" => "收到长辈 SOS 求救",
        "GEOFENCE_EXIT" => "长辈已离开安全区域",
        "HEART_RATE_ALERT" => "心率异常提醒",
        "POSSIBLE_LOST" => "长辈可能迷路",
        _ => "设备安全告警"
    } : item.Kind;

    public static string? Measurements(DeviceEvent item)
    {
        if (Sensor(item) != "FALL_DETECT" || !item.Data.TryGetProperty("metrics", out var data)
            || data.ValueKind != JsonValueKind.Object) return null;
        var parts = new List<string>();
        foreach (var (key, label, unit) in new[] {
            ("impact_g", "冲击", " g"), ("tilt_angle_deg", "倾斜", "°"), ("still_sec", "静止", " 秒") })
            if (data.TryGetProperty(key, out var value) && value.ValueKind == JsonValueKind.Number
                && value.TryGetDouble(out var number) && double.IsFinite(number))
                parts.Add($"{label} {number:0.##}{unit}");
        return parts.Count > 0 ? string.Join(" · ", parts) : null;
    }
}
