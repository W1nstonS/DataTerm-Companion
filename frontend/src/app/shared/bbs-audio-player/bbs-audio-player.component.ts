import { Component, Input, ElementRef, ViewChild, signal, OnDestroy, AfterViewInit } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-bbs-audio-player',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './bbs-audio-player.component.html',
  styleUrl: './bbs-audio-player.component.css'
})
export class BbsAudioPlayerComponent implements AfterViewInit, OnDestroy {
  @Input() src!: string;
  @Input() transcript: string | null = null;

  @ViewChild('audio') audioRef?: ElementRef<HTMLAudioElement>;

  isPlaying = signal(false);
  currentTime = signal(0);
  duration = signal(0);
  showTranscript = signal(false);

  private rafId: number | null = null;

  ngAfterViewInit(): void {
    const a = this.audioRef?.nativeElement;
    if (!a) return;
    a.addEventListener('loadedmetadata', () => this.duration.set(a.duration || 0));
    this.tick();
  }

  private tick = (): void => {
    const a = this.audioRef?.nativeElement;
    if (a) {
      this.currentTime.set(a.currentTime);
      if (a.duration && !this.duration()) this.duration.set(a.duration);
    }
    this.rafId = requestAnimationFrame(this.tick);
  };

  togglePlay(): void {
    const a = this.audioRef?.nativeElement;
    if (!a) return;
    if (a.paused) { a.play(); this.isPlaying.set(true); }
    else { a.pause(); this.isPlaying.set(false); }
  }

  seek(event: Event): void {
    const a = this.audioRef?.nativeElement;
    const value = Number((event.target as HTMLInputElement).value);
    if (a) a.currentTime = value;
    this.currentTime.set(value);
  }

  fmt(sec: number): string {
    if (!sec || isNaN(sec)) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  }

  toggleTranscript(): void {
    this.showTranscript.update(v => !v);
  }

  ngOnDestroy(): void {
    this.audioRef?.nativeElement.pause();
    if (this.rafId) cancelAnimationFrame(this.rafId);
  }
}
