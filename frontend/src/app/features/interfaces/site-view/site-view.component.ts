import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import { SitesService } from '../../../core/api/sites.service';
import { AuthService } from '../../../core/auth/auth.service';
import { MiniSiteRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-site-view',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './site-view.component.html',
  styleUrl: './site-view.component.css'
})
export class SiteViewComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private sitesService = inject(SitesService);
  private auth = inject(AuthService);

  site = signal<MiniSiteRead | null>(null);
  html = signal<string>('');
  isLoading = signal(true);
  errorMessage = signal('');

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    const slug = this.route.snapshot.paramMap.get('slug');
    if (!slug) { this.errorMessage.set('Invalid site'); this.isLoading.set(false); return; }

    this.auth.ensureUserLoaded().subscribe(() => {
      this.sitesService.get(slug).subscribe({
        next: (s) => {
          this.site.set(s);
          const raw = marked.parse(s.content_md ?? '', { async: false }) as string;
          this.html.set(DOMPurify.sanitize(raw));
          this.isLoading.set(false);
        },
        error: (err) => {
          this.isLoading.set(false);
          this.errorMessage.set(err.status === 404 ? 'Site not found' : 'Failed to load site');
        }
      });
    });
  }

  deleteSite(): void {
    const s = this.site();
    if (!s) return;
    if (!confirm(`Delete ${s.title}?`)) return;
    this.sitesService.delete(s.slug).subscribe({
      next: () => this.router.navigate(['/sites']),
      error: () => this.errorMessage.set('Failed to delete')
    });
  }
}
