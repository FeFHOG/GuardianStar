#if GUARDIAN_DEMO
using System.Net;
using System.Text.Json;
using GuardianStar.Contracts;
using Microsoft.AspNetCore.WebUtilities;

// Only compiled in a separate demo build. Requests never reach the network.
public sealed class DemoCloud : HttpMessageHandler
{
    public static readonly Target[] Devices = [
        new() { Id = "GS-001", Name = "林奶奶", Url = "https://demo.invalid" },
        new() { Id = "GS-002", Name = "陈爷爷", Url = "https://demo.invalid" }
    ];
    private static long Now => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
    private readonly Lock gate = new();
    private readonly Dictionary<string, List<TimelineItem>> history = [];
    private readonly Dictionary<string, ProfileUpdate> profiles = [];

    public DemoCloud()
    {
        foreach (var device in Devices)
        {
            var main = device.Id == "GS-001";
            var events = history[device.Id] = [];
            int[] counts = main ? [1,2,1,3,5,3,2,4,3,1,2,5,2,3] : [0,1,0,2,0,0,1,1,0,1,0,1,0,0];
            string[] types = ["PHYSICAL_SOS","GEOFENCE_EXIT","HEART_RATE_ALERT","FALL_DETECT","POSSIBLE_LOST"];
            var midnight = new DateTimeOffset(DateTime.UtcNow.AddHours(8).Date.AddHours(-8)).ToUnixTimeMilliseconds();
            for (int day=0;day<14;day++)
            for (int j=0;j<counts[day];j++)
            {
                var time = day==13 ? Now - Math.Min(Now-midnight, (1+j*17)*60000L)
                    : midnight-(13-day)*86400000L+(8+j*2)*3600000L+day*73000L;
                var type = types[day==13 ? j : (day+j)%types.Length];
                var data = new { sensor_type=type, risk_level=type is "FALL_DETECT" or "PHYSICAL_SOS" ? "CRITICAL" : "HIGH",
                    position=new {lat=31.2252+j*0.0001, lon=121.4721} };
                events.Add(new(events.Count+1, new($"GS-AL-{events.Count+101}", "alert", time,
                    JsonSerializer.SerializeToElement(data)), day==13 && j<2 ? null : Math.Min(Now,time+42000)));
            }
            for(int i=0;i<32;i++)
                events.Add(new(events.Count+1,new($"point-{i}","track",Now-(32-i)*60000,
                    JsonSerializer.SerializeToElement(new {lat=31.22520m+i*0.00008m,lon=121.47210m+i*0.00003m,heading_deg=15+i})),null));
            profiles[device.Id]=new(JsonSerializer.SerializeToElement(new {
                home_address=main?"梧桐路 16 号 · 演示地址":"春晓路 8 号 · 演示地址",
                elder_phone="",taboo_terms=new[]{"工作压力","考试成绩"},
                geofence=new { center=new {lat=31.2252,lon=121.4721},radius_m=500 }
            }), 3);
        }
    }

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,CancellationToken ct)
    {
        var uri=request.RequestUri!;
        var path=uri.AbsolutePath.Split('/');
        var id=path[3];
        var query=QueryHelpers.ParseQuery(uri.Query);
        var update=request.Method==HttpMethod.Put ? await request.Content!.ReadFromJsonAsync<ProfileUpdate>(Wire.Json,ct) : null;
        static HttpResponseMessage Ok<T>(T value)=>new(HttpStatusCode.OK){Content=JsonContent.Create(value,options:Wire.Json)};
        lock(gate)
        {
            var items=history[id];
            if(path[4]=="status")
            {
                bool online=id=="GS-001";
                long seen=Now-(online?4000:3900000);
                var heart=new DeviceEvent("hr","heart_rate",seen-10000,JsonSerializer.SerializeToElement(new {bpm=online?76:69}));
                return Ok(new DeviceStatus(id,seen,online,new(1,heart,null)));
            }
            if(path[4]=="profile")
            {
                if(update!=null)
                {
                    if(profiles[id].ProfileVersion!=update.ProfileVersion) return new(HttpStatusCode.Conflict);
                    profiles[id]=update with {ProfileVersion=update.ProfileVersion+1};
                }
                return Ok(profiles[id]);
            }
            if(request.Method==HttpMethod.Post)
            {
                var i=items.FindIndex(x=>x.Event.EventId==path[5] && x.Event.Kind=="alert");
                if(i<0) return new(HttpStatusCode.NotFound);
                items[i]=items[i] with {AcknowledgedAtMs=items[i].AcknowledgedAtMs??Now};
                return Ok(items[i]);
            }
            var after=long.Parse(query["after"].ToString());
            return Ok(items.Where(x=>x.Event.Kind==query["kind"] && x.Cursor>after).Take(100).ToArray());
        }
    }
}
#endif
