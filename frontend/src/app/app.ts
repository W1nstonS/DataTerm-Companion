import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { NotificationToastComponent } from './shared/notification-toast/notification-toast.component';
import { SlotPanelComponent } from './shared/slot-panel/slot-panel.component';
import { NotificationWatcherService } from './core/notifications/notification-watcher.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, NotificationToastComponent, SlotPanelComponent],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App implements OnInit, OnDestroy {
  private watcher = inject(NotificationWatcherService);

  isGlitching = signal(false);
  private timerId: any;

  ngOnInit(): void {
    // Первый импульс через 1.5 сек, чтобы сразу проверить работу
    this.timerId = setTimeout(() => this.triggerGlitchBurst(), 1500);
    this.watcher.start();
  }

  private scheduleNextGlitch() {
    const delay = Math.random() * 10000 + 4000;
    this.timerId = setTimeout(() => this.triggerGlitchBurst(), delay);
  }

  private triggerGlitchBurst() {
    const turbulence = document.getElementById('glitch-turbulence');
    const displacement = document.getElementById('glitch-displacement');
    if (!turbulence || !displacement) return;

    this.isGlitching.set(true);
    let frame = 0;
    const totalFrames = 6;

    const interval = setInterval(() => {
      const randomSeed = Math.floor(Math.random() * 100);
      const randomScale = (Math.random() > 0.5 ? 1 : -1) * (Math.random() * 45 + 15);

      turbulence.setAttribute('seed', randomSeed.toString());
      displacement.setAttribute('scale', randomScale.toString());

      frame++;
      if (frame >= totalFrames) {
        clearInterval(interval);
        this.isGlitching.set(false);
        displacement.setAttribute('scale', '0');
        this.scheduleNextGlitch();
      }
    }, 55);
  }

  ngOnDestroy() {
    clearTimeout(this.timerId);
  }
}
