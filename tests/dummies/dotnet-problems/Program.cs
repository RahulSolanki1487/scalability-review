// Dummy ASP.NET Core API for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format.
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Caching.Memory;

var builder = WebApplication.CreateBuilder(args);
// PLANTED:DATA-LAZY lazy-loading proxies turn every navigation property access into a query (N+1)
// PLANTED:RES-RETRY no EnableRetryOnFailure, so transient SQL failures reach the user
builder.Services.AddDbContext<AppDb>(o => o.UseLazyLoadingProxies().UseSqlServer("Server=db;Database=shop"));
builder.Services.AddMemoryCache();
builder.Services.AddScoped<ReportService>();
var app = builder.Build();

// PLANTED:APP-STATE IMemoryCache is per instance; entries are not shared when the app scales out
app.MapGet("/rates", (IMemoryCache cache) => cache.GetOrCreate("usd", _ => 1.0));

app.MapGet("/report", (ReportService reports, AppDb db) => reports.Total(db));

app.MapGet("/orders", (AppDb db) =>
{
    // PLANTED:DATA-UNBOUNDED the whole table is loaded into memory
    var orders = db.Orders.ToList();
    // PLANTED:OBS-LOGS console output instead of structured logging
    Console.WriteLine($"orders: {orders.Count}");
    foreach (var o in orders)
    {
        // PLANTED:DATA-N1 one query per order inside a loop
        o.Customer = db.Customers.FirstOrDefault(c => c.Id == o.CustomerId);
    }
    return orders;
});

app.MapPost("/upload", async (IFormFile file, IWebHostEnvironment env) =>
{
    // PLANTED:APP-STATE PLANTED:APP-PATH uploads are saved under wwwroot on the local disk, using the client's file name in the path
    var path = Path.Combine(env.ContentRootPath, "wwwroot", "uploads", file.FileName);
    await using var stream = File.Create(path);
    await file.CopyToAsync(stream);
});

app.Run();
