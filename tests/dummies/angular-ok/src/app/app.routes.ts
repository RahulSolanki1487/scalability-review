import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: 'admin', loadComponent: () => import('./admin.component').then((m) => m.AdminComponent) },
  { path: 'reports', loadComponent: () => import('./reports.component').then((m) => m.ReportsComponent) },
];
