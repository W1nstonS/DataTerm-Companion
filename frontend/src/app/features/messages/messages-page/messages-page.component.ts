import {
  Component, inject, OnInit, OnDestroy, signal,
  ViewChild, ElementRef, AfterViewChecked
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subject, Subscription, debounceTime } from 'rxjs';
import { MessagesService } from '../../../core/api/messages.service';
import { UsersService } from '../../../core/api/users';
import { AuthService } from '../../../core/auth/auth.service';
import { WebsocketService } from '../../../core/ws/websocket.service';
import { NotificationService } from '../../../core/notifications/notification.service';
import { BbsAudioPlayerComponent } from '../../../shared/bbs-audio-player/bbs-audio-player.component';
import {
  ConversationDetail, ConversationListItem, MessageRead, UserRead
} from '../../../core/models/user.models';

@Component({
  selector: 'app-messages-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, BbsAudioPlayerComponent],
  templateUrl: './messages-page.component.html',
  styleUrl: './messages-page.component.css'
})
export class MessagesPageComponent implements OnInit, OnDestroy, AfterViewChecked {
  private messagesService = inject(MessagesService);
  private usersService = inject(UsersService);
  private auth = inject(AuthService);
  private ws = inject(WebsocketService);
  private notifications = inject(NotificationService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  @ViewChild('messagesContainer') private messagesContainer?: ElementRef<HTMLDivElement>;

  // Список
  conversations = signal<ConversationListItem[]>([]);
  isLoadingList = signal(true);
  listError = signal('');

  // Деталь
  selectedId = signal<number | null>(null);
  detail = signal<ConversationDetail | null>(null);
  isLoadingDetail = signal(false);
  detailError = signal('');

  // GM
  users = signal<UserRead[]>([]);
  asUserId = signal<number | null>(null);

  // Новый диалог
  showNewForm = signal(false);
  newEmail = '';
  newText = '';
  isCreating = signal(false);
  createError = signal('');

  // Отправка
  newMessage = '';
  isSending = signal(false);
  generateVoice = false;

  // Аудио
  audioUrls = signal<Record<number, string>>({});
  peerIsTyping = signal(false);

  // Скролл
  showNewMessageButton = signal(false);
  private shouldScroll = false;

  private subs = new Subscription();
  private typingInput$ = new Subject<void>();
  private typingTimeout?: ReturnType<typeof setTimeout>;

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe(() => {
      this.ws.connect();
      this.subscribeWs();
      this.subscribeTypingInput();

      if (this.isGameMaster()) this.loadUsers();
      else this.loadMyConversations();

      const as = this.route.snapshot.queryParamMap.get('as');
      if (as) this.asUserId.set(Number(as));

      // реакция на смену queryParams (клик по уведомлению)
      this.subs.add(
        this.route.queryParamMap.subscribe(params => {
          const id = params.get('id');
          if (id && Number(id) !== this.selectedId()) {
            this.openConversation(Number(id));
          }
        })
      );
    });
  }

  ngAfterViewChecked(): void {
    if (this.shouldScroll && this.messagesContainer) {
      this.shouldScroll = false;
      const el = this.messagesContainer.nativeElement;
      el.scrollTop = el.scrollHeight;
    }
  }


  // --- Скролл ---
  private isNearBottom(): boolean {
    const el = this.messagesContainer?.nativeElement;
    if (!el) return true;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    // console.log('[isNearBottom]', { scrollHeight: el.scrollHeight, scrollTop: el.scrollTop, clientHeight: el.clientHeight, distance });
    return distance < 200;
  }

  scrollToBottom(): void {
    this.showNewMessageButton.set(false);
    const el = this.messagesContainer?.nativeElement;
    if (!el) {
      this.shouldScroll = true; // контейнера ещё нет — отложим
      return;
    }
    // скроллим сразу и ещё дважды с задержкой (аудио грузится асинхронно)
    el.scrollTop = el.scrollHeight;
    setTimeout(() => { el.scrollTop = el.scrollHeight; }, 100);
    setTimeout(() => { el.scrollTop = el.scrollHeight; }, 400);
  }

