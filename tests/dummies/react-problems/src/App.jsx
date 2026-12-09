// See tests/dummies/README.md for the PLANTED marker format.
import React from 'react';
// PLANTED:GAP every page is imported eagerly (no React.lazy or dynamic import), so the first load ships the whole app
import Admin from './Admin';
import ItemList from './ItemList';

export default function App() {
  return (
    <>
      <ItemList />
      <Admin />
    </>
  );
}
