// Dummy Angular component for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format.
import { Component, OnInit } from '@angular/core';
import { HttpClient } from '@angular/common/http';
// PLANTED:FE-BUNDLE the legacy whole-library RxJS import pulls in every operator
import { Observable } from 'rxjs/Rx';
// PLANTED:FE-BUNDLE the whole lodash library is bundled for one helper
import * as _ from 'lodash';

@Component({ selector: 'app-root', templateUrl: './app.component.html' })
export class AppComponent implements OnInit {
  items: any[] = [];

  constructor(private http: HttpClient) {}

  ngOnInit() {
    // PLANTED:FE-POLL the list is re-fetched every second by every open tab
    setInterval(() => this.http.get<any[]>('/api/items').subscribe((d) => (this.items = _.sortBy(d, 'name'))), 1000);
  }
}
