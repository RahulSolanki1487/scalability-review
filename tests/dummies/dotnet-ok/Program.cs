using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Caching.Distributed;
using Serilog;

var builder = WebApplication.CreateBuilder(args);
builder.Host.UseSerilog();
builder.Services.AddDbContext<AppDb>(o => o.UseSqlServer("Server=db;Database=shop", s => s.EnableRetryOnFailure()));
builder.Services.AddStackExchangeRedisCache(o => o.Configuration = "redis:6379");
builder.Services.AddHttpClient("rates", c => c.Timeout = TimeSpan.FromSeconds(2)).AddTransientHttpErrorPolicy(p => p.WaitAndRetryAsync(2, _ => TimeSpan.FromMilliseconds(200)));
builder.Services.AddHealthChecks();
var app = builder.Build();

app.MapHealthChecks("/health");

app.MapGet("/orders", async (AppDb db, int? after, int? limit) =>
{
    var take = Math.Min(limit ?? 50, 100);
    return await db.Orders.AsNoTracking().Where(o => o.Id > (after ?? 0)).OrderBy(o => o.Id).Take(take).ToListAsync();
});

app.MapGet("/rates", async (IDistributedCache cache, IHttpClientFactory factory) =>
{
    var cached = await cache.GetStringAsync("usd");
    if (cached is not null) return cached;
    var rate = await factory.CreateClient("rates").GetStringAsync("https://rates.example.com/usd");
    await cache.SetStringAsync("usd", rate, new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5) });
    return rate;
});

app.Run();
