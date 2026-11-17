import { Injectable, signal } from '@angular/core';
import { AppNotification } from '../models/user.models';

@Injectable({ providedIn: 'root' })
export class NotificationService {
  notifications = signal<AppNotification[]>([]);
  openSlotRequest = signal(0);
  activeConversationId = signal<number | null>(null);

  push(n: Omit<AppNotification, 'id' | 'createdAt'>): void {
    const item: AppNotification = {
      ...n,
      id: (crypto as any).randomUUID?.() ?? String(Date.now() + Math.random()),
      createdAt: Date.now()
    };
    this.notifications.update(list => [item, ...list].slice(0, 20));
  }

  dismiss(id: string): void {
    this.notifications.update(list => list.filter(n => n.id !== id));
  }

  clear(): void {
    this.notifications.set([]);
  }

  requestOpenSlot(): void {
    this.openSlotRequest.update(v => v + 1);
  }
}
