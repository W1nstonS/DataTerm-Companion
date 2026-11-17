import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { UserRead } from '../../../core/models/user.models';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-voice-reference',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './voice-reference.component.html',
  styleUrl: './voice-reference.component.css'
})
export class VoiceReferenceComponent implements OnInit {
  private usersService = inject(UsersService);
  private auth = inject(AuthService);

  users = signal<UserRead[]>([]);
  selectedUserId = signal<number | null>(null);
  selectedFile: File | null = null;
  name = 'my-voice';

  isLoading = signal(false);
  errorMessage = signal('');
  successMessage = signal('');

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe(() => {
      if (this.isGameMaster()) {
        this.usersService.list({ size: 100 }).subscribe({
          next: (res) => this.users.set(res.items),
          error: () => this.errorMessage.set('Failed to load users')
        });
      }
    });
  }

  onFileChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  upload(): void {
    this.errorMessage.set('');
    this.successMessage.set('');

    if (!this.selectedFile) {
      this.errorMessage.set('Select an audio file');
      return;
    }

    this.isLoading.set(true);

    if (this.isGameMaster()) {
      if (!this.selectedUserId()) {
        this.errorMessage.set('Select a user');
        this.isLoading.set(false);
        return;
      }
      this.usersService.uploadVoiceReferenceForUser(this.selectedUserId()!, this.selectedFile, this.name || 'voice').subscribe({
        next: () => {
          this.isLoading.set(false);
          this.successMessage.set('Voice reference uploaded');
          this.selectedFile = null;
        },
        error: (err) => {
          this.isLoading.set(false);
          this.errorMessage.set(err.error?.detail || 'Upload failed');
        }
      });
    } else {
      this.usersService.uploadMyVoiceReference(this.selectedFile, this.name || 'my-voice').subscribe({
        next: () => {
          this.isLoading.set(false);
          this.successMessage.set('Voice reference uploaded');
          this.selectedFile = null;
        },
        error: (err) => {
          this.isLoading.set(false);
          this.errorMessage.set(err.error?.detail || 'Upload failed');
        }
      });
    }
  }
}
