using Android.Content;
using Android.Graphics;
using Android.Views;
using Android.Widget;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

public sealed partial class MainActivity
{
    private const string Red = "#AE3026", SoftRed = "#FFEAE5", Gold = "#88500D", Sand = "#FFF1D8";

    private TextView Chip(string text, string ink, string background)
    {
        var tag = Label(text, 13, ink, true);
        tag.Background = Fill(background, 20);
        tag.SetPadding(Dp(10), Dp(4), Dp(10), Dp(4));
        tag.Gravity = GravityFlags.Center;
        return tag;
    }

    private LinearLayout Line(LinearLayout host, int gap = 0)
    {
        var row = Stack(true);
        row.SetGravity(GravityFlags.CenterVertical);
        host.AddView(row, Layout(gap));
        return row;
    }

    private void Rule(LinearLayout host, bool vertical = false)
    {
        var line = new View(this);
        line.SetBackgroundColor(C("#E1EBEA"));
        host.AddView(line, vertical ? new LinearLayout.LayoutParams(Dp(1), Dp(38)) :
            new LinearLayout.LayoutParams(-1, Dp(1)) { TopMargin = Dp(14) });
    }

    private void EventRow(TimelineItem item)
    {
        var e = item.Event;
        bool alarm = e.Kind == "alert", pending = alarm && !item.AcknowledgedAtMs.HasValue;
        bool test = AlertText.Simulated(e), urgent = pending && !test;
        var card = Card(urgent ? SoftRed : Paper);
        var row = Line(card);
        var mark = Label(test ? "测" : pending ? "!" : alarm ? "✓" : "信", 18,
            test ? Gold : urgent ? Paper : Accent, true);
        mark.Gravity = GravityFlags.Center;
        mark.Background = Fill(test ? Sand : urgent ? Red : "#DAF4EA", 13);
        row.AddView(mark, new LinearLayout.LayoutParams(Dp(42), Dp(42)) { RightMargin = Dp(12) });
        var info = Stack();
        row.AddView(info, Layout(0, 1));
        info.AddView(Label(AlertText.Heading(e), 18, urgent ? Red : Ink, true));
        var at = DateTimeOffset.FromUnixTimeMilliseconds(e.TimestampMs).ToLocalTime();
        info.AddView(Label((test ? "模拟测试 · " : "") + at.ToString("MM月dd日 HH:mm"), 13, Muted), Layout(3));
        if (alarm)
            row.AddView(Chip(pending ? "待响应" : "已响应", urgent ? Paper : pending ? Gold : Accent,
                urgent ? Red : pending ? Sand : "#E3F6EF"));
        var arrow = Label("›", 24, Muted);
        arrow.SetPadding(Dp(8), 0, 0, 0);
        row.AddView(arrow);
        card.Click += (_, _) => Perform(() => Detail(e.EventId));
    }

    private void EventHero(TimelineItem item)
    {
        var e = item.Event;
        bool test = AlertText.Simulated(e), done = item.AcknowledgedAtMs.HasValue;
        var hero = Card(done ? "#103E46" : test ? "#59401D" : "#992D27");
        var row = Line(hero);
        row.AddView(Chip(done ? "✓  已响应" : "待家属响应", done ? Accent : test ? Gold : Red,
            done ? "#ADF4D7" : Paper));
        var right = Label(test ? "模拟测试" : Get(e.Data, "source") == "phone" ? "手机上报" : "设备上报", 14, Paper, true);
        right.Gravity = GravityFlags.End;
        row.AddView(right, Layout(0, 1));
        hero.AddView(Label(AlertText.Heading(e), 29, Paper, true), Layout(15));
        var caption = test ? "本次为模拟演练，无真实险情。" :
            done ? "家属已确认收到告警。" : "请尽快联系长辈，确认现场情况。";
        hero.AddView(Label(caption, 15, done ? "#C5EAE4" : "#FFF2E2"), Layout(5));
    }

    private void EventTimes(TimelineItem item)
    {
        var card = Card();
        card.AddView(Label("处理记录", 17, Ink, true));
        void Step(string name, long stamp, bool confirmed)
        {
            var row = Line(card, 12);
            row.AddView(Label(confirmed ? "●" : "○", 14, Accent, true),
                new LinearLayout.LayoutParams(Dp(22), -2));
            row.AddView(Label(name, 15, Ink, confirmed), Layout(0, 1));
            var date = DateTimeOffset.FromUnixTimeMilliseconds(stamp).ToLocalTime();
            bool sameDay = date.Date == DateTimeOffset.FromUnixTimeMilliseconds(item.Event.TimestampMs).ToLocalTime().Date;
            row.AddView(Label(date.ToString(sameDay ? "HH:mm:ss" : "MM-dd HH:mm:ss"), 15, Muted));
        }
        Step("告警触发", item.Event.TimestampMs, false);
        if (item.AcknowledgedAtMs is long ack) Step("家属响应", ack, true);
    }

