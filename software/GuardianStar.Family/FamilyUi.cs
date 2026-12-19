using Android.Graphics;
using Android.Graphics.Drawables;
using Android.Views;
using Android.Widget;
using GuardianStar.Contracts;

namespace GuardianStar.Family;

public sealed partial class MainActivity
{
    private const string Ink = "#143443", Muted = "#516C79", Accent = "#006E68", Paper = "#FFFFFF", Mist = "#F1F6F7";
    private LinearLayout dock = null!;
    private ScrollView scroll = null!;
    private TextView heading = null!;
    private int Dp(int size) => (int)Math.Round(size * Resources!.DisplayMetrics!.Density);
    private static Color C(string value) => Color.ParseColor(value);
    private LinearLayout Stack(bool row = false) => new(this) { Orientation = row ? Orientation.Horizontal : Orientation.Vertical };
    private LinearLayout.LayoutParams Layout(int gap = 0, float weight = 0) =>
        new(weight > 0 ? 0 : -1, -2, weight) { TopMargin = Dp(gap) };
    private GradientDrawable Fill(string color, int radius = 16)
    {
        var shape = new GradientDrawable();
        shape.SetColor(C(color));
        shape.SetCornerRadius(Dp(radius));
        return shape;
    }

    private TextView Label(string text, int size = 15, string color = Ink, bool bold = false)
    {
        var view = new TextView(this) { Text = text, TextSize = size };
        view.SetTextColor(C(color));
        if (bold) view.SetTypeface(Typeface.Default, TypefaceStyle.Bold);
        view.SetLineSpacing(Dp(2), 1);
        return view;
    }

    private LinearLayout Card(string color = Paper)
    {
        var box = Stack();
        box.Background = Fill(color, 20);
        box.SetPadding(Dp(18), Dp(17), Dp(18), Dp(17));
        body.AddView(box, Layout(12));
        return box;
    }

    private void ActionButton(LinearLayout host, string name, Action go, bool primary = false)
    {
        var control = new Button(this) { Text = name, TextSize = 16, StateListAnimator = null };
        control.SetAllCaps(false);
        control.SetTextColor(C(primary ? Paper : Accent));
        control.SetMinHeight(Dp(50));
        control.SetPadding(Dp(12), Dp(11), Dp(12), Dp(11));
        control.Background = new RippleDrawable(Android.Content.Res.ColorStateList.ValueOf(C("#28419696")),
            Fill(primary ? Accent : "#E0F1EE", 14), null);
        control.Click += (_, _) => go();
        host.AddView(control, Layout(10));
    }

    private void Shell()
    {
        panel = Stack();
        panel.SetBackgroundColor(C(Mist));
        panel.SetFitsSystemWindows(true);
        var bar = Stack(true);
        bar.SetPadding(Dp(20), Dp(14), Dp(16), Dp(8));
        bar.SetGravity(GravityFlags.CenterVertical);
        var mark = new ImageView(this);
        mark.SetImageResource(Resource.Mipmap.guardian);
        bar.AddView(mark, new LinearLayout.LayoutParams(Dp(34), Dp(34)) { RightMargin = Dp(10) });
        heading = Label("守护星", 24, Ink, true);
        bar.AddView(heading, Layout(0, 1));
        var link = Label("连接设置", 14, Accent, true);
        link.SetPadding(Dp(10), Dp(12), Dp(6), Dp(12));
        link.Click += (_, _) => Settings();
        bar.AddView(link);
        panel.AddView(bar);
        status = Label("", 14, Muted);
        status.SetPadding(Dp(20), 0, Dp(20), Dp(6));
        panel.AddView(status);
        scroll = new ScrollView(this);
        body = Stack();
        body.SetPadding(Dp(18), 0, Dp(18), Dp(30));
        scroll.AddView(body);
        panel.AddView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        dock = Stack(true);
        dock.SetBackgroundColor(C(Paper));
        dock.SetPadding(Dp(8), Dp(8), Dp(8), Dp(8));
        panel.AddView(dock);
        SetContentView(panel);
    }

