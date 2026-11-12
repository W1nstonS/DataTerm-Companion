import { Component, inject, OnInit, OnDestroy, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subject, Subscription, debounceTime } from 'rxjs';
import { MessagesService } from '../../../core/api/messages.service';
import { AuthService } from '../../../core/auth/auth.service';
import { WebsocketService } from '../../../core/ws/websocket.service';
import { ConversationDetail, MessageRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-conversation-detail',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './conversation-detail.component.html',
  styleUrl: './conversation-detail.component.css'
})
export class ConversationDetailComponent implements OnInit, OnDestroy {
  private route = inject(ActivatedRoute);
  private messagesService = inject(MessagesService);
  private auth = inject(AuthService);
  private ws = inject(WebsocketService);

  conversationId!: number;
  asUserId: number | null = null;
  detail = signal<ConversationDetail | null>(null);
  isLoading = signal(true);
  errorMessage = signal('');
  newText = '';
  isSending = signal(false);
  generateVoice = false;
  peerIsTyping = signal(false);

  audioUrls = signal<Record<number, string>>({});

  private subs = new Subscription();
  private typingInput$ = new Subject<void>();
  private typingTimeout?: ReturnType<typeof setTimeout>;

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.conversationId = Number(this.route.snapshot.paramMap.get('id'));
    const asParam = this.route.snapshot.queryParamMap.get('as');
    this.asUserId = asParam ? Number(asParam) : null;

    this.auth.ensureUserLoaded().subscribe(() => {
      this.load();
      this.ws.connect();
      this.subscribeWs();
      this.subscribeTypingInput();
    });
  }

  private subscribeWs(): void {
    this.subs.add(
      this.ws.onNewMessage().subscribe(ev => {
        if (ev.conversation_id !== this.conversationId) return;
        this.detail.update(d => {
          if (!d || d.messages.some(m => m.id === ev.message.id)) return d;
          return { ...d, messages: [...d.messages, ev.message] };
        });
        this.loadAudioFor([ev.message]);
      })
    );

    this.subs.add(
      this.ws.onTyping().subscribe(ev => {
        if (ev.conversation_id !== this.conversationId) return;
        if (ev.user_id !== this.auth.currentUser()?.id) {
          this.peerIsTyping.set(ev.is_typing);
        }
      })
    );
  }

  private subscribeTypingInput(): void {
    this.subs.add(
      this.typingInput$.pipe(debounceTime(400)).subscribe(() => {
        this.ws.send({ type: 'typing', conversation_id: this.conversationId, is_typing: true });
        if (this.typingTimeout) clearTimeout(this.typingTimeout);
        this.typingTimeout = setTimeout(() => {
          this.ws.send({ type: 'typing', conversation_id: this.conversationId, is_typing: false });
        }, 2000);
      })
    );
  }

  onInputChange(): void {
    this.typingInput$.next();
  }

  private load(): void {
    const req = this.isGameMaster() && this.asUserId
      ? this.messagesService.getConversationAsGm(this.asUserId, this.conversationId)
      : this.messagesService.getMyConversation(this.conversationId);

    req.subscribe({
      next: (d) => {
        this.detail.set(d);
        this.loadAudioFor(d.messages);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.isLoading.set(false);
        this.errorMessage.set(err.status === 403 ? 'Access denied' : 'Failed to load');
      }
    });
  }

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
        error: () => { /* ignore */ }
      });
    });
  }

  send(): void {
    if (!this.newText.trim()) return;
    this.isSending.set(true);
    this.errorMessage.set('');

    const payload = this.isGameMaster() && this.asUserId
      ? { as_user_id: this.asUserId, text: this.newText, generate_voice: this.generateVoice }
      : { text: this.newText, generate_voice: this.generateVoice };

    const req = this.isGameMaster() && this.asUserId
      ? this.messagesService.sendMessageAsGm(this.conversationId, payload as any)
      : this.messagesService.sendMessage(this.conversationId, payload);

    req.subscribe({
      next: (msg) => {
        this.detail.update(d => {
          if (!d || d.messages.some(m => m.id === msg.id)) return d;
          return { ...d, messages: [...d.messages, msg] };
        });
        this.loadAudioFor([msg]);
        this.newText = '';
        this.isSending.set(false);
      },
      error: (err) => {
        this.isSending.set(false);
        if (err.status === 500 && typeof err.error?.detail === 'string' && err.error.detail.includes('CUDA out of memory')) {
          this.errorMessage.set('Voice generation failed: not enough GPU memory. Try sending without voice.');
        } else {
          this.errorMessage.set(err.error?.detail || 'Failed to send');
        }
      }
    });
  }

  senderLabel(senderId: number | null): string {
    const d = this.detail();
    if (!d) return '';
    const myId = this.isGameMaster() && this.asUserId ? this.asUserId : this.auth.currentUser()?.id;
    if (senderId === myId) return 'You';
    if (senderId === d.peer_id) return d.peer_display_name || d.peer_email;
    return `user #${senderId}`;
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
    if (this.typingTimeout) clearTimeout(this.typingTimeout);
    Object.values(this.audioUrls()).forEach(url => URL.revokeObjectURL(url));
  }
}
