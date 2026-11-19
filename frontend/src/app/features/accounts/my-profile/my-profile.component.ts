import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { UserRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-my-profile',
  standalone: true,
  imports: [CommonModule, FormsModule, ReactiveFormsModule, RouterLink],
  templateUrl: './my-profile.component.html',
  styleUrl: './my-profile.component.css'
})
export class MyProfileComponent implements OnInit {
  private usersService = inject(UsersService);
  private auth = inject(AuthService);
  private fb = inject(FormBuilder);
  private router = inject(Router);

  user = signal<UserRead | null>(null);
  isLoading = signal(true);
  errorMessage = signal('');

  // Voice reference
  voiceFile: File | null = null;
  voiceName = 'my-voice';
  isUploadingVoice = signal(false);
  voiceError = signal('');
  voiceSuccess = signal('');

  // Смена пароля
  passwordForm = this.fb.nonNullable.group({
    new_password: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(128)]]
  });
  isSavingPassword = signal(false);
  passwordError = signal('');
  passwordSuccess = signal('');

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe({
      next: () => {
        // берём из сигнала auth, чтобы не делать лишний запрос
        this.user.set(this.auth.currentUser());
        if (!this.user()) {
          this.usersService.getMe().subscribe({
            next: (u) => { this.user.set(u); this.isLoading.set(false); },
            error: () => { this.isLoading.set(false); this.errorMessage.set('FAILED TO LOAD PROFILE'); }
          });
        } else {
          this.isLoading.set(false);
        }
      },
      error: () => { this.isLoading.set(false); this.errorMessage.set('FAILED TO LOAD PROFILE'); }
    });
  }

  onVoiceFileChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.voiceFile = input.files?.[0] ?? null;
  }

  uploadVoice(): void {
    if (!this.voiceFile) {
      this.voiceError.set('SELECT AN AUDIO FILE');
      return;
    }
    this.isUploadingVoice.set(true);
    this.voiceError.set('');
    this.voiceSuccess.set('');

    this.usersService.uploadMyVoiceReference(this.voiceFile, this.voiceName || 'my-voice').subscribe({
      next: () => {
        this.isUploadingVoice.set(false);
        this.voiceSuccess.set('VOICE REFERENCE UPLOADED');
        this.voiceFile = null;
      },
      error: (err: any) => {
        this.isUploadingVoice.set(false);
        this.voiceError.set(err.error?.detail || 'UPLOAD FAILED');
      }
    });
  }

  changePassword(): void {
    if (this.passwordForm.invalid) {
      this.passwordForm.markAllAsTouched();
      return;
    }
    const u = this.user();
    if (!u) return;

    this.isSavingPassword.set(true);
    this.passwordError.set('');
    this.passwordSuccess.set('');

    this.usersService.changePassword(u.id, this.passwordForm.getRawValue().new_password).subscribe({
      next: () => {
        this.isSavingPassword.set(false);
        this.passwordSuccess.set('PASSWORD CHANGED');
        this.passwordForm.reset();
      },
      error: (err: any) => {
        this.isSavingPassword.set(false);
        if (err.status === 403) {
          this.passwordError.set('ACCESS DENIED');
        } else if (err.status === 422) {
          const d = err.error?.detail;
          this.passwordError.set(Array.isArray(d) ? d.map((x: any) => x.msg).join(', ') : 'VALIDATION ERROR');
        } else {
          this.passwordError.set(err.error?.detail || 'FAILED TO CHANGE PASSWORD');
        }
      }
    });
  }

  logout(): void {
    this.auth.logout();
  }
}
