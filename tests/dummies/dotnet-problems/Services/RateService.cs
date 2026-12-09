// See tests/dummies/README.md for the PLANTED marker format.
public class RateService
{
    public string Rate()
    {
        // PLANTED:RES-TIMEOUT a new HttpClient per call exhausts sockets and has no timeout or retry policy
        var http = new HttpClient();
        // PLANTED:APP-BLOCK blocking on an async call can starve the thread pool
        return http.GetStringAsync("https://rates.example.com/usd").Result;
    }
}
