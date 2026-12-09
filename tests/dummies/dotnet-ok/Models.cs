using Microsoft.EntityFrameworkCore;

public class Order { public int Id { get; set; } public decimal Total { get; set; } }

public class AppDb : DbContext
{
    public AppDb(DbContextOptions<AppDb> options) : base(options) { }
    public DbSet<Order> Orders => Set<Order>();
}