  onScroll(): void {
    if (this.isNearBottom()) this.showNewMessageButton.set(false);
  }

  // --- WS ---
  private subscribeWs(): void {
    this.subs.add(this.ws.onNewMessage().subscribe(ev => {
      const isCurrent = ev.conversation_id === this.selectedId();
      if (!isCurrent) {
        this.refreshList();
        return;
      }

      const nearBottom = this.isNearBottom();
      this.detail.update(d => {
        if (!d || d.messages.some(m => m.id === ev.message.id)) return d;
        return { ...d, messages: [...d.messages, ev.message] };
      });
      this.loadAudioFor([ev.message]);

      if (nearBottom) {
        this.scrollToBottom();
        // повторный скролл, когда аудио загрузится и высота изменится
        setTimeout(() => this.scrollToBottom(), 400);
      } else {
        this.showNewMessageButton.set(true);
      }

      this.refreshList();
    }));

    this.subs.add(this.ws.onTyping().subscribe(ev => {
      if (ev.conversation_id !== this.selectedId()) return;
      if (ev.user_id !== this.auth.currentUser()?.id) {
        this.peerIsTyping.set(ev.is_typing);
      }
    }));
  }

  private subscribeTypingInput(): void {
    this.subs.add(this.typingInput$.pipe(debounceTime(400)).subscribe(() => {
      const id = this.selectedId();
      if (!id) return;
      this.ws.send({ type: 'typing', conversation_id: id, is_typing: true });
      if (this.typingTimeout) clearTimeout(this.typingTimeout);
      this.typingTimeout = setTimeout(() => {
        this.ws.send({ type: 'typing', conversation_id: id, is_typing: false });
      }, 2000);
    }));
  }

  onInputChange(): void {
    this.typingInput$.next();
  }

  // --- Список ---
  private loadUsers(): void {
    this.usersService.list({ size: 100 }).subscribe({
      next: (res) => this.users.set(res.items),
      error: () => this.listError.set('Failed to load users')
    });
  }

  onSelectAsUser(userId: number): void {
    this.asUserId.set(userId);
    this.selectedId.set(null);
    this.detail.set(null);
    this.loadUserConversationsAsGm(userId);
  }

  private loadUserConversationsAsGm(userId: number): void {
    this.isLoadingList.set(true);
    this.messagesService.listUserConversationsAsGm(userId).subscribe({
      next: (list) => { this.conversations.set(list); this.isLoadingList.set(false); },
      error: () => { this.listError.set('Failed to load conversations'); this.isLoadingList.set(false); }
    });
  }

  private loadMyConversations(): void {
    this.isLoadingList.set(true);
    this.messagesService.listMyConversations().subscribe({
      next: (list) => { this.conversations.set(list); this.isLoadingList.set(false); },
      error: () => { this.listError.set('Failed to load conversations'); this.isLoadingList.set(false); }
    });
  }

  private refreshList(): void {
    if (this.isGameMaster()) {
      const as = this.asUserId();
      if (as) this.loadUserConversationsAsGm(as);
    } else {
      this.loadMyConversations();
    }
  }

  // --- Диалог ---
  openConversation(id: number): void {
    this.selectedId.set(id);
    this.isLoadingDetail.set(true);
    this.detailError.set('');
    this.detail.set(null);
    this.peerIsTyping.set(false);
    this.showNewMessageButton.set(false);
    this.notifications.activeConversationId.set(id);

    const req = this.isGameMaster() && this.asUserId()
      ? this.messagesService.getConversationAsGm(this.asUserId()!, id)
      : this.messagesService.getMyConversation(id);

    req.subscribe({
      next: (d) => {
        this.detail.set(d);
        this.loadAudioFor(d.messages);
        this.isLoadingDetail.set(false);
        this.scrollToBottom();
      },
      error: (err: any) => {
        this.isLoadingDetail.set(false);
        this.detailError.set(err.status === 403 ? 'Access denied' : 'Failed to load');
      }
    });
  }

