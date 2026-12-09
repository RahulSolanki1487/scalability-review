from locust import HttpUser, task


class Shopper(HttpUser):
    @task
    def orders(self):
        self.client.get("/orders?limit=50")
