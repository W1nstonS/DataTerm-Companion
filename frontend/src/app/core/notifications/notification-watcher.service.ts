import { Injectable, inject, OnDestroy } from '@angular/core';
import { Subscription } from 'rxjs';
import { WebsocketService } from '../ws/websocket.service';
import { AuthService } from '../auth/auth.service';
import { NotificationService } from './notification.service';

@Injectable({ providedIn: 'root' })
export class NotificationWatcherService implements OnDestroy {
  private ws = inject(WebsocketService);
  private auth = inject(AuthService);
  private notifications = inject(NotificationService);

  private sub?: Subscription;
  private started = false;

  start(): void {
    if (this.started) return;
    this.started = true;

    this.ws.connect();

    this.sub = this.ws.onNewMessage().subscribe(ev => {
      const myId = this.auth.currentUser()?.id;
      if (!myId) return;
      if (ev.message.sender_id === myId) return;
      if (ev.conversation_id === this.notifications.activeConversationId()) return;

      this.notifications.push({
        kind: 'message',
        title: 'NOTIFICATIONS.NEW_MESSAGE',
        body: ev.message.text || '(voice)',
        route: '/messages',
        queryParams: { id: ev.conversation_id }
      });
    });
  }

  ngOnDestroy(): void {
    this.sub?.unsubscribe();
  }
}
