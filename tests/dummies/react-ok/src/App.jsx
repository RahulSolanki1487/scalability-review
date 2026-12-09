import React, { Suspense, lazy } from 'react';

const Admin = lazy(() => import('./Admin'));
const ItemList = lazy(() => import('./ItemList'));

export default function App() {
  return (
    <Suspense fallback={null}>
      <ItemList />
      <Admin />
    </Suspense>
  );
}
