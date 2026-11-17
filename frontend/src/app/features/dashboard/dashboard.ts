import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { AuthService } from '../../core/auth/auth.service';

interface AppTile {
  label: string;
  icon: string;
  route: string;
  description: string;
}

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink, TranslatePipe],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.css'
})
export class DashboardComponent implements OnInit {
  private auth = inject(AuthService);

  currentUser = this.auth.currentUser;

  apps: AppTile[] = [
    { label: 'USERS',    icon: '👤', route: '/users',           description: 'Accounts & roles' },
    { label: 'MESSAGES', icon: '✉',  route: '/messages',        description: 'Private messages' },
    { label: 'SITES',    icon: '🌐', route: '/sites',           description: 'Mini-web browser' },
    { label: 'FILES',    icon: '🔒', route: '/files',           description: 'Encrypt & decrypt' },
    { label: 'VOICE',    icon: '🎙', route: '/voice-reference', description: 'Voice references' }
  ];

  ngOnInit(): void {
    if (!this.currentUser()) {
      this.auth.loadCurrentUser().subscribe({ error: () => {} });
    }
  }

  switchLang(lang: string): void {
    // у вас уже есть TranslateService — оставьте вызов, если он нужен
  }

  logout(): void {
    this.auth.logout();
  }
}
