import http from 'k6/http';

export const options = { vus: 50, duration: '5m', thresholds: { http_req_duration: ['p(95)<300'] } };

export default function () {
  http.get('http://localhost:3000/orders?limit=50');
}
