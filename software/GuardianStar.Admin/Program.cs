using System.Threading.RateLimiting;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.RateLimiting;

var builder = WebApplication.CreateBuilder(args);
var config = builder.Configuration;
#if GUARDIAN_DEMO
builder.WebHost.UseUrls("http://127.0.0.1:5188");
var targets = DemoCloud.Devices;
builder.Services.AddSingleton<DemoCloud>();
builder.Services.AddHttpClient("cloud").ConfigurePrimaryHttpMessageHandler(sp => sp.GetRequiredService<DemoCloud>())
    .SetHandlerLifetime(Timeout.InfiniteTimeSpan);
#else
var targets = config.GetSection("Targets").Get<Target[]>() ?? [];
if (targets.Length == 0 || targets.Any(t => !t.Valid()) ||
    targets.Select(t => t.Id).Distinct().Count() != targets.Length)
    throw new InvalidOperationException("Configure Targets with unique IDs, HTTPS cloud URLs and family credentials.");
if (config["AdminPassword"] is not { Length: >= 16 } password || targets.Any(t => t.Token == password))
    throw new InvalidOperationException("Set a separate AdminPassword of at least 16 characters.");


builder.Services.AddHttpClient("cloud", client => client.Timeout = TimeSpan.FromSeconds(8))
    .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false });
#endif
builder.Services.AddSingleton(targets);
builder.Services.AddScoped<CloudClient>();
builder.Services.AddDataProtection().UseEphemeralDataProtectionProvider();
builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme).AddCookie(options =>
{
    options.LoginPath = "/Login";
    options.Cookie.Name = "gs.admin";
    options.Cookie.HttpOnly = true;
    options.Cookie.SameSite = SameSiteMode.Strict;
    options.ExpireTimeSpan = TimeSpan.FromMinutes(30);
    options.SlidingExpiration = false;
});
builder.Services.AddRazorPages(options => options.Conventions.AuthorizeFolder("/").AllowAnonymousToPage("/Login"));
builder.Services.AddRateLimiter(options =>
{
    options.RejectionStatusCode = 429;
    options.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(c =>
        HttpMethods.IsPost(c.Request.Method) && c.GetEndpoint()?.Metadata.GetMetadata<Microsoft.AspNetCore.Mvc.RazorPages.PageActionDescriptor>()?.ViewEnginePath == "/Login"
        ? RateLimitPartition.GetFixedWindowLimiter(c.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions { PermitLimit = 8, Window = TimeSpan.FromMinutes(1) })
        : RateLimitPartition.GetNoLimiter("normal"));
});
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 32768);
var app = builder.Build();
app.Use(async (ctx, next) =>
{
    ctx.Response.Headers.CacheControl = "no-cache, no-store";
    ctx.Response.Headers.ContentSecurityPolicy = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";
    ctx.Response.Headers["Referrer-Policy"] = "no-referrer";
    ctx.Response.Headers.XContentTypeOptions = "nosniff";
    if (!ctx.Request.IsHttps && ctx.Connection.RemoteIpAddress is { } ip && !System.Net.IPAddress.IsLoopback(ip))
    {
        ctx.Response.StatusCode = 403;
        return;
    }
    await next();
});
app.UseStaticFiles();
app.UseRouting();
app.UseRateLimiter();
app.UseAuthentication();
#if GUARDIAN_DEMO
app.Use(async (ctx, next) =>
{
    if (ctx.Request.Host.Host is not ("127.0.0.1" or "localhost") ||
        ctx.Connection.RemoteIpAddress is not { } ip || !System.Net.IPAddress.IsLoopback(ip))
    {
        ctx.Response.StatusCode = 403;
        return;
    }
    ctx.User = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity(
        [new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, "demo")], "Mock"));
    await next();
});
#endif
app.UseAuthorization();
app.MapRazorPages();
app.Run();
