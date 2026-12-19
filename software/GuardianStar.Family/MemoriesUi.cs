using Android.Views;
using Android.Widget;
using System.Text.Json;

namespace GuardianStar.Family;

public sealed partial class MainActivity
{
    private sealed record Story(string Id, string Title, string Date, string Era, string Summary,
        string Follow, string[] Links, string[] Related)
    {
        public string SearchText => string.Join(" ", Title, Date, When, Era, Era == "信用社" ? "年轻 工作 农村信用社" : Era == "近况" ? "近期 最近" : "", Summary, string.Join(" ", Links));
        public string When => Date.Length switch
        {
            10 => $"{Date[..4]}年{Date[5..7]}月{Date[8..]}日",
            7 => $"{Date[..4]}年{Date[5..7]}月",
            _ => Date + "年"
        };
    }

    private static Story[] ReadStories(JsonElement data)
    {
        var nodes = data.GetProperty("nodes").EnumerateArray().ToDictionary(n => Get(n, "node_id"));
        var edges = data.GetProperty("edges").EnumerateArray().ToLookup(e => Get(e, "source_id"));
        var result = new List<Story>();
        foreach (var (key, node) in nodes)
        {
            if (Get(node,"node_type") != "EVENT") continue;
            var attributes = node.GetProperty("attributes");
            var links = new List<string>();
            var related = new List<string>();
            foreach (var edge in edges[key])
            {
                var target = Get(edge,"target_id");
                if (!nodes.TryGetValue(target, out var linked)) continue;
                if (Get(linked,"node_type") == "EVENT") { related.Add(target); continue; }
                if (Get(linked,"node_type") == "ERA_TIME") continue;
                var role = Get(linked.GetProperty("attributes"), "role");
                links.Add(role + (role == "" ? "" : " ") + Get(linked,"canonical_name"));
            }
            result.Add(new Story(key, Get(node,"canonical_name"), Get(attributes,"date"), Get(attributes,"era"),
                Get(attributes,"summary"), Get(attributes,"follow"), links.ToArray(), related.ToArray()));
        }
        return result.OrderByDescending(s => s.Date, StringComparer.Ordinal).ToArray();
    }

    private async Task Memories()
    {
        Page("家人回忆", 2, "正在读取家属档案…");
        var marker = dock.GetChildAt(2);
        ActionButton(body, "查看关怀记录", () => Perform(CareRecords));
        Story[] stories;
        try { stories = ReadStories(await Family.Get<JsonElement>("demo-memories")); }
        catch (HttpRequestException ex) when (ex.StatusCode == System.Net.HttpStatusCode.NotFound)
        { stories = []; }
        if (marker != dock.GetChildAt(2)) return;
        if (stories.Length == 0) { await CareRecords(); return; }
        Browse(stories, "近况", "");
    }