    private void Measurements(DeviceEvent e)
    {
        var metrics = AlertText.Metrics(e).ToArray();
        if (metrics.Length == 0) return;
        var card = Card();
        card.AddView(Label(AlertText.Simulated(e) ? "模拟数据" : "传感器数据", 17, Ink, true));
        var row = Line(card, 14);
        foreach (var metric in metrics)
        {
            if (row.ChildCount != 0) Rule(row, true);
            var col = Stack();
            col.SetGravity(GravityFlags.CenterHorizontal);
            var value = Label(metric.Value + metric.Unit, 21, Ink, true);
            value.Gravity = GravityFlags.Center;
            col.AddView(value, Layout());
            col.AddView(Label(metric.Label, 14, Muted), new LinearLayout.LayoutParams(-2, -2) { TopMargin = Dp(3) });
            row.AddView(col, Layout(0, 1));
        }
    }

    private void EventActions(TimelineItem item)
    {
        var e = item.Event;
        bool test = AlertText.Simulated(e);
        var phone = Get(e.Data, "phone");
        bool alarm = e.Kind == "alert";
        if (!test && (phone.Length > 0 || alarm))
        {
            ActionButton(body, "联系长辈", () => Perform(async () =>
            {
                var number = phone;
                if (number.Length == 0)
                    number = Get((await Family.Get<ProfileUpdate>("profile")).Profile, "elder_phone");
                if (string.IsNullOrWhiteSpace(number))
                {
                    await Profile();
                    status.Text = "请先填写长辈回拨号码并保存。";
                    return;
                }
                Open(Intent.ActionDial, "tel:" + Uri.EscapeDataString(number));
            }), true);
        }
        if (!alarm || item.AcknowledgedAtMs.HasValue) return;
        ActionButton(body, "确认已响应", () => Perform(async () =>
        {
            var result = await Family.Send<TimelineItem>(HttpMethod.Post,
                $"events/{Uri.EscapeDataString(e.EventId)}/ack", new { });
            if (displayedEvent == e.EventId) RenderDetail(result);
        }), test);
    }

    private string? displayedEvent;
    private void RenderDetail(TimelineItem item)
    {
        var e = item.Event;
        bool alarm = e.Kind == "alert";
        Page(alarm ? "告警详情" : AlertText.Heading(e), 0, alarm ? DateTimeOffset.FromUnixTimeMilliseconds(e.TimestampMs).ToLocalTime().ToString("yyyy 年 M 月 d 日") : LocalTime(e.TimestampMs));
        displayedEvent = e.EventId;
        if (alarm) EventHero(item);
        EventActions(item);
        if (alarm) EventTimes(item);
        var note = Get(e.Data, "content", Get(e.Data, "summary"));
        if (note.Length > 0 && !AlertText.Simulated(e))
        {
            var info = Card();
            info.AddView(Label(Get(e.Data, "title", alarm ? "补充说明" : "消息内容"), 17, Ink, true));
            info.AddView(Label(note, 16), Layout(8));
        }
        Measurements(e);
        if (e.Data.TryGetProperty("position", out var position) &&
            Get(position, "lat") is { Length: > 0 } lat && Get(position, "lon") is { Length: > 0 } lon)
        {
            var location = Card();
            location.AddView(Label("上报位置", 17, Ink, true));
            location.AddView(Label($"{lat}, {lon}", 14, Muted), Layout(5));
            ActionButton(location, "在地图中查看", () => Open(Intent.ActionView, $"geo:{lat},{lon}?q={lat},{lon}"));
        }
        var photo = Get(e.Data, "photo_base64");
        if (photo.Length > 0 || alarm && !item.AcknowledgedAtMs.HasValue && !AlertText.Simulated(e))
            Scene(e.EventId, photo, alarm && !item.AcknowledgedAtMs.HasValue);
        ActionButton(body, "返回家庭守护", Home);
    }

    private void Scene(string id, string photo, bool live)
    {
        var card = Card();
        card.AddView(Label("现场画面", 17, Ink, true));
        var view = new ImageView(this);
        view.SetAdjustViewBounds(true);
        card.AddView(view, Layout(8));
        void Show(string encoded)
        {
            var bytes = Convert.FromBase64String(encoded);
            view.SetImageBitmap(BitmapFactory.DecodeByteArray(bytes, 0, bytes.Length));
        }
        if (photo.Length > 0) Show(photo);
        if (!live) return;
        bool streaming = false;
        ActionButton(card, "查看连续画面 · 60 秒", () => Perform(async () =>
        {
            if (streaming) return;
            streaming = true;
            try
            {
                for (int i = 0; i < 30 && card.Parent != null; i++)
                {
                    try
                    {
                        var frame = await Family.Get<DeviceEvent>($"events/{Uri.EscapeDataString(id)}/scene");
                        if (card.Parent != null) Show(Get(frame.Data, "photo_base64"));
                    }
                    catch (HttpRequestException ex) when (ex.StatusCode == System.Net.HttpStatusCode.NotFound)
                    {
                        if (card.Parent != null) status.Text = "正在等待设备画面";
                    }
                    await Task.Delay(2000);
                }
            }
            finally { streaming = false; }
        }));
    }
}