    private void Page(string title, int active, string subtitle = "")
    {
        body.RemoveAllViews();
        heading.Text = title;
        status.Text = subtitle;
        scroll.ScrollTo(0, 0);
        dock.RemoveAllViews();
        int[] icons = [Resource.Drawable.nav_guard, Resource.Drawable.nav_path, Resource.Drawable.nav_care, Resource.Drawable.nav_more];
        string[] names = ["守护", "轨迹", "关怀", "更多"];
        Action[] actions = [Home, TrackPicker, () => Perform(Memories), More];
        for (int i = 0; i < names.Length; i++)
        {
            int idx = i;
            var tab = Label(names[i], 13, active == i ? Accent : Muted, active == i);
            tab.Gravity = GravityFlags.Center;
            var icon = GetDrawable(icons[i])!.Mutate()!;
            icon.SetTint(C(active == i ? Accent : Muted));
            tab.SetCompoundDrawablesWithIntrinsicBounds(null, icon, null, null);
            tab.CompoundDrawablePadding = Dp(3);
            tab.SetPadding(0, Dp(7), 0, Dp(7));
            if (active == i) tab.Background = Fill("#D8F0EB", 14);
            tab.Click += (_, _) =>
            {
                if (idx is 1 or 2 && Connection.Load(this).Token.Length == 0) { Welcome(); status.Text = "绑定设备后即可查看" + names[idx] + "。"; return; }
                actions[idx]();
            };
            dock.AddView(tab, Layout(0, 1));
        }
    }

    private void Home()
    {
        if (Connection.Load(this).Token.Length == 0) Welcome();
        else Perform(ShowDashboard);
    }

    private void PairButtons(LinearLayout host)
    {
        ActionButton(host, "扫码绑定", Scan, true);
        ActionButton(host, "从相册识别", () => StartActivityForResult(
            new Android.Content.Intent(Android.Content.Intent.ActionGetContent).SetType("image/*")
                .AddCategory(Android.Content.Intent.CategoryOpenable), 52));
    }

    private void Welcome()
    {
        Page("守护星", 0, "家属端  ·  尚未绑定设备");
        var hero = Card("#103E46");
        hero.AddView(new LinkIllustration(this), new LinearLayout.LayoutParams(-1, Dp(115)));
        hero.AddView(Label("连接长辈的守护星", 23, Paper, true), Layout(10));
        hero.AddView(Label("绑定后，您可以查看设备状态、接收跌倒和求救提醒。", 15, "#C4E8E4"), Layout(8));
        var box = Card();
        box.AddView(Label("使用家属绑定码", 18, Ink, true));
        box.AddView(Label("二维码在这部手机上？保存图片后，从相册识别即可。", 14, Muted), Layout(6));
        PairButtons(box);
        Text("绑定码仅供家属使用，请勿转发。");
    }

    private void More()
    {
        Page("更多", 3, "设备连接与家人关怀");
        var settings = Card();
        var connection = Connection.Load(this);
        settings.AddView(Label(connection.Token.Length == 0 ? "尚未绑定" : "已绑定  ·  " + connection.Device, 17, Ink, true));
        ActionButton(settings, "连接设置", Settings);
        if (connection.Token.Length > 0)
            ActionButton(body, "亲情配置与回家指引", () => Perform(Profile));
        ActionButton(body, "老人手机预案", PhoneFallback);
    }