    private void Browse(Story[] stories, string chapter, string query)
    {
        Page("家人回忆", 2, "林秀兰  ·  虚构示例档案");
        var top = Card("#103E46");
        var header = Line(top);
        header.AddView(Label("林秀兰的时光册", 21, Paper, true), Layout(0, 1));
        var care = Chip("关怀记录 ›", Accent, "#DBF6EC");
        care.Click += (_, _) => Perform(CareRecords);
        header.AddView(care);
        top.AddView(Label($"{stories.Last().Date[..4]} — {stories.First().Date[..4]}    ·    {stories.Length} 段回忆", 14, "#C4E8E4"), Layout(5));
        var search = Line(body, 12);
        var edit = new EditText(this) { Text = query, Hint = "搜人名、年份或物件", TextSize = 15, Background = Fill(Paper, 12) };
        edit.SetTextColor(C(Ink));
        edit.SetHintTextColor(C(Muted));
        edit.SetSingleLine(true);
        edit.SetPadding(Dp(12), Dp(12), Dp(12), Dp(12));
        edit.ImeOptions = Android.Views.InputMethods.ImeAction.Search;
        search.AddView(edit, Layout(0,1));
        var find = Chip(" 搜索 ", Paper, Accent);
        find.SetMinHeight(Dp(44));
        search.AddView(find, new LinearLayout.LayoutParams(-2,-2) { LeftMargin = Dp(8) });
        void Search() => Browse(stories, "全部", edit.Text?.Trim() ?? "");
        find.Click += (_,_) => Search();
        edit.EditorAction += (_,e) =>
        {
            if (e.ActionId == Android.Views.InputMethods.ImeAction.Search) { e.Handled = true; Search(); }
        };
        string[] chapters = ["近况","童年","信用社","成家","退休","全部"];
        foreach (var group in chapters.Chunk(3))
        {
            var row = Line(body, 8);
            foreach (var label in group)
            {
                var tab = Chip(label, label == chapter ? Paper : Accent, label == chapter ? Accent : "#E1EFEB");
                tab.SetMinHeight(Dp(40));
                tab.Click += (_,_) => Browse(stories, label, "");
                var lp = Layout(0,1);
                if (row.ChildCount > 0) lp.LeftMargin = Dp(8);
                row.AddView(tab, lp);
            }
        }
        var matches = stories.Where(s => (chapter == "全部" || s.Era == chapter) &&
            s.SearchText.Contains(query, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (matches.Length == 0) Section("没有匹配的回忆");
        foreach (var story in matches)
        {
            var card = Card();
            var line = Line(card);
            line.AddView(Label(story.When, 13, Accent, true), Layout(0,1));
            line.AddView(Label(story.Era + "  ›", 14, Muted));
            card.AddView(Label(story.Title, 18, Ink, true), Layout(6));
            var summary = Label(story.Summary, 15, Muted);
            summary.SetMaxLines(2);
            summary.Ellipsize = Android.Text.TextUtils.TruncateAt.End;
            card.AddView(summary, Layout(6));
            card.Click += (_,_) =>
            {
                int y = scroll.ScrollY;
                void Back()
                {
                    Browse(stories, chapter, query);
                    scroll.Post(() => scroll.ScrollTo(0, y));
                }
                StoryDetail(stories, story, Back);
            };
        }
    }

    private void StoryDetail(Story[] stories, Story story, Action back)
    {
        Page("回忆详情", 2, "林秀兰  ·  虚构示例档案");
        var card = Card();
        card.AddView(Label(story.When + "    ·    " + story.Era, 14, Accent, true));
        card.AddView(Label(story.Title, 23, Ink, true), Layout(10));
        var text = Label(story.Summary, 17);
        text.SetLineSpacing(Dp(6), 1);
        card.AddView(text, Layout(12));
        if (story.Links.Length > 0)
        {
            Rule(card);
            card.AddView(Label(string.Join("   /   ", story.Links), 14, Muted), Layout(10));
        }
        var prompt = Card("#DDF3EC");
        prompt.AddView(Label("可以这样问长辈", 14, Accent, true));
        prompt.AddView(Label(story.Follow, 17, Ink, true), Layout(6));
        var related = stories.Where(s => s.Id != story.Id)
            .OrderByDescending(s => story.Related.Contains(s.Id) || s.Related.Contains(story.Id) ? 100 :
                story.Links.Intersect(s.Links).Count())
            .Where(s => story.Related.Contains(s.Id) || s.Related.Contains(story.Id) || story.Links.Intersect(s.Links).Any())
            .Take(3).ToList();
        if (related.Count != 0)
        {
            var next = Section("相关回忆");
            foreach (var other in related)
            {
                Rule(next);
                var link = Label($"{other.Date[..4]}    {other.Title}  ›", 15, Accent, true);
                link.SetPadding(0, Dp(12), 0, Dp(4));
                link.Click += (_,_) => StoryDetail(stories, other, back);
                next.AddView(link, Layout());
            }
        }
        ActionButton(body, "返回回忆列表", back, true);
    }
}
