import { ChangeDetectionStrategy, Component } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { timer, switchMap } from 'rxjs';
import { debounceTime } from 'rxjs/operators';

@Component({ selector: 'app-root', templateUrl: './app.component.html', changeDetection: ChangeDetectionStrategy.OnPush })
export class AppComponent {
  items$ = timer(0, 30000).pipe(switchMap(() => this.http.get<any[]>('/api/items?limit=50')), debounceTime(100));

  constructor(private http: HttpClient) {}

  trackById(_: number, item: { id: number }) {
    return item.id;
  }
}
