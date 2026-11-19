import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { InterfacesService } from '../../../core/api/interfaces.service';
import { AuthService } from '../../../core/auth/auth.service';
import { FileUploadResponse } from '../../../core/models/user.models';
import { RouterLink } from '@angular/router';

interface UploadedFile extends FileUploadResponse {}

@Component({
  selector: 'app-files',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, RouterLink],
  templateUrl: './files.component.html',
  styleUrl: './files.component.css'
})
export class FilesComponent {
  private interfaces = inject(InterfacesService);
  private auth = inject(AuthService);

  // GM: загрузка
  selectedFile: File | null = null;
  difficulty = 5;
  isUploading = signal(false);
  uploadError = signal('');
  uploaded = signal<UploadedFile[]>([]);

  // Игрок: расшифровка
  encFile: File | null = null;
  mode: 'auto' | 'manual' = 'auto';
  rollResult: number | null = null;
  isDecrypting = signal(false);
  decryptError = signal('');
  decryptedUrl = signal<string | null>(null);
  decryptedName = signal<string>('decrypted');

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  onFileChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  upload(): void {
    if (!this.selectedFile) { this.uploadError.set('FILES.SELECT_FILE'); return; }
    this.isUploading.set(true);
    this.uploadError.set('');
    this.interfaces.uploadAndEncrypt(this.selectedFile, this.difficulty).subscribe({
      next: (res) => {
        this.uploaded.update(list => [res, ...list]);
        this.isUploading.set(false);
        this.selectedFile = null;
      },
      error: () => {
        this.isUploading.set(false);
        this.uploadError.set('FILES.UPLOAD_FAILED');
      }
    });
  }

  downloadEnc(fileId: number, originalName: string): void {
    this.interfaces.downloadEncrypted(fileId).subscribe({
      next: (blob) => this.saveBlob(blob, `${originalName}.enc`),
      error: () => this.uploadError.set('FILES.DOWNLOAD_FAILED')
    });
  }

  decryptGm(fileId: number, originalName: string): void {
    this.interfaces.decryptAsGm(fileId).subscribe({
      next: (blob) => this.saveBlob(blob, originalName),
      error: () => this.uploadError.set('FILES.DECRYPT_FAILED')
    });
  }

  onEncChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.encFile = input.files?.[0] ?? null;
  }

  decrypt(): void {
    if (!this.encFile) { this.decryptError.set('FILES.SELECT_ENC'); return; }
    this.isDecrypting.set(true);
    this.decryptError.set('');
    if (this.decryptedUrl()) {
      URL.revokeObjectURL(this.decryptedUrl()!);
      this.decryptedUrl.set(null);
    }

    const payload = this.mode === 'manual'
      ? { mode: 'manual' as const, roll_result: this.rollResult ?? 0 }
      : { mode: 'auto' as const };

    this.interfaces.decryptUploaded(this.encFile, payload).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        this.decryptedUrl.set(url);
        this.decryptedName.set(this.encFile!.name.replace(/\.enc$/, '') || 'decrypted');
        this.isDecrypting.set(false);
      },
      error: () => {
        this.isDecrypting.set(false);
        this.decryptError.set('FILES.DECRYPT_FAILED');
      }
    });
  }

  private saveBlob(blob: Blob, filename: string): void {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }
}
