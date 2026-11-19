import { Component, inject, OnInit, OnDestroy, signal, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router, NavigationEnd } from '@angular/router';
import { Subscription, interval } from 'rxjs';
import { filter } from 'rxjs/operators';
import { InterfacesService } from '../../core/api/interfaces.service';
import { AuthService } from '../../core/auth/auth.service';
import { WebsocketService } from '../../core/ws/websocket.service';
import { NotificationService } from '../../core/notifications/notification.service';

@Component({
  selector: 'app-slot-panel',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './slot-panel.component.html',
  styleUrl: './slot-panel.component.css'
})
export class SlotPanelComponent implements OnInit, OnDestroy {
  private interfaces = inject(InterfacesService);
  private auth = inject(AuthService);
  private ws = inject(WebsocketService);
  private notifications = inject(NotificationService);
  private router = inject(Router);

  isOpen = signal(false);
  payload = signal<Record<string, any> | null>(null);
  isLoading = signal(false);
  errorMessage = signal('');
  visible = signal(false);

  private subs = new Subscription();

  private openRequestEffect = effect(() => {
    const req = this.notifications.openSlotRequest();
    if (req > 0) {
      this.isOpen.set(true);
      this.load();
    }
  });

  ngOnInit(): void {
    this.updateVisibility();
    this.subs.add(
      this.router.events.pipe(filter(e => e instanceof NavigationEnd))
        .subscribe(() => this.updateVisibility())
    );

    this.subs.add(
      this.ws.onSlotUpdated().subscribe(ev => {
        const myId = this.auth.currentUser()?.id;
        if (ev.user_id === myId) {
          this.payload.set(this.normalizePayload(ev.payload));
          this.notifications.push({
            kind: 'slot',
            title: 'NOTIFICATIONS.SLOT_UPDATED',
            body: 'NOTIFICATIONS.SLOT_UPDATED_BODY'
          });
          if (!this.isOpen()) this.isOpen.set(true);
        }
      })
    );

    this.subs.add(
      interval(10000).subscribe(() => {
        if (this.visible() && !this.isOpen()) this.loadSilent();
      })
    );
  }

  private updateVisibility(): void {
    const hasToken = !!this.auth.getAccessToken();
    const onLogin = this.router.url.startsWith('/login');
    this.visible.set(hasToken && !onLogin);
    if (!this.visible()) this.isOpen.set(false);
  }

  toggle(): void {
    if (!this.visible()) return;
    this.isOpen.update(v => !v);
    if (this.isOpen()) this.load();
  }

  load(): void {
    if (!this.visible()) return;
    this.isLoading.set(true);
    this.errorMessage.set('');
    this.interfaces.getMySlot().subscribe({
      next: (res) => {
        this.payload.set(this.normalizePayload(res.payload));
        this.isLoading.set(false);
      },
      error: (err: any) => {
        this.isLoading.set(false);
        this.errorMessage.set(err.status === 404 ? 'NO SLOT' : 'FAILED TO LOAD SLOT');
      }
    });
  }

  private loadSilent(): void {
    this.interfaces.getMySlot().subscribe({
      next: (res) => {
        const next = this.normalizePayload(res.payload);
        const prev = JSON.stringify(this.payload() ?? {});
        const nextStr = JSON.stringify(next ?? {});
        if (prev !== nextStr) {
          this.payload.set(next);
          this.notifications.push({
            kind: 'slot',
            title: 'NOTIFICATIONS.SLOT_UPDATED',
            body: 'NOTIFICATIONS.SLOT_UPDATED_BODY'
          });
        }
      },
      error: () => {}
    });
  }

  private normalizePayload(p: any): Record<string, any> | null {
    if (p == null) return null;
    if (typeof p === 'string') {
      try { return JSON.parse(p); } catch { return {}; }
    }
    return p as Record<string, any>;
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
    this.openRequestEffect.destroy();
  }
}
