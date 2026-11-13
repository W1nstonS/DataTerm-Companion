import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { SitesService } from '../../../core/api/sites.service';
import { AuthService } from '../../../core/auth/auth.service';
import { MiniSiteListItem } from '../../../core/models/user.models';

@Component({
  selector: 'app-sites-browser',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './sites-browser.component.html',
  styleUrl: './sites-browser.component.css'
})
export class SitesBrowserComponent implements OnInit {
  private sitesService = inject(SitesService);
  private auth = inject(AuthService);
  private router = inject(Router);

  bookmarks = signal<MiniSiteListItem[]>([]);
  address = '';
  isLoading = signal(true);
  errorMessage = signal('');

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe(() => this.load());
  }

  private load(): void {
    this.isLoading.set(true);
    this.sitesService.list().subscribe({
      next: (list) => {
        // 5 случайных закладок
        const shuffled = [...list].sort(() => Math.random() - 0.5);
        this.bookmarks.set(shuffled.slice(0, 5));
        this.isLoading.set(false);
      },
      error: () => {
        this.isLoading.set(false);
        this.errorMessage.set('Failed to load sites');
      }
    });
  }

  go(): void {
    const slug = this.address.trim().replace(/^https?:\/\//, '').replace(/\/$/, '');
    if (!slug) return;
    this.router.navigate(['/sites', slug]);
  }
}
