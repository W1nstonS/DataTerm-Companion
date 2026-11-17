import { Injectable, signal, inject, NgZone } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Subject, Observable, take } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { environment } from '../../../environments/environment';
import { WsNewMessage, WsTicket, WsTyping, WsSlotUpdated } from '../models/user.models';

@Injectable({ providedIn: 'root' })
export class WebsocketService {
  private http = inject(HttpClient);
  private auth = inject(AuthService);
  private zone = inject(NgZone);

  private ws: WebSocket | null = null;
  private newMessageSubject = new Subject<WsNewMessage>();
  private typingSubject = new Subject<WsTyping>();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 10;
  private shouldReconnect = true;

  isConnected = signal(false);
  connectionError = signal<string | null>(null);

  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN || this.ws?.readyState === WebSocket.CONNECTING) return;
    this.shouldReconnect = true;
    this.connectionError.set(null);

    if (!this.auth.getAccessToken()) {
      this.connectionError.set('No access token');
      return;
    }

    this.http.post<WsTicket>('/api/messages/ws-ticket', {}).pipe(take(1)).subscribe({
      next: (res) => this.openSocket(res.ticket),
      error: (err) => {
        this.connectionError.set(err.status === 401 ? 'Unauthorized' : 'Failed to get ws ticket');
        this.scheduleReconnect();
      }
    });
  }

  private openSocket(ticket: string): void {
    const url = `${environment.wsUrl}?ticket=${encodeURIComponent(ticket)}`;
    this.ws = new WebSocket(url);

    this.ws.onopen = () => {
      this.zone.run(() => {
        this.isConnected.set(true);
        this.connectionError.set(null);
        this.reconnectAttempts = 0;
      });
    };

    this.ws.onmessage = (event) => {
      this.zone.run(() => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'new_message') {
            this.newMessageSubject.next(data);
          } else if (data.type === 'typing') {
            this.typingSubject.next(data);
          } else if (data.type === 'slot_updated') {
            this.slotSubject.next(data);
          }
        } catch { /* ignore */ }
      });
    };

    this.ws.onclose = () => {
      this.zone.run(() => this.isConnected.set(false));
      if (this.shouldReconnect) this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      this.zone.run(() => this.connectionError.set('WebSocket error'));
    };
  }

  private scheduleReconnect(): void {
    if (!this.shouldReconnect) return;
    if (this.reconnectAttempts >= this.maxReconnectAttempts) return;
    this.reconnectAttempts++;
    const delay = Math.min(2000 * this.reconnectAttempts, 30000);
    setTimeout(() => this.connect(), delay);
  }

  onNewMessage(): Observable<WsNewMessage> {
    return this.newMessageSubject.asObservable();
  }

  onTyping(): Observable<WsTyping> {
    return this.typingSubject.asObservable();
  }

  disconnect(): void {
    this.shouldReconnect = false;
    this.ws?.close();
    this.ws = null;
    this.isConnected.set(false);
  }
  send(data: any): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  private slotSubject = new Subject<WsSlotUpdated>();

  onSlotUpdated(): Observable<WsSlotUpdated> {
    return this.slotSubject.asObservable();
  }

}