    private void Dashboard(DeviceStatus state, TimelineItem[] events)
    {
        Page("家庭守护", 0, "设备  ·  " + state.DeviceId);
        var hero = Card("#103E46");
        var head = Stack(true);
        head.SetGravity(GravityFlags.CenterVertical);
        head.AddView(Label("长辈设备", 15, "#C4E8E4", true), Layout(0, 1));
        head.AddView(Label("已绑定", 13, "#98F2CF", true));
        hero.AddView(head);
        hero.AddView(Label(state.Online ? "●  设备在线" : "○  设备离线", 23, state.Online ? "#98F2CF" : "#FFDCAB", true), Layout(10));
        hero.AddView(Label(state.LastSeenMs > 0 ? "最近上报  " + LocalTime(state.LastSeenMs) : "尚未收到设备数据", 14, "#C4E8E4"), Layout(8));
        if (!state.Online)
            hero.AddView(Label(state.LastSeenMs == 0 ? "手机已连接云端，正在等待长辈设备首次上线。" : "暂时无法接收新的设备数据，请检查长辈端电源和网络。", 14, "#D6E9E9"), Layout(12));
        if (state.HeartRate is { } heart)
            hero.AddView(Label($"最近心率   {Get(heart.Event.Data, "bpm")} 次/分  ·  {LocalTime(heart.Event.TimestampMs)}", 14, Paper), Layout(12));
        var quick = Stack(true);
        var contact = Label("家属与回家指引", 15, Accent, true);
        var route = Label("查看历史轨迹", 15, Accent, true);
        foreach (var shortcut in new[] { contact, route })
        {
            shortcut.Gravity = GravityFlags.Center;
            shortcut.SetPadding(Dp(4), Dp(15), Dp(4), Dp(15));
            shortcut.Background = Fill(Paper, 14);
            quick.AddView(shortcut, new LinearLayout.LayoutParams(0, -2, 1) { LeftMargin = shortcut == route ? Dp(10) : 0 });
        }
        contact.Click += (_, _) => Perform(Profile);
        route.Click += (_, _) => TrackPicker();
        body.AddView(quick, Layout(12));
        var relevant = events.Where(x => x.Event.Kind is "alert" or "contact_call" or "contact_message").Reverse().ToList();
        bool Pending(TimelineItem x) => x.Event.Kind == "alert" && x.AcknowledgedAtMs is null;
        int count = relevant.Count(Pending);
        var row = Stack(true);
        row.SetGravity(GravityFlags.CenterVertical);
        row.AddView(Label(count == 0 ? "告警与消息" : $"待响应告警  {count}", 18, count == 0 ? Ink : "#AC392C", true), Layout(0, 1));
        var refresh = Label("刷新", 15, Accent, true);
        refresh.SetPadding(Dp(12), Dp(10), Dp(10), Dp(10));
        refresh.Click += (_, _) => Perform(ShowDashboard);
        row.AddView(refresh);
        body.AddView(row, Layout(14));
        if (relevant.Count == 0)
        {
            var empty = Card();
            empty.AddView(Label("暂无告警与消息", 17, Ink, true));
            empty.AddView(Label("设备上报的安全事件和联系请求会显示在这里。", 14, Muted), Layout(6));
        }
        foreach (var item in relevant.OrderByDescending(Pending).Take(Math.Max(50, count)))
        {
            bool urgent = Pending(item);
            var card = Card(urgent ? "#FFECE7" : Paper);
            string title = item.Event.Kind switch { "contact_call" => "长辈请求联系", "contact_message" => "亲情消息", _ => AlertText.Title(item.Event) };
            card.AddView(Label(title, 17, urgent ? "#A32B21" : Ink, true));
            string tag = urgent ? "等待响应" : item.AcknowledgedAtMs.HasValue ? "已响应" : "查看详情";
            card.AddView(Label(LocalTime(item.Event.TimestampMs) + "    ·    " + tag + "  ›", 14, Muted), Layout(8));
            card.Click += (_, _) => Perform(() => Detail(item.Event.EventId));
        }
    }
}

internal sealed class LinkIllustration(Android.Content.Context context) : View(context)
{
    protected override void OnDraw(Canvas canvas)
    {
        base.OnDraw(canvas);
        canvas.Save();
        float scale = Math.Min(Height / 112f, Width / 260f);
        canvas.Translate(Width / 2f, Height / 2f);
        canvas.Scale(scale, scale);
        using var p = new Paint(PaintFlags.AntiAlias);
        p.Color = Color.ParseColor("#20565C");
        canvas.DrawCircle(0, 0, 55, p);
        p.Color = Color.ParseColor("#337477");
        canvas.DrawCircle(0, 0, 43, p);
        p.Color = Color.ParseColor("#C0F6DF");
        canvas.DrawRoundRect(-25, -31, 25, 31, 9, 9, p);
        p.Color = Color.ParseColor("#103E46");
        canvas.DrawRoundRect(-21, -26, 21, 19, 6, 6, p);
        canvas.DrawCircle(0, 25, 2.4f, p);
        p.Color = Color.ParseColor("#98F2CF");
        p.StrokeWidth = 3;
        canvas.DrawLines(new float[] { -17,0, -9,0, -9,0,-4,-12, -4,-12,2,7, 2,7,8,-3, 8,-3,16,-3 }, p);
        foreach (int side in new[] { -1, 1 })
        {
            for (int i = 0; i < 4; i++) canvas.DrawCircle(side * (65 + 11 * i), 0, 2, p);
            canvas.DrawCircle(side * 110, 0, 5, p);
        }
        canvas.Restore();
    }
}
