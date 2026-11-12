import { Component, inject, OnInit, OnDestroy, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { MessagesService } from '../../../core/api/messages.service';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { WebsocketService } from '../../../core/ws/websocket.service';
import { ConversationListItem, UserRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-conversation-list',
  standalone: true,
  imports: [CommonModule, RouterLink, FormsModule],
  templateUrl: './conversation-list.component.html',
  styleUrl: './conversation-list.component.css'
})
export class ConversationListComponent implements OnInit, OnDestroy {
  private messagesService = inject(MessagesService);
  private usersService = inject(UsersService);
  private auth = inject(AuthService);
  private ws = inject(WebsocketService);
  private router = inject(Router);

  conversations = signal<ConversationListItem[]>([]);
  isLoading = signal(true);
  errorMessage = signal('');
  users = signal<UserRead[]>([]);
  selectedUserId = signal<number | null>(null);

  showNewForm = signal(false);
  newEmail = '';
  newText = '';
  isCreating = signal(false);
  createError = signal('');

  generateVoice = false;

  private subs = new Subscription();

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe(() => {
      this.ws.connect();
      this.subs.add(this.ws.onNewMessage().subscribe(() => this.refresh()));
      if (this.isGameMaster()) this.loadUsers();
      else this.loadMyConversations();
    });
  }

  private refresh(): void {
    if (this.isGameMaster()) {
      if (this.selectedUserId()) this.onSelectUser(this.selectedUserId()!);
    } else {
      this.loadMyConversations();
    }
  }

  private loadMyConversations(): void {
    this.isLoading.set(true);
    this.messagesService.listMyConversations().subscribe({
      next: (list) => { this.conversations.set(list); this.isLoading.set(false); },
      error: () => { this.errorMessage.set('Failed to load conversations'); this.isLoading.set(false); }
    });
  }

  private loadUsers(): void {
    this.isLoading.set(true);
    this.usersService.list({ size: 100 }).subscribe({
      next: (res) => { this.users.set(res.items); this.isLoading.set(false); },
      error: () => { this.errorMessage.set('Failed to load users'); this.isLoading.set(false); }
    });
  }

  onSelectUser(userId: number): void {
    this.selectedUserId.set(userId);
    this.isLoading.set(true);
    this.messagesService.listUserConversationsAsGm(userId).subscribe({
      next: (list) => { this.conversations.set(list); this.isLoading.set(false); },
      error: () => { this.errorMessage.set('Failed to load conversations'); this.isLoading.set(false); }
    });
  }

  toggleNewForm(): void {
    this.showNewForm.update(v => !v);
    this.createError.set('');
    this.newEmail = '';
    this.newText = '';
  }

  createConversation(): void {
    if (!this.newEmail.trim() || !this.newText.trim()) {
      this.createError.set('Email and message are required');
      return;
    }
    this.isCreating.set(true);
    this.createError.set('');

    if (this.isGameMaster()) {
      if (!this.selectedUserId()) {
        this.createError.set('Select a user first');
        this.isCreating.set(false);
        return;
      }
      this.messagesService.startConversationAsGm({
        as_user_id: this.selectedUserId()!,
        target_email: this.newEmail,
        text: this.newText,
        generate_voice: this.generateVoice
      }).subscribe({
        next: (conv) => {
          this.isCreating.set(false);
          this.showNewForm.set(false);
          this.router.navigate(['/messages', conv.id], { queryParams: { as: this.selectedUserId() } });
        },
        error: (err) => {
          this.isCreating.set(false);
          this.createError.set(err.status === 404 ? 'User with this email not found' : (err.error?.detail || 'Failed to create conversation'));
        }
      });
    } else {
      this.messagesService.startConversation({ email: this.newEmail, text: this.newText }).subscribe({
        next: (conv) => {
          this.isCreating.set(false);
          this.showNewForm.set(false);
          this.router.navigate(['/messages', conv.id]);
        },
        error: (err) => {
          this.isCreating.set(false);
          this.createError.set(err.status === 404 ? 'User with this email not found' : (err.error?.detail || 'Failed to create conversation'));
        }
      });
    }
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
  }
}
