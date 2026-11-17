import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { DecryptRequest, FileUploadResponse } from '../models/user.models';
import { InterfaceSlotRead, InterfaceSlotUpdate } from '../models/user.models';

@Injectable({ providedIn: 'root' })
export class InterfacesService {
  private http = inject(HttpClient);

  // GM: загрузить и зашифровать
  uploadAndEncrypt(file: File, difficulty: number): Observable<FileUploadResponse> {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('difficulty', String(difficulty));
    return this.http.post<FileUploadResponse>('/api/interfaces/files', fd);
  }

  // Скачать шифротекст (.enc) — публичный эндпоинт, без Authorization
  downloadEncrypted(fileId: number): Observable<Blob> {
    return this.http.get(`/api/interfaces/files/${fileId}/encrypted`, { responseType: 'blob' });
  }

  // Игрок: расшифровать загруженный .enc
  // mode и roll_result — отдельные поля FormData, без JSON-обёртки
  decryptUploaded(file: File, payload: DecryptRequest): Observable<Blob> {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('mode', payload.mode);
    if (payload.mode === 'manual' && payload.roll_result != null) {
      fd.append('roll_result', String(payload.roll_result));
    }
    return this.http.post('/api/interfaces/files/decrypt', fd, { responseType: 'blob' });
  }

  // GM: идеальная расшифровка по file_id
  decryptAsGm(fileId: number): Observable<Blob> {
    return this.http.get(`/api/interfaces/files/${fileId}/decrypt-gm`, { responseType: 'blob' });
  }

  getMySlot(): Observable<InterfaceSlotRead> {
    return this.http.get<InterfaceSlotRead>('/api/interfaces/me');
  }

  getUserSlot(userId: number): Observable<InterfaceSlotRead> {
    return this.http.get<InterfaceSlotRead>(`/api/interfaces/users/${userId}`);
  }

  writeUserSlot(userId: number, payload: Record<string, any>): Observable<InterfaceSlotRead> {
    return this.http.put<InterfaceSlotRead>(`/api/interfaces/users/${userId}`, { payload });
  }
}
