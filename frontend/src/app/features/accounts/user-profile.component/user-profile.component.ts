import { Component, inject, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { forkJoin, of } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { UsersService } from '../../../core/api/users';
import { CharacterProfileRead, SkillInput, StatInput } from '../../../core/models/user.models';

@Component({
  selector: 'app-user-profile',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './user-profile.component.html',
  styleUrl: './user-profile.component.css'
})
export class UserProfileComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private usersService = inject(UsersService);

  userId!: number;
  profile = signal<CharacterProfileRead | null>(null);
  isLoading = signal(true);
  isSaving = signal(false);
  errorMessage = signal('');

  displayName = '';
  address = '';

  skillsView: { skill_id: number; display_name: string; level: number }[] = [];
  statsView: { stat_id: number; display_name: string; value: number }[] = [];

  ngOnInit(): void {
    const idParam = this.route.snapshot.paramMap.get('id');
    this.userId = idParam ? Number(idParam) : NaN;
    if (isNaN(this.userId)) {
      this.errorMessage.set('Invalid user id');
      this.isLoading.set(false);
      return;
    }

    this.usersService.getProfile(this.userId).subscribe({
      next: (p) => {
        this.profile.set(p);
        this.displayName = p.display_name ?? '';
        this.address = p.address ?? '';
        this.skillsView = p.skills.map(s => ({ skill_id: s.skill_id, display_name: s.display_name, level: s.level }));
        this.statsView = p.stats.map(s => ({ stat_id: s.stat_id, display_name: s.display_name, value: s.value }));
        this.isLoading.set(false);
      },
      error: (err) => {
        if (err.status === 404) {
          this.loadReferences();
        } else {
          this.isLoading.set(false);
          this.errorMessage.set('Failed to load profile');
        }
      }
    });
  }

  private loadReferences(): void {
    forkJoin({
      skills: this.usersService.listSkills().pipe(catchError(() => of([]))),
      stats: this.usersService.listStats().pipe(catchError(() => of([])))
    }).subscribe(({ skills, stats }) => {
      this.skillsView = (skills as any[]).map((s: any) => ({
        skill_id: s.id ?? s.skill_id,
        display_name: s.display_name ?? s.name,
        level: 0
      }));
      this.statsView = (stats as any[]).map((s: any) => ({
        stat_id: s.id ?? s.stat_id,
        display_name: s.display_name ?? s.name,
        value: 1
      }));
      this.profile.set({ display_name: null, address: null, skills: [], stats: [] });
      this.isLoading.set(false);
    });
  }

  save(): void {
    this.isSaving.set(true);
    this.errorMessage.set('');

    const payload = {
      display_name: this.displayName || null,
      address: this.address || null,
      skills: this.skillsView.map(s => ({ skill_id: s.skill_id, level: s.level })),
      stats: this.statsView.map(s => ({ stat_id: s.stat_id, value: s.value }))
    };

    this.usersService.updateProfile(this.userId, payload).subscribe({
      next: (updated) => {
        this.profile.set(updated);
        this.isSaving.set(false);
        this.router.navigate(['/users', this.userId]);
      },
      error: (err) => {
        this.isSaving.set(false);
        this.errorMessage.set(err.error?.detail || 'Failed to save profile');
      }
    });
  }
}
