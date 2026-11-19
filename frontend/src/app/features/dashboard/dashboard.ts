import { Component, inject, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { AuthService } from '../../core/auth/auth.service';

interface AppTile {
  labelKey: string;
  descKey: string;
  icon: string;
  route: string;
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
  private translate = inject(TranslateService);

  currentUser = this.auth.currentUser;

  apps: AppTile[] = [
    { labelKey: 'DASHBOARD.APPS.USERS',    descKey: 'DASHBOARD.APPS.USERS_DESC',    icon: '👤', route: '/users' },
    { labelKey: 'DASHBOARD.APPS.MESSAGES', descKey: 'DASHBOARD.APPS.MESSAGES_DESC', icon: '✉',  route: '/messages' },
    { labelKey: 'DASHBOARD.APPS.SITES',    descKey: 'DASHBOARD.APPS.SITES_DESC',    icon: '🌐', route: '/sites' },
    { labelKey: 'DASHBOARD.APPS.FILES',    descKey: 'DASHBOARD.APPS.FILES_DESC',    icon: '🔒', route: '/files' },
    // { labelKey: 'DASHBOARD.APPS.PROFILE',  descKey: 'DASHBOARD.APPS.PROFILE_DESC',  icon: '⚙',  route: '/me' }
  ];

  ngOnInit(): void {
    if (!this.currentUser()) {
      this.auth.loadCurrentUser().subscribe({ error: () => {} });
    }
  }

  switchLang(lang: string): void {
    this.translate.use(lang);
    localStorage.setItem('lang', lang);
  }

  logout(): void {
    this.auth.logout();
  }
}
