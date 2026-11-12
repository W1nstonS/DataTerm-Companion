import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormBuilder, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { UserRead, CharacterProfileRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-user-detail',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  templateUrl: './user-detail.component.html',
  styleUrl: './user-detail.component.css'
})
export class UserDetailComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private fb = inject(FormBuilder);
  private usersService = inject(UsersService);
  auth = inject(AuthService);

  user = signal<UserRead | null>(null);
  profile = signal<CharacterProfileRead | null>(null);
  isLoading = signal(true);
  errorMessage = signal('');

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
          },
          error: (err) => {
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
      error: (err) => {
        if (err.status !== 404) {
          this.errorMessage.set('Failed to load profile');
        }
        this.isLoading.set(false);
      }
    });
  }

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
        this.passwordSuccess.set('Password changed');
        this.passwordForm.reset();
      },
      error: (err) => {
        this.isSavingPassword.set(false);
        if (err.status === 403) {
          this.passwordError.set('Access denied');
        } else if (err.status === 422) {
          const d = err.error?.detail;
          this.passwordError.set(Array.isArray(d) ? d.map((x: any) => x.msg).join(', ') : 'Validation error');
        } else {
          this.passwordError.set(err.error?.detail || 'Failed to change password');
        }
      }
    });
  }
}
