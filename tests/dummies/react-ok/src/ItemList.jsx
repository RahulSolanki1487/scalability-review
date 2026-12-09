import React, { useEffect, useState } from 'react';
import debounce from 'lodash/debounce';
import { format } from 'date-fns';

export default function ItemList({ pageSize = 50 }) {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/items?limit=${pageSize}&offset=${page * pageSize}`, { signal: controller.signal })
      .then((r) => r.json())
      .then(setItems);
    return () => controller.abort();
  }, [page, pageSize]);

  const next = debounce(() => setPage((p) => p + 1), 200);

  return (
    <section>
      <ul>
        {items.map((i) => (
          <li key={i.id}>{i.name} {format(new Date(i.createdAt), 'PP')}</li>
        ))}
      </ul>
      <button onClick={next}>Next page</button>
    </section>
  );
}
