import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { UserRead } from '../../../core/models/user.models';
import { RouterLink } from '@angular/router';


@Component({
  selector: 'app-user-list',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, RouterLink],
  templateUrl: './user-list.html',
  styleUrl: './user-list.css'
})
export class UserListComponent implements OnInit {
  private usersService = inject(UsersService);
  private auth = inject(AuthService);

  users = signal<UserRead[]>([]);
  total = signal(0);
  isLoading = signal(false);
  errorMessage = signal('');
  search = '';

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.isLoading.set(true);
    this.errorMessage.set('');
    this.usersService.list({ size: 50, search: this.search || undefined }).subscribe({
      next: (res) => {
        this.users.set(res.items);
        this.total.set(res.total);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.isLoading.set(false);
        this.errorMessage.set(err.status === 403 ? 'Access denied' : 'Failed to load users');
      }
    });
  }

  onSearch(): void {
    this.load();
  }

  deleteUser(user: UserRead): void {
    if (!confirm(`Delete ${user.email}?`)) return;
    this.usersService.delete(user.id).subscribe({
      next: () => this.users.update(list => list.filter(u => u.id !== user.id)),
      error: () => this.errorMessage.set('Failed to delete user')
    });
  }

  changeRole(user: UserRead, newRole: string): void {
    this.usersService.updateRole(user.id, newRole).subscribe({
      next: (updated) => this.users.update(list => list.map(u => u.id === updated.id ? updated : u)),
      error: () => this.errorMessage.set('Failed to change role')
    });
  }
}
