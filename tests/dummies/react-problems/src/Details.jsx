// See tests/dummies/README.md for the PLANTED marker format.
import React, { useEffect, useState } from 'react';

export default function Details({ ids }) {
  const [rows, setRows] = useState([]);

  useEffect(() => {
    ids.map((id) => {
      // PLANTED:DATA-N1 one HTTP request per id instead of a single batched call
      return fetch(`/api/items/${id}`).then((r) => r.json()).then((row) => setRows((prev) => [...prev, row]));
    });
  }, [ids]);

  return <pre>{JSON.stringify(rows)}</pre>;
}
