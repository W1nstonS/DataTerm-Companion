import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { CharacterProfileRead, CharacterProfileUpdate, CursorPaginatedUsers, PoliceDossierFullRead, PoliceDossierPublicRead, PoliceDossierUpdate, UserCreate, UserRead } from '../models/user.models';

@Injectable({ providedIn: 'root' })
export class UsersService {
  private http = inject(HttpClient);

  list(params: { cursor?: number; size?: number; search?: string; role?: string }): Observable<CursorPaginatedUsers> {
    let httpParams = new HttpParams();
    if (params.cursor) httpParams = httpParams.set('cursor', params.cursor);
    if (params.size) httpParams = httpParams.set('size', params.size);
    if (params.search) httpParams = httpParams.set('search', params.search);
    if (params.role) httpParams = httpParams.set('role', params.role);
    return this.http.get<CursorPaginatedUsers>('/api/accounts/users', { params: httpParams });
  }

  create(payload: UserCreate): Observable<UserRead> {
    return this.http.post<UserRead>('/api/accounts/users', payload);
  }

  delete(userId: number): Observable<void> {
    return this.http.delete<void>(`/api/accounts/users/${userId}`);
  }

  updateRole(userId: number, newRole: string): Observable<UserRead> {
    return this.http.patch<UserRead>(`/api/accounts/users/${userId}/role`, null, {
      params: { new_role: newRole }
    });
  }
  getById(userId: number): Observable<UserRead> {
    return this.http.get<UserRead>(`/api/accounts/users/${userId}`);
  }

  getProfile(userId: number): Observable<CharacterProfileRead> {
    return this.http.get<CharacterProfileRead>(`/api/accounts/users/${userId}/profile`);
  }

  updateProfile(userId: number, payload: CharacterProfileUpdate): Observable<CharacterProfileRead> {
    return this.http.patch<CharacterProfileRead>(`/api/accounts/users/${userId}/profile`, payload);
  }

  listSkills(): Observable<any> {
    return this.http.get('/api/accounts/references/skills');
  }

  listStats(): Observable<any> {
    return this.http.get('/api/accounts/references/stats');
  }

  getDossier(userId: number): Observable<PoliceDossierPublicRead> {
    return this.http.get<PoliceDossierPublicRead>(`/api/accounts/users/${userId}/dossier`);
  }

  updateDossier(userId: number, payload: PoliceDossierUpdate): Observable<PoliceDossierFullRead> {
    return this.http.patch<PoliceDossierFullRead>(`/api/accounts/users/${userId}/dossier`, payload);
  }

  unlockDossier(userId: number, code: string): Observable<PoliceDossierFullRead> {
    return this.http.post<PoliceDossierFullRead>(`/api/accounts/users/${userId}/dossier/unlock`, { code });
  }
  changePassword(userId: number, newPassword: string): Observable<void> {
    return this.http.patch<void>(`/api/accounts/users/${userId}/password`, { new_password: newPassword });
  }
  uploadMyVoiceReference(file: File, name: string = 'my-voice'): Observable<void> {
    const fd = new FormData();
    fd.append('ref_audio', file);
    fd.append('name', name);
    return this.http.post<void>('/api/accounts/me/voice-reference', fd);
  }

  uploadVoiceReferenceForUser(userId: number, file: File, name: string = 'voice'): Observable<void> {
    const fd = new FormData();
    fd.append('ref_audio', file);
    fd.append('name', name);
    return this.http.post<void>(`/api/accounts/users/${userId}/voice-reference`, fd);
  }

  getMe(): Observable<UserRead> {
    return this.http.get<UserRead>('/api/accounts/me');
  }
}
