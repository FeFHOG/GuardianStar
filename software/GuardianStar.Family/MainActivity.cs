using System.Net.WebSockets;
using System.Text.Json;
using System.Text.Json.Nodes;
using Android.App;
using Android.Content;
using Android.Content.PM;
using Android.Graphics;
using Android.Locations;
using Android.Media;
using Android.OS;
using Android.Text;
using Android.Views;
using Android.Widget;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

[Activity(Theme = "@android:style/Theme.Material.Light.NoActionBar", Label = "守护星", MainLauncher = true, Exported = true)]
public sealed partial class MainActivity : Activity
{
    private LinearLayout panel = null!;
    private TextView status = null!;
    private LinearLayout body = null!;
    private Api Family => new(Connection.Load(this));

    protected override void OnCreate(Bundle? bundle)
    {
        base.OnCreate(bundle);
        Shell();
        Page("家庭守护", 0, "正在加载设备状态…");
        if (Intent?.GetStringExtra("event_id") is { } item)
            Perform(() => Detail(item));
        else if (Connection.Load(this).Token.Length > 0)
        {
            Perform(async () =>
            {
                var started = TryStartMonitoring();
                await ShowDashboard();
                if (!started) status.Text = "告警服务未启动，请检查后台运行权限。";
            });
        }
        else Welcome();
    }

    private bool TryStartMonitoring()
    {
        try { return StartForegroundService(new Intent(this, typeof(AlertService))) is not null; }
        catch (Java.Lang.IllegalStateException) { return false; }
        catch (Java.Lang.SecurityException) { return false; }
    }

    private void Perform(Func<Task> run) => _ = Guard(run);

    private async Task Guard(Func<Task> run)
    {
        try { await run(); }
        catch (Exception error)
        {
            RunOnUiThread(() => status.Text = Explain(error));
        }
    }

    private static string Explain(Exception error)
    {
        for (Exception? e = error; e != null; e = e.InnerException)
        {
            if (e is System.Security.Authentication.AuthenticationException ||
                e.GetType().Name.Contains("SSLHandshake", StringComparison.OrdinalIgnoreCase) ||
                e is HttpRequestException { HttpRequestError: HttpRequestError.SecureConnectionError })
                return "安全连接验证失败。请检查手机日期和时间，或切换网络重试。";
        }
        return error switch
        {
            HttpRequestException { StatusCode: System.Net.HttpStatusCode.Unauthorized } => "连接凭据无效，请到连接设置重新绑定。",
            HttpRequestException { StatusCode: System.Net.HttpStatusCode.TooManyRequests } => "请求太频繁，请稍等一分钟再试。",
            HttpRequestException { StatusCode: { } code } => $"服务器返回 HTTP {(int)code}，请稍后重试。",
            HttpRequestException => "暂时连不上守护星服务，请切换网络后重试。",
            System.OperationCanceledException => "连接超时，请检查网络后重试。",
            JsonException => "未能读取服务器返回的数据，请稍后重试。",
            Java.Lang.SecurityException => "当前操作缺少系统权限，请在应用设置中检查授权。",
            InvalidOperationException => error.Message,
            _ => $"操作未完成（{error.GetType().Name}），请稍后再试。"
        };
    }

    private void Button(LinearLayout host, string text, Action action)
    {
        ActionButton(host, text, action, text.StartsWith("保存") || text.StartsWith("确认") || text == "打开拨号器");
    }

    private void Text(string value)
    {
        if (string.IsNullOrWhiteSpace(value)) return;
        body.AddView(Label(value, 15, Muted), Layout(14));
    }

    private LinearLayout Section(string title)
    {
        var section = Card();
        section.AddView(Label(title, 18, Ink, true));
        return section;
    }

    private EditText Input(string label, string value, bool password = false, LinearLayout? group = null)
    {
        var host = group ?? body;
        host.AddView(Label(label, 14, Muted), Layout(12));
        var edit = new EditText(this) { Text = value, TextSize = 16, Background = Fill(group == null ? Paper : Mist, 12) };
        edit.SetSingleLine(true);
        edit.SetTextColor(C(Ink));
        edit.SetPadding(Dp(14), Dp(12), Dp(14), Dp(12));
        if (password) edit.InputType = InputTypes.ClassText | InputTypes.TextVariationPassword;
        host.AddView(edit, Layout(6));
        return edit;
    }

