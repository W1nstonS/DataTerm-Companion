import {
  Component, inject, OnInit, OnDestroy, signal,
  ViewChild, ElementRef, AfterViewChecked, AfterViewInit, HostListener
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import { SitesService } from '../../../core/api/sites.service';
import { AuthService } from '../../../core/auth/auth.service';
import { MiniSiteListItem, MiniSiteRead } from '../../../core/models/user.models';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

@Component({
  selector: 'app-sites-browser',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, TranslatePipe],
  templateUrl: './sites-browser.component.html',
  styleUrl: './sites-browser.component.css'
})
export class SitesBrowserComponent implements OnInit, OnDestroy, AfterViewChecked, AfterViewInit {
  private sitesService = inject(SitesService);
  private auth = inject(AuthService);
  private translate = inject(TranslateService)

  @ViewChild('siteContent') private siteContent?: ElementRef<HTMLDivElement>;

  bookmarks = signal<MiniSiteListItem[]>([]);
  address = '';
  currentSite = signal<MiniSiteRead | null>(null);
  isLoading = signal(true);
  isReloading = signal(false);
  errorMessage = signal('');

  history: string[] = [];
  historyIndex = -1;

  // Построчная загрузка
  rawLines: string[] = [];
  visibleLines = signal<string[]>([]);
  renderedHtml = signal<string>('');
  isTyping = signal(false);
  private lineTimer: ReturnType<typeof setTimeout> | null = null;

  private needsFit = false;
  private fitScheduled = false;
  private observer: MutationObserver | null = null;

  isGameMaster = () => this.auth.currentUser()?.role === 'game_master';

  ngOnInit(): void {
    this.auth.ensureUserLoaded().subscribe(() => this.loadBookmarks());
  }

  ngAfterViewInit(): void {
    this.attachObserver();
  }

  private attachObserver(): void {
    const root = this.siteContent?.nativeElement;
    if (!root) {
      setTimeout(() => this.attachObserver(), 100);
      return;
    }
    if (this.observer) this.observer.disconnect();
    this.observer = new MutationObserver(() => {
      this.scheduleFit();
    });
    this.observer.observe(root, { childList: true, subtree: true, characterData: true });
    this.scheduleFit();
  }

  ngAfterViewChecked(): void {
    if (this.needsFit && this.siteContent) {
      this.needsFit = false;
      this.scheduleFit();
    }
  }

  @HostListener('window:resize')
  onResize(): void {
    this.scheduleFit();
  }

  private scheduleFit(): void {
    if (this.fitScheduled) return;
    this.fitScheduled = true;
    const fontsReady = (document as any).fonts?.ready ?? Promise.resolve();
    fontsReady.then(() => {
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          this.fitScheduled = false;
          this.fitPreBlocks();
        });
      });
    });
  }

  private fitPreBlocks(): void {
    const root = this.siteContent?.nativeElement;
    if (!root) return;
    const pres = root.querySelectorAll('pre');
    pres.forEach((pre) => {
      const el = pre as HTMLElement;
      const code = el.querySelector('code') as HTMLElement | null;

      el.style.removeProperty('font-size');
      if (code) code.style.removeProperty('font-size');

      const containerWidth = el.clientWidth;
      const contentWidth = el.scrollWidth;
      if (contentWidth > containerWidth && containerWidth > 0) {
        const base = parseFloat(getComputedStyle(el).fontSize) || 14;
        const ratio = containerWidth / contentWidth;
        const newSize = Math.max(base * ratio * 0.98, 6);
        el.style.setProperty('font-size', `${newSize}px`, 'important');
        if (code) code.style.setProperty('font-size', `${newSize}px`, 'important');
      }
    });
  }

  private loadBookmarks(): void {
    this.isLoading.set(true);
    this.sitesService.list().subscribe({
      next: (list) => {
        const shuffled = [...list].sort(() => Math.random() - 0.5);
        this.bookmarks.set(shuffled.slice(0, 5));
        this.isLoading.set(false);
      },
      error: () => {
        this.isLoading.set(false);
        this.errorMessage.set('SITES.FAILED_TO_LOAD');
      }
    });
  }

  navigate(slug: string): void {
    const clean = slug.trim().replace(/^https?:\/\//, '').replace(/\/$/, '');
    if (!clean) return;

    this.address = clean;
    this.errorMessage.set('');
    this.isReloading.set(false);
    this.stopLineTimer();
    this.visibleLines.set([]);
    this.renderedHtml.set('');
    this.isTyping.set(false);
    this.needsFit = false;

    this.sitesService.get(clean).subscribe({
      next: (s) => {
        this.currentSite.set(s);
        this.startTyping(s.content_md ?? '');

        this.history = this.history.slice(0, this.historyIndex + 1);
        this.history.push(clean);
        this.historyIndex = this.history.length - 1;
      },
      error: (err: any) => {
        this.errorMessage.set(err.status === 404 ? 'SITES.SITE_NOT_FOUND' : 'FAILED TO LOAD');
        this.currentSite.set(null);
        this.visibleLines.set([]);
        this.renderedHtml.set('');
        this.rawLines = [];
        this.isTyping.set(false);
      }
    });
  }

  private startTyping(markdown: string): void {
    this.rawLines = markdown.split('\n');
    this.visibleLines.set([]);
    this.renderedHtml.set('');
    this.isTyping.set(true);
    this.needsFit = true;

    const total = this.rawLines.length;
    const lengthFactor = Math.min(1 + total / 200, 3);

    let i = 0;

    const step = () => {
      if (i >= total) {
        this.finishTyping(markdown);
        return;
      }
      const chunk = Math.min(1 + Math.floor(Math.random() * 5), total - i);
      const next = this.rawLines.slice(i, i + chunk);
      this.visibleLines.update(arr => [...arr, ...next]);
      i += chunk;
      this.needsFit = true;

      const baseDelay = 120 + Math.random() * 230;
      const delay = baseDelay * lengthFactor;
      this.lineTimer = setTimeout(step, delay);
    };

    step();
  }

  private finishTyping(markdown: string): void {
    this.lineTimer = null;
    const raw = marked.parse(markdown, { async: false }) as string;
    this.renderedHtml.set(DOMPurify.sanitize(raw));
    this.isTyping.set(false);
    this.needsFit = true;
  }

  private stopLineTimer(): void {
    if (this.lineTimer) {
      clearTimeout(this.lineTimer);
      this.lineTimer = null;
    }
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
    if (!this.address) return;
    this.isReloading.set(true);
    this.stopLineTimer();
    this.visibleLines.set([]);
    this.renderedHtml.set('');
    this.rawLines = [];
    this.isTyping.set(false);
    this.needsFit = false;
    this.navigate(this.address);
    setTimeout(() => this.isReloading.set(false), 600);
  }

  goHome(): void {
    this.stopLineTimer();
    this.currentSite.set(null);
    this.visibleLines.set([]);
    this.renderedHtml.set('');
    this.rawLines = [];
    this.isTyping.set(false);
    this.needsFit = false;
    this.address = '';
    this.errorMessage.set('');
  }

 deleteSite(): void {
    const s = this.currentSite();
    if (!s) return;
    const msg = this.translate.instant('SITES.CONFIRM_DELETE', { title: s.title });
    if (!confirm(msg)) return;
    this.sitesService.delete(s.slug).subscribe({
      next: () => { this.goHome(); this.loadBookmarks(); },
      error: () => this.errorMessage.set('SITES.FAILED_TO_DELETE')
    });
  }

  ngOnDestroy(): void {
    this.stopLineTimer();
    if (this.observer) this.observer.disconnect();
  }
}
