import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-bbs-loader',
  standalone: true,
  template: `
    <div class="w-full">
      <div class="mb-1 text-sm">{{ label }}</div>
      <div class="bbs-marquee border border-[var(--bbs-fg-dim)] bg-black px-2 py-1">
        <span>
          ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
        </span>
      </div>
    </div>
  `,
  styles: []
})
export class BbsLoaderComponent {
  @Input() label = 'LOADING';
}
