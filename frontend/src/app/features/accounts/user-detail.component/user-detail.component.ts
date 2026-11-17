import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule, ReactiveFormsModule, FormBuilder, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { UsersService } from '../../../core/api/users';
import { InterfacesService } from '../../../core/api/interfaces.service';
import { AuthService } from '../../../core/auth/auth.service';
import { UserRead, CharacterProfileRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-user-detail',
  standalone: true,
  imports: [CommonModule, FormsModule, ReactiveFormsModule, RouterLink],
  templateUrl: './user-detail.component.html',
  styleUrl: './user-detail.component.css'
})
export class UserDetailComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private fb = inject(FormBuilder);
  private usersService = inject(UsersService);
  private interfaces = inject(InterfacesService);
  auth = inject(AuthService);

  user = signal<UserRead | null>(null);
  profile = signal<CharacterProfileRead | null>(null);
  isLoading = signal(true);
  errorMessage = signal('');

  // Слот (GM)
  slotType = 'chip';
  slotTitle = '';
  slotText = '';
  slotFileUrl = '';
  slotError = signal('');
  slotSuccess = signal('');
  isSavingSlot = signal(false);

  // Смена пароля
  passwordForm = this.fb.nonNullable.group({
    new_password: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(128)]]
  });
  isSavingPassword = signal(false);
  passwordError = signal('');
  passwordSuccess = signal('');

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';
  isSelf = () => this.auth.currentUser()?.id === this.user()?.id;
  canChangePassword = () => this.isGameMaster() || this.isSelf();

  ngOnInit(): void {
    const idParam = this.route.snapshot.paramMap.get('id');
    const id = idParam ? Number(idParam) : NaN;
    if (isNaN(id)) {
      this.errorMessage.set('Invalid user id');
      this.isLoading.set(false);
      return;
    }

    this.auth.ensureUserLoaded().subscribe({
      next: () => {
        this.usersService.getById(id).subscribe({
          next: (user) => {
            this.user.set(user);
            this.loadProfile(id);
            if (this.isGameMaster()) this.loadSlot(id);
          },
          error: (err: any) => {
            this.isLoading.set(false);
            this.errorMessage.set(err.status === 404 ? 'User not found' : 'Failed to load user');
          }
        });
      },
      error: () => {
        this.isLoading.set(false);
        this.errorMessage.set('Failed to load current user');
      }
    });
  }

  private loadProfile(id: number): void {
    this.usersService.getProfile(id).subscribe({
      next: (p) => {
        this.profile.set(p);
        this.isLoading.set(false);
      },
      error: (err: any) => {
        if (err.status !== 404) {
          this.errorMessage.set('Failed to load profile');
        }
        this.isLoading.set(false);
      }
    });
  }

  private loadSlot(userId: number): void {
  this.interfaces.getUserSlot(userId).subscribe({
    next: (res) => {
      const p = res.payload ?? {};
      this.slotType = p['type'] ?? 'chip';
      this.slotTitle = p['title'] ?? '';
      this.slotText = p['text'] ?? '';
      this.slotFileUrl = p['file_url'] ?? '';
    },
    error: (err: any) => {
      if (err.status !== 404) this.slotError.set('FAILED TO LOAD SLOT');
      // при 404 оставляем пустые поля — GM заполнит
    }
  });
}

saveSlot(): void {
  const u = this.user();
  if (!u) return;
  this.isSavingSlot.set(true);
  this.slotError.set('');
  this.slotSuccess.set('');

  const payload: Record<string, any> = {
    type: this.slotType,
    title: this.slotTitle,
    text: this.slotText
  };
  if (this.slotFileUrl.trim()) payload['file_url'] = this.slotFileUrl.trim();

  this.interfaces.writeUserSlot(u.id, payload).subscribe({
    next: () => {
      this.isSavingSlot.set(false);
      this.slotSuccess.set('SLOT SAVED');
    },
    error: (err: any) => {
      this.isSavingSlot.set(false);
      this.slotError.set(err.error?.detail || 'FAILED TO SAVE');
    }
  });
}

  // --- Роль / удаление ---
  changeRole(newRole: string): void {
    const u = this.user();
    if (!u) return;
    this.usersService.updateRole(u.id, newRole).subscribe({
      next: (updated) => this.user.set(updated),
      error: () => this.errorMessage.set('Failed to change role')
    });
  }

  deleteUser(): void {
    const u = this.user();
    if (!u) return;
    if (!confirm(`Delete ${u.email}?`)) return;
    this.usersService.delete(u.id).subscribe({
      next: () => this.router.navigate(['/users']),
      error: () => this.errorMessage.set('Failed to delete user')
    });
  }

  // --- Пароль ---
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
}
