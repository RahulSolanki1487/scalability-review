# Frontend (Angular, React, Vue)

Read when: inventory lists a frontend.

- Bundle size: no lazy-loaded routes, whole-library imports (lodash, moment, icon packs), no budgets in CI (Angular `budgets`, bundle analyzers).
- Chatty API usage: many small calls per view, polling loops, no request dedupe. Use batching, a query cache (TanStack Query, RxJS shareReplay), push (SSE/WebSocket) where it fits.
- Rendering cost: long lists without virtualization, unbounded re-renders (React memo/keys, Angular OnPush + trackBy, Vue computed/shallowRef).
- Delivery: hashed asset names, long cache lifetimes, CDN, compression (brotli), images sized and lazy-loaded.
- SSR/SSG: cache rendered HTML at the edge when pages are public.
- Client errors and performance: Web Vitals, error tracking in production.
