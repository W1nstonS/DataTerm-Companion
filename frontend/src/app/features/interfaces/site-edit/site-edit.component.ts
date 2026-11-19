import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { SitesService } from '../../../core/api/sites.service';
import { MiniSiteRead } from '../../../core/models/user.models';

@Component({
  selector: 'app-site-edit',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, TranslatePipe],
  templateUrl: './site-edit.component.html',
  styleUrl: './site-edit.component.css'
})
export class SiteEditComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private sitesService = inject(SitesService);
  private translate = inject(TranslateService);

  isEdit = signal(false);
  slug: string | null = null;
  address = '';
  title = '';
  contentMd = '';

  isLoading = signal(false);
  isSaving = signal(false);
  errorMessage = signal('');

  ngOnInit(): void {
    const slug = this.route.snapshot.paramMap.get('slug');
    if (slug) {
      this.isEdit.set(true);
      this.slug = slug;
      this.isLoading.set(true);
      this.sitesService.get(slug).subscribe({
        next: (s: MiniSiteRead) => {
          this.address = s.address;
          this.title = s.title;
          this.contentMd = s.content_md;
          this.isLoading.set(false);
        },
        error: () => {
          this.isLoading.set(false);
          this.errorMessage.set('SITES.FAILED_TO_LOAD');
        }
      });
    }
  }

  save(): void {
    if (!this.address.trim() || !this.title.trim()) {
      this.errorMessage.set('SITES.ADDRESS_AND_TITLE_REQUIRED');
      return;
    }
    this.isSaving.set(true);
    this.errorMessage.set('');

    if (this.isEdit() && this.slug) {
      this.sitesService.update(this.slug, {
        address: this.address,
        title: this.title,
        content_md: this.contentMd
      }).subscribe({
        next: (s) => this.router.navigate(['/sites', s.slug]),
        error: () => { this.isSaving.set(false); this.errorMessage.set('SITES.FAILED_TO_SAVE'); }
      });
    } else {
      this.sitesService.create({
        address: this.address,
        title: this.title,
        content_md: this.contentMd
      }).subscribe({
        next: (s) => this.router.navigate(['/sites', s.slug]),
        error: () => { this.isSaving.set(false); this.errorMessage.set('SITES.FAILED_TO_CREATE'); }
      });
    }
  }
}
