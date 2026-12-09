// See tests/dummies/README.md for the PLANTED marker format.
// PLANTED:CODE-UNUSED nothing in the repo uses this class (dead code: confirm before spending effort on its problems)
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
