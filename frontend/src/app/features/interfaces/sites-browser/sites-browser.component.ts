import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import { SitesService } from '../../../core/api/sites.service';
import { AuthService } from '../../../core/auth/auth.service';
import { MiniSiteListItem, MiniSiteRead } from '../../../core/models/user.models';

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
  currentSite = signal<MiniSiteRead | null>(null);
  currentHtml = signal<string>('');
  isLoading = signal(true);
  errorMessage = signal('');

  history: string[] = [];
  historyIndex = -1;

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe(() => this.loadBookmarks());
  }

  private loadBookmarks(): void {
    this.isLoading.set(true);
    this.sitesService.list().subscribe({
      next: (list) => {
        const shuffled = [...list].sort(() => Math.random() - 0.5);
        this.bookmarks.set(shuffled.slice(0, 5));
        this.isLoading.set(false);
      },
      error: () => { this.isLoading.set(false); this.errorMessage.set('Failed to load sites'); }
    });
  }

  navigate(slug: string): void {
    const clean = slug.trim().replace(/^https?:\/\//, '').replace(/\/$/, '');
    if (!clean) return;
    this.address = clean;
    this.errorMessage.set('');
    this.sitesService.get(clean).subscribe({
      next: (s) => {
        this.currentSite.set(s);
        const raw = marked.parse(s.content_md ?? '', { async: false }) as string;
        this.currentHtml.set(DOMPurify.sanitize(raw));
        // история
        this.history = this.history.slice(0, this.historyIndex + 1);
        this.history.push(clean);
        this.historyIndex = this.history.length - 1;
      },
      error: (err) => {
        this.errorMessage.set(err.status === 404 ? 'SITE NOT FOUND' : 'FAILED TO LOAD');
        this.currentSite.set(null);
        this.currentHtml.set('');
      }
    });
  }

  go(): void { this.navigate(this.address); }

  back(): void {
    if (this.historyIndex > 0) {
      this.historyIndex--;
      this.navigate(this.history[this.historyIndex]);
    }
  }

  forward(): void {
    if (this.historyIndex < this.history.length - 1) {
      this.historyIndex++;
      this.navigate(this.history[this.historyIndex]);
    }
  }

  reload(): void {
    if (this.address) this.navigate(this.address);
  }

  goHome(): void {
    this.currentSite.set(null);
    this.currentHtml.set('');
    this.address = '';
    this.errorMessage.set('');
  }

  deleteSite(): void {
    const s = this.currentSite();
    if (!s) return;
    if (!confirm(`Delete ${s.title}?`)) return;
    this.sitesService.delete(s.slug).subscribe({
      next: () => { this.goHome(); this.loadBookmarks(); },
      error: () => this.errorMessage.set('FAILED TO DELETE')
    });
  }
}
