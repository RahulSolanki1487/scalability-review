import { Routes } from '@angular/router';
import { AdminComponent } from './admin.component';
import { ReportsComponent } from './reports.component';

// PLANTED:GAP every route is eagerly imported; there is no loadComponent or loadChildren, so the first load ships the whole app
export const routes: Routes = [
  { path: 'admin', component: AdminComponent },
  { path: 'reports', component: ReportsComponent },
];
