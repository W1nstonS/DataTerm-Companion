import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { NotificationService } from '../../core/notifications/notification.service';
import { AppNotification } from '../../core/models/user.models';

@Component({
  selector: 'app-notification-toast',
  standalone: true,
  imports: [CommonModule, TranslatePipe],
  templateUrl: './notification-toast.component.html',
  styleUrl: './notification-toast.component.css'
})
export class NotificationToastComponent {
  private notificationsService = inject(NotificationService);
  private router = inject(Router);

  notifications = this.notificationsService.notifications;

  open(n: AppNotification): void {
    if (n.kind === 'slot') {
      this.notificationsService.requestOpenSlot();
      this.router.navigate(['/']);
    } else if (n.route) {
      this.router.navigate([n.route], { queryParams: n.queryParams });
    }
    this.notificationsService.dismiss(n.id);
  }

  close(id: string, event: Event): void {
    event.stopPropagation();
    this.notificationsService.dismiss(id);
  }
}