    private void Settings()
    {
        Page("连接设置", 3, "扫码绑定会自动填写服务地址与设备信息。");
        var current = Connection.Load(this);
        var pairing = Section(current.Token.Length == 0 ? "连接守护星" : "已绑定设备");
        if (current.Token.Length > 0)
            pairing.AddView(Label(current.Device, 18, Accent, true), Layout(6));
        PairButtons(pairing);
        var advanced = Stack();
        ActionButton(body, "手动配置服务与密钥", () =>
            advanced.Visibility = advanced.Visibility == ViewStates.Gone ? ViewStates.Visible : ViewStates.Gone);
        advanced.Visibility = ViewStates.Gone;
        advanced.Background = Fill(Paper, 18);
        advanced.SetPadding(Dp(16), Dp(4), Dp(16), Dp(16));
        body.AddView(advanced, Layout(12));
        var host = Input("服务 HTTPS 地址", current.Server, false, advanced);
        var device = Input("设备编号", current.Device, false, advanced);
        var family = Input("家属密钥", current.Token, true, advanced);
        var phone = Input("手机预案设备密钥（选填）", Connection.Load(this, true).Token, true, advanced);
        Button(advanced, "保存连接并开启告警通知", () => Perform(async () =>
        {
            var candidate = new Connection(host.Text!.Trim(), device.Text!.Trim(), family.Text!.Trim());
            await SaveConnection(candidate, phone.Text?.Trim() ?? "");
        }));
    }

    private async Task SaveConnection(Connection candidate, string phoneToken, bool paired = false)
    {
        if (!paired) await new Api(candidate).Get<DeviceStatus>("status");
        Connection.Preferences(this).Edit()!.PutString("server", candidate.Server)!
            .PutString("device", candidate.Device)!.PutString("family_token", candidate.Token)!
            .PutString("device_token", phoneToken)!.Apply();
        status.Text = "已绑定 " + candidate.Device;
        if (OperatingSystem.IsAndroidVersionAtLeast(33)
            && CheckSelfPermission(Android.Manifest.Permission.PostNotifications) != Permission.Granted)
            RequestPermissions([Android.Manifest.Permission.PostNotifications], 10);
        StopService(new Intent(this, typeof(AlertService)));
        var started = TryStartMonitoring();
        await ShowDashboard();
        if (!started) status.Text = "已绑定，但告警服务未启动，请检查后台运行权限。";
    }

    private void Scan()
    {
        if (CheckSelfPermission(Android.Manifest.Permission.Camera) != Permission.Granted)
            RequestPermissions([Android.Manifest.Permission.Camera], 51);
        else StartActivityForResult(new Intent(this, typeof(PairActivity)), 51);
    }

