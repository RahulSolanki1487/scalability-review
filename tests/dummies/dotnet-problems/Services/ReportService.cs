using Microsoft.Data.SqlClient;

// See tests/dummies/README.md for the PLANTED marker format.
public class ReportService
{
    public int Count(string connectionString)
    {
        // PLANTED:FALSEPOS:DATA-POOL ADO.NET pools connections by default, so a SqlConnection per use is normal; the scanner cannot tell
        using var conn = new SqlConnection(connectionString);
        conn.Open();
        return 1;
    }

    public List<int> Pages()
    {
        // PLANTED:FALSEPOS:DATA-UNBOUNDED ToList on a ten-item in-memory range is fine; the scanner flags every ToList()
        return Enumerable.Range(1, 10).ToList();
    }

    public int Total(AppDb db)
    {
        // PLANTED:GAP a read-only query without AsNoTracking makes EF track every row; the scanner has no EF Core pattern
        return db.Orders.Count();
    }
}
