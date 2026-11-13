import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { MiniSiteCreate, MiniSiteListItem, MiniSiteRead, MiniSiteUpdate } from '../models/user.models';

@Injectable({ providedIn: 'root' })
export class SitesService {
  private http = inject(HttpClient);

  list(): Observable<MiniSiteListItem[]> {
    return this.http.get<MiniSiteListItem[]>('/api/interfaces/sites');
  }

  get(slug: string): Observable<MiniSiteRead> {
    return this.http.get<MiniSiteRead>(`/api/interfaces/sites/${slug}`);
  }

  create(payload: MiniSiteCreate): Observable<MiniSiteRead> {
    return this.http.post<MiniSiteRead>('/api/interfaces/sites', payload);
  }

  update(slug: string, payload: MiniSiteUpdate): Observable<MiniSiteRead> {
    return this.http.patch<MiniSiteRead>(`/api/interfaces/sites/${slug}`, payload);
  }

  delete(slug: string): Observable<void> {
    return this.http.delete<void>(`/api/interfaces/sites/${slug}`);
  }
}