    public override void OnRequestPermissionsResult(int requestCode, string[] permissions, Permission[] grantResults)
    {
        base.OnRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != 51) return;
        if (grantResults.Length > 0 && grantResults[0] == Permission.Granted) Scan();
        else status.Text = "没有相机权限，可从相册识别绑定码。";
    }

    protected override void OnActivityResult(int requestCode, Result resultCode, Intent? data)
    {
        base.OnActivityResult(requestCode, resultCode, data);
        if (resultCode != Result.Ok || data is null || requestCode is not (51 or 52)) return;
        Perform(async () =>
        {
            status.Text = "正在识别绑定码…";
            var qr = requestCode == 51 ? data.GetStringExtra("pair") :
                await Task.Run(() => PairQr.Image(ContentResolver!, data.Data!));
            status.Text = "正在验证绑定码…";
            var connection = await Api.Pair(qr);
            var current = Connection.Load(this);
            var phone = current.Server == connection.Server && current.Device == connection.Device
                ? Connection.Load(this, true).Token : "";
            try { await SaveConnection(connection, phone, true); }
            catch (Exception ex) when (Connection.Load(this).Token == connection.Token)
            {
                status.Text = "已绑定，无需重扫。" + Explain(ex);
            }
        });
    }

    private static string Get(JsonElement node, string key, string fallback = "") =>
        node.ValueKind == JsonValueKind.Object && node.TryGetProperty(key, out var field) ? field.ToString() : fallback;

    private async Task<TimelineItem[]> History(string query)
    {
        var events = new List<TimelineItem>();
        long cursor = 0;
        while (true)
        {
            var page = await Family.Get<TimelineItem[]>($"events?after={cursor}&{query}");
            events.AddRange(page);
            if (page.Length < 100) return events.ToArray();
            cursor = page[^1].Cursor;
        }
    }

    private async Task ShowDashboard()
    {
        var state = await Family.Get<DeviceStatus>("status");
        var events = await History("");
        Dashboard(state, events);
    }

    private static string LocalTime(long value) => DateTimeOffset.FromUnixTimeMilliseconds(value).ToLocalTime().ToString("MM-dd HH:mm:ss");

    private async Task Detail(string id)
    {
        var item = await Family.Get<TimelineItem>($"events/{Uri.EscapeDataString(id)}");
        RenderDetail(item);
    }

    private void Open(string action, string uri)
    {
        try { StartActivity(new Intent(action, Android.Net.Uri.Parse(uri))); }
        catch (ActivityNotFoundException) { status.Text = "手机未安装可打开此入口的应用"; }
    }

    private void TrackPicker()
    {
        Page("历史轨迹", 1, "按日期查看设备上报的位置");
        var day = DateTime.Today;
        var select = Section("查询日期");
        var date = Label(day.ToString("yyyy 年 M 月 d 日") + "   ▾", 17, Accent, true);
        date.SetPadding(0, Dp(14), 0, Dp(14));
        date.Click += (_, _) => new DatePickerDialog(this, (_, e) =>
        {
            day = e.Date;
            date.Text = day.ToString("yyyy 年 M 月 d 日") + "   ▾";
            while (body.ChildCount > 1) body.RemoveViewAt(1);
        }, day.Year, day.Month - 1, day.Day).Show();
        select.AddView(date);
        ActionButton(select, "查看当天轨迹", () => Perform(async () =>
        {
            var start = new DateTimeOffset(day);
            var end = new DateTimeOffset(day.AddDays(1));
            var events = await History($"since={start.ToUnixTimeMilliseconds()}&until={end.ToUnixTimeMilliseconds()}");
            if (select.Parent == null || start.LocalDateTime != day) return;
            while (body.ChildCount > 1) body.RemoveViewAt(1);
            var points = events.Where(x => x.Event.Kind == "track")
                .Select(x => (x.Event.Data.GetProperty("lat").GetDouble(), x.Event.Data.GetProperty("lon").GetDouble())).ToArray();
            if (points.Length > 0)
            {
                var summary = Section($"当天轨迹 · {points.Length} 个定位点");
                summary.AddView(new TrackView(this, points), new LinearLayout.LayoutParams(-1, Dp(180)));
                var last = events.Last(x => x.Event.Kind == "track");
                ActionButton(summary, "查看最后定位", () => Open(Intent.ActionView,
                    $"geo:{Get(last.Event.Data, "lat")},{Get(last.Event.Data, "lon")}"));
            }
            else Section("当天暂无定位记录");
            var entries = events.Where(x => x.Event.Kind is "milestone" or "track").TakeLast(50).Reverse().ToArray();
            if (entries.Length == 0) return;
            var list = Section("行程记录");
            foreach (var entry in entries)
            {
                Rule(list);
                var row = Line(list, 12);
                row.AddView(Label(DateTimeOffset.FromUnixTimeMilliseconds(entry.Event.TimestampMs).ToLocalTime().ToString("HH:mm"), 14, Accent, true),
                    new LinearLayout.LayoutParams(Dp(64), -2));
                row.AddView(Label(Get(entry.Event.Data, "text", entry.Event.Kind == "track" ? "位置更新" : "行程节点"), 15), Layout(0,1));
            }
        }), true);
    }

    private async Task Profile()
    {
        var original = await Family.Get<ProfileUpdate>("profile");
        var content = JsonNode.Parse(original.Profile.GetRawText())!.AsObject();
        Page("亲情配置", 3, "联系方式、家与回程指引");
        var people = Section("紧急联系");
        var callback = Input("长辈回拨号码", Get(original.Profile, "elder_phone"), group: people);
        callback.InputType = InputTypes.ClassPhone;
        var firstContact = content["contacts"] is JsonArray { Count: > 0 } contactsList ? contactsList[0] : null;
        var contact = Input("首位家属联系人", (string?)firstContact?["name"] ?? "", group: people);
        var number = Input("家属电话", (string?)firstContact?["phone"] ?? "", group: people);
        number.InputType = InputTypes.ClassPhone;
        var settings = Section("每周回忆");
        var day = Input("推送日（周日为 0，周六为 6）", content["memoir"]?["weekday"]?.ToJsonString() ?? "0", group: settings);
        day.InputType = InputTypes.ClassNumber;
        var time = Input("推送时间", (string?)content["memoir"]?["time"] ?? "20:00", group: settings);
        var zone = Input("时区", (string?)content["memoir"]?["timezone"] ?? "Asia/Shanghai", group: settings);
        var taboo = Input("避开的话题（用逗号分隔）", content["taboo_terms"] is JsonArray terms
            ? string.Join("，", terms.Select(term => (string?)term)) : "", group: settings);
        var address = Section("回家与安全范围");
        var home = Input("常用回家地址", Get(original.Profile, "home_address"), group: address);
        var homePoint = content["home_position"] is JsonObject homeCoordinates
            ? $"{homeCoordinates["lat"]},{homeCoordinates["lon"]}" : "";
        var homeCoords = Input("坐标（纬度, 经度）", homePoint, group: address);
        var fence = content["geofence"] as JsonObject;
        var fenceText = fence?["center"] is JsonObject center
            ? $"{center["lat"]},{center["lon"]},{fence["radius_m"]}" : "";
        var geofence = Input("围栏（纬度, 经度, 半径米）", fenceText, group: address);
        var firstGuide = content["guides"] is JsonArray { Count: > 0 } guideList ? guideList[0] : null;
        var guide = Input("回家指引文字", (string?)firstGuide?["text"] ?? "", group: address);
        byte[]? newGuide = null;
        Button(address, "录制 5 秒亲情指引", () => Perform(async () =>
        {
            newGuide = await Record(5);
            if (newGuide is not null) status.Text = "已录制。保存后下发到设备。";
        }));
        Button(body, "保存并同步", () => Perform(async () =>
        {
            content["home_address"] = home.Text;
            content["elder_phone"] = callback.Text;
            content["home_position"] = ParsePoint(homeCoords.Text, false);
            content["geofence"] = ParsePoint(geofence.Text, true);
            if (!string.IsNullOrWhiteSpace(contact.Text))
            {
                var contacts = content["contacts"] as JsonArray ?? new JsonArray();
                if (contacts.Count == 0) contacts.Add(new JsonObject { ["id"] = "primary" });
                contacts[0]!["name"] = contact.Text;
                contacts[0]!["phone"] = number.Text;
                if (contacts.Parent is null) content["contacts"] = contacts;
            }
            var guides = content["guides"] as JsonArray ?? new JsonArray();
            if (guides.Count == 0) guides.Add(new JsonObject { ["id"] = "home" });
            guides[0]!["text"] = guide.Text;
            if (newGuide is not null) guides[0]!["audio_base64"] = Convert.ToBase64String(newGuide);
            if (guides.Parent is null) content["guides"] = guides;
            content["taboo_terms"] = JsonSerializer.SerializeToNode((taboo.Text ?? "").Split(['，', ','],
                StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries));
            content["memoir"] = new JsonObject { ["weekday"] = int.Parse(day.Text!), ["time"] = time.Text, ["timezone"] = zone.Text };
            var payload = new ProfileUpdate(JsonSerializer.SerializeToElement(content), original.ProfileVersion);
            await Family.Send<ProfileUpdate>(HttpMethod.Put, "profile", payload);
            await Profile();
            status.Text = "配置已保存";
        }));
    }

    private static JsonObject? ParsePoint(string? value, bool fence)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var fields = value.Split([',', '，'], StringSplitOptions.TrimEntries);
        var culture = System.Globalization.CultureInfo.InvariantCulture;
        if (fields.Length != (fence ? 3 : 2)
            || !double.TryParse(fields[0], culture, out double lat)
            || !double.TryParse(fields[1], culture, out double lon)
            || !double.IsFinite(lat) || !double.IsFinite(lon) || lat is < -90 or > 90 || lon is < -180 or > 180)
            throw new InvalidOperationException("请使用 WGS84 纬度、经度，并用逗号分隔。");
        var point = new JsonObject { ["lat"] = lat, ["lon"] = lon };
        if (!fence) return point;
        if (!int.TryParse(fields[2], out int meters) || meters < 20)
            throw new InvalidOperationException("围栏半径需填写至少 20 米。");
        return new JsonObject { ["center"] = point, ["radius_m"] = meters };
    }

    private async Task CareRecords()
    {
        var events = await History("");
        Page("关怀记录", 2, "查找过往回忆与关怀提醒");
        var search = Section("查找回忆");
        var filter = Input("人物、年代或关键词", "", group: search);
        void Render()
        {
            while (body.ChildCount > 1) body.RemoveViewAt(1);
            foreach (var item in events.Where(x => x.Event.Kind is "memoir" or "care").Reverse())
            {
                if (!item.Event.Data.ToString().Contains(filter.Text ?? "", StringComparison.OrdinalIgnoreCase)) continue;
                var entry = Section(Get(item.Event.Data, "title", AlertText.Heading(item.Event)));
                entry.AddView(Label(LocalTime(item.Event.TimestampMs), 13, Muted), Layout(5));
                if (item.Event.Data.TryGetProperty("memories", out var memories) && memories.ValueKind == JsonValueKind.Array)
                    foreach (var node in memories.EnumerateArray())
                    {
                        node.TryGetProperty("attributes", out var attributes);
                        Rule(entry);
                        entry.AddView(Label(Get(node, "canonical_name"), 16, Accent, true), Layout(12));
                        entry.AddView(Label(Get(attributes, "summary"), 15), Layout(5));
                    }
                else entry.AddView(Label(Get(item.Event.Data, "summary"), 15), Layout(10));
            }
            if (body.ChildCount == 1) Section(string.IsNullOrEmpty(filter.Text) ? "暂无关怀记录" : "没有匹配的记录");
        }
        ActionButton(search, "筛选记录", Render);
        Render();
    }

    private void PhoneFallback()
    {
        Page("老人手机预案", 3, "备用求助与语音服务");
        Text("设备无法使用时，可用手机发送 SOS 或测试语音转写。");
        Button(body, "允许预案读取手机位置", () => RequestPermissions(
            [Android.Manifest.Permission.AccessFineLocation, Android.Manifest.Permission.AccessCoarseLocation], 12));
        var sos = new Button(this) { Text = "长按 2 秒发送手机 SOS" };
        sos.Background = Fill("#B5342D");
        sos.SetTextColor(C(Paper));
        sos.SetMinHeight(Dp(58));
        body.AddView(sos, Layout(14));
        var held = new Handler(Looper.MainLooper!);
        var submit = new Java.Lang.Runnable(() => Perform(PhoneSos));
        sos.Touch += (_, args) =>
        {
            if (args.Event!.Action == MotionEventActions.Down) held.PostDelayed(submit, 2000);
            if (args.Event.Action is MotionEventActions.Up or MotionEventActions.Cancel) held.RemoveCallbacks(submit);
            args.Handled = true;
        };
        Button(body, "手机录音转写", () => Perform(async () =>
        {
            var wav = await Record(5);
            if (wav is null) return;
            var api = new Api(Connection.Load(this, true));
            using var socket = api.Socket();
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(40));
            await socket.ConnectAsync(api.SocketEndpoint("voice"), timeout.Token);
            await socket.SendAsync(wav.AsMemory(44), WebSocketMessageType.Binary, true, timeout.Token);
            await socket.SendAsync("end"u8.ToArray().AsMemory(), WebSocketMessageType.Text, true, timeout.Token);
            byte[] buffer = new byte[8192];
            var result = await socket.ReceiveAsync(buffer.AsMemory(), timeout.Token);
            using var parsed = JsonDocument.Parse(buffer.AsMemory(0, result.Count));
            Text(Get(parsed.RootElement, "text", "转写暂不可用"));
        }));
        Button(body, "重试未发送的手机 SOS", () => Perform(SendPhoneAlerts));
    }

    private async Task PhoneSos()
    {
        var locationManager = (LocationManager)GetSystemService(LocationService)!;
        object? point = null;
        if (CheckSelfPermission(Android.Manifest.Permission.AccessCoarseLocation) == Permission.Granted)
        {
            var location = locationManager.GetLastKnownLocation(LocationManager.GpsProvider)
                           ?? locationManager.GetLastKnownLocation(LocationManager.NetworkProvider);
            if (location is not null && DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - location.Time < 30_000)
                point = new { lat = location.Latitude, lon = location.Longitude };
        }
        var data = JsonSerializer.SerializeToElement(new
        {
            sensor_type = "PHYSICAL_SOS", source = "phone", risk_level = "CRITICAL",
            is_confirmed = true, position = point, metrics = new { held_ms = 2000 }
        });
        var item = new DeviceEvent(Guid.NewGuid().ToString("N"), "alert", DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), data);
        var prefs = Connection.Preferences(this);
        var pending = JsonSerializer.Deserialize<List<DeviceEvent>>(prefs.GetString("phone_outbox", "[]")!, Wire.Json)!;
        pending.Add(item);
        prefs.Edit()!.PutString("phone_outbox", JsonSerializer.Serialize(pending, Wire.Json))!.Commit();
        status.Text = "SOS 已保存，正在上传";
        await SendPhoneAlerts();
    }

    private async Task SendPhoneAlerts()
    {
        var prefs = Connection.Preferences(this);
        var pending = JsonSerializer.Deserialize<List<DeviceEvent>>(prefs.GetString("phone_outbox", "[]")!, Wire.Json)!;
        if (pending.Count == 0) return;
        try
        {
            var reply = await new Api(Connection.Load(this, true)).Send<SyncReply>(HttpMethod.Post, "sync", new DeviceSync(pending.Take(100).ToArray()));
            pending.RemoveAll(item => reply.Accepted.Contains(item.EventId));
            prefs.Edit()!.PutString("phone_outbox", JsonSerializer.Serialize(pending, Wire.Json))!.Commit();
            status.Text = pending.Count == 0 ? "手机 SOS 已上传" : "仍有 SOS 待上传";
        }
        catch (HttpRequestException) { status.Text = "SOS 已保存在手机，联网后可重试"; }
    }

    private async Task<byte[]?> Record(int seconds)
    {
        if (CheckSelfPermission(Android.Manifest.Permission.RecordAudio) != Permission.Granted)
        {
            RequestPermissions([Android.Manifest.Permission.RecordAudio], 11);
            return null;
        }
        return await Task.Run(() =>
        {
            const int rate = 16000;
            int minimum = AudioRecord.GetMinBufferSize(rate, ChannelIn.Mono, Android.Media.Encoding.Pcm16bit);
            using var record = new AudioRecord(AudioSource.VoiceRecognition, rate, ChannelIn.Mono, Android.Media.Encoding.Pcm16bit, Math.Max(8192, minimum));
            byte[] pcm = new byte[rate * seconds * 2];
            record.StartRecording();
            try
            {
                for (int offset = 0; offset < pcm.Length;)
                {
                    int count = record.Read(pcm, offset, Math.Min(4096, pcm.Length - offset));
                    if (count <= 0) throw new IOException("Capture failed");
                    offset += count;
                }
            }
            finally { record.Stop(); }
            using var wav = new MemoryStream();
            using var writer = new BinaryWriter(wav, System.Text.Encoding.ASCII, leaveOpen: true);
            writer.Write("RIFF"u8); writer.Write(pcm.Length + 36); writer.Write("WAVEfmt "u8);
            writer.Write(16); writer.Write((short)1); writer.Write((short)1); writer.Write(rate); writer.Write(rate * 2);
            writer.Write((short)2); writer.Write((short)16); writer.Write("data"u8); writer.Write(pcm.Length); writer.Write(pcm);
            return wav.ToArray();
        });
    }
}

internal sealed class TrackView(Context context, (double Lat, double Lon)[] points) : View(context)
{
    protected override void OnDraw(Canvas canvas)
    {
        base.OnDraw(canvas);
        double minLat = points.Min(x => x.Lat), minLon = points.Min(x => x.Lon);
        double latSpan = Math.Max(.00001, points.Max(x => x.Lat) - minLat);
        double lonSpan = Math.Max(.00001, points.Max(x => x.Lon) - minLon);
        using var stroke = new Paint { Color = Color.Rgb(18, 117, 96), StrokeWidth = 6, AntiAlias = true };
        float X(double lon) => 20 + (float)((lon - minLon) / lonSpan) * Math.Max(1, Width - 40);
        float Y(double lat) => Height - 20 - (float)((lat - minLat) / latSpan) * Math.Max(1, Height - 40);
        for (int i = 1; i < points.Length; i++)
            canvas.DrawLine(X(points[i - 1].Lon), Y(points[i - 1].Lat), X(points[i].Lon), Y(points[i].Lat), stroke);
        canvas.DrawCircle(X(points[^1].Lon), Y(points[^1].Lat), 9, stroke);
    }
}
