import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { PoliceDossierFullRead, PoliceDossierPublicRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-user-dossier',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './user-dossier.component.html',
  styleUrl: './user-dossier.component.css'
})
export class UserDossierComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private usersService = inject(UsersService);
  private auth = inject(AuthService);

  userId!: number;
  isLoading = signal(true);
  errorMessage = signal('');

  publicNotes = signal<string | null>(null);
  secretNotes = signal<string | null>(null);
  secretUnlocked = signal(false);

  editPublic = '';
  editSecret = '';
  editSecretCode = '';
  isSaving = signal(false);

  unlockCode = '';
  isUnlocking = signal(false);
  unlockError = signal('');

  role = () => this.auth.currentUser()?.role;
  isGameMaster = () => this.role() === 'game_master';
  isCop = () => this.role() === 'cop';
  canView = () => this.isGameMaster() || this.isCop();

  ngOnInit(): void {
    const idParam = this.route.snapshot.paramMap.get('id');
    this.userId = idParam ? Number(idParam) : NaN;
    if (isNaN(this.userId)) {
      this.errorMessage.set('Invalid user id');
      this.isLoading.set(false);
      return;
    }

    this.auth.ensureUserLoaded().subscribe({
      next: () => {
        if (!this.canView()) {
          this.isLoading.set(false);
          return;
        }
        this.loadDossier();
      },
      error: () => {
        this.isLoading.set(false);
        this.errorMessage.set('Failed to load current user');
      }
    });
  }

  private loadDossier(): void {
    this.usersService.getDossier(this.userId).subscribe({
      next: (d: PoliceDossierPublicRead) => {
        this.publicNotes.set(d.public_notes);
        this.editPublic = d.public_notes ?? '';
        this.isLoading.set(false);
      },
      error: (err) => {
        this.isLoading.set(false);
        if (err.status === 404) {
          this.publicNotes.set(null);
          this.editPublic = '';
        } else if (err.status === 403) {
          this.errorMessage.set('Access denied');
        } else {
          this.errorMessage.set('Failed to load dossier');
        }
      }
    });
  }

  saveAsGm(): void {
    this.isSaving.set(true);
    this.errorMessage.set('');

    const payload = {
      public_notes: this.editPublic || null,
      secret_notes: this.editSecret || null,
      secret_code: this.editSecretCode || null
    };

    this.usersService.updateDossier(this.userId, payload).subscribe({
      next: (full: PoliceDossierFullRead) => {
        this.publicNotes.set(full.public_notes);
        this.secretNotes.set(full.secret_notes);
        this.secretUnlocked.set(true);
        this.isSaving.set(false);
      },
      error: (err) => {
        this.isSaving.set(false);
        this.errorMessage.set(err.error?.detail || 'Failed to save dossier');
      }
    });
  }

  unlock(): void {
    this.unlockError.set('');
    if (!this.unlockCode) {
      this.unlockError.set('Enter secret code');
      return;
    }
    this.isUnlocking.set(true);
    this.usersService.unlockDossier(this.userId, this.unlockCode).subscribe({
      next: (full: PoliceDossierFullRead) => {
        this.secretNotes.set(full.secret_notes);
        this.secretUnlocked.set(true);
        this.isUnlocking.set(false);
      },
      error: (err) => {
        this.isUnlocking.set(false);
        this.unlockError.set(err.status === 403 ? 'Invalid code' : 'Failed to unlock');
      }
    });
  }
}
