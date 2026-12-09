// Dummy React component for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format.
import React, { useEffect, useState } from 'react';
// PLANTED:FE-BUNDLE the whole lodash library is bundled for one helper
import _ from 'lodash';
// PLANTED:FE-BUNDLE the whole moment library, with every locale, is bundled for one date format
import moment from 'moment';

export default function ItemList() {
  const [items, setItems] = useState([]);

  useEffect(() => {
    // PLANTED:FE-POLL the list is re-fetched every second by every open tab
    const id = setInterval(() => fetch('/api/items').then((r) => r.json()).then(setItems), 1000);
    return () => clearInterval(id);
  }, []);

  // PLANTED:GAP renders every item at once with no paging or virtualization
  return (
    <ul>
      {items.map((i) => (
        <li key={i.id}>{_.capitalize(i.name)} {moment(i.createdAt).format('LL')}</li>
      ))}
    </ul>
  );
}