  backToList(): void {
    this.selectedId.set(null);
    this.detail.set(null);
    this.peerIsTyping.set(false);
    this.showNewMessageButton.set(false);
    this.notifications.activeConversationId.set(null);
  }

  // --- Новый диалог ---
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
      const as = this.asUserId();
      if (!as) { this.createError.set('Select a user first'); this.isCreating.set(false); return; }
      this.messagesService.startConversationAsGm({
        as_user_id: as, target_email: this.newEmail, text: this.newText,
        generate_voice: this.generateVoice
      }).subscribe({
        next: (conv: any) => {
          this.isCreating.set(false);
          this.showNewForm.set(false);
          this.refreshList();
          this.openConversation(conv.id);
        },
        error: (err: any) => {
          this.isCreating.set(false);
          this.createError.set(err.status === 404 ? 'User with this email not found' : (err.error?.detail || 'Failed to create'));
        }
      });
    } else {
      this.messagesService.startConversation({ email: this.newEmail, text: this.newText }).subscribe({
        next: (conv: any) => {
          this.isCreating.set(false);
          this.showNewForm.set(false);
          this.refreshList();
          this.openConversation(conv.id);
        },
        error: (err: any) => {
          this.isCreating.set(false);
          this.createError.set(err.status === 404 ? 'User with this email not found' : (err.error?.detail || 'Failed to create'));
        }
      });
    }
  }

  // --- Отправка ---
  send(): void {
    const id = this.selectedId();
    if (!id || !this.newMessage.trim()) return;
    this.isSending.set(true);
    this.detailError.set('');

    const payload = this.isGameMaster() && this.asUserId()
      ? { as_user_id: this.asUserId()!, text: this.newMessage, generate_voice: this.generateVoice }
      : { text: this.newMessage, generate_voice: this.generateVoice };

    const req = this.isGameMaster() && this.asUserId()
      ? this.messagesService.sendMessageAsGm(id, payload as any)
      : this.messagesService.sendMessage(id, payload);

    req.subscribe({
      next: (msg) => {
        this.detail.update(d => {
          if (!d || d.messages.some(m => m.id === msg.id)) return d;
          return { ...d, messages: [...d.messages, msg] };
        });
        this.loadAudioFor([msg]);
        this.newMessage = '';
        this.isSending.set(false);
        this.scrollToBottom();
      },
      error: (err: any) => {
        this.isSending.set(false);
        if (err.status === 500 && typeof err.error?.detail === 'string' && err.error.detail.includes('CUDA out of memory')) {
          this.detailError.set('Voice generation failed: not enough GPU memory. Try without voice.');
        } else {
          this.detailError.set(err.error?.detail || 'Failed to send');
        }
      }
    });
  }

  // --- Аудио ---
  private loadAudioFor(messages: MessageRead[]): void {
    const current = this.audioUrls();
    const toLoad = messages.filter(m => m.audio_path && !current[m.id]);
    if (!toLoad.length) return;
    toLoad.forEach(m => {
      this.messagesService.getMessageAudio(m.id).subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          this.audioUrls.update(map => ({ ...map, [m.id]: url }));
        },
        error: () => {}
      });
    });
  }

  senderLabel(senderId: number | null): string {
    const d = this.detail();
    if (!d) return '';
    const myId = this.isGameMaster() && this.asUserId() ? this.asUserId() : this.auth.currentUser()?.id;
    if (senderId === myId) return 'You';
    if (senderId === d.peer_id) return d.peer_display_name || d.peer_email;
    return `user #${senderId}`;
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
    this.notifications.activeConversationId.set(null);
    if (this.typingTimeout) clearTimeout(this.typingTimeout);
    Object.values(this.audioUrls()).forEach(url => URL.revokeObjectURL(url));
  }
}
