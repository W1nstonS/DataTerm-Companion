import { Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { Observable, tap, catchError, throwError, BehaviorSubject, of } from 'rxjs';
import { LoginRequest, TokenPair, UserRead } from '../models/auth.models';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);

  private readonly ACCESS_KEY = 'access_token';
  private readonly REFRESH_KEY = 'refresh_token';

  currentUser = signal<UserRead | null>(null);

  private isRefreshing = false;
  private refreshTokenSubject = new BehaviorSubject<string | null>(null);

  login(payload: LoginRequest): Observable<TokenPair> {
    return this.http.post<TokenPair>('api/accounts/login', payload).pipe(
      tap(res => this.setTokens(res)),
      catchError(err => throwError(() => err))
    );
  }

  refreshToken(): Observable<TokenPair> {
    const refresh = this.getRefreshToken();
    if (!refresh) {
      this.logout();
      return throwError(() => new Error('No refresh token'));
    }
    return this.http.post<TokenPair>('api/accounts/refresh', { refresh_token: refresh }).pipe(
      tap(res => this.setTokens(res)),
      catchError(err => {
        this.logout();
        return throwError(() => err);
      })
    );
  }

  loadCurrentUser(): Observable<UserRead | null> {
    if (!this.getAccessToken()) return of(null);
    return this.http.get<UserRead>('api/accounts/me').pipe(
      tap(user => this.currentUser.set(user))
    );
  }

  logout(): void {
    const refresh = this.getRefreshToken();
    if (refresh) {
      this.http.post('api/accounts/logout', { refresh_token: refresh }).subscribe({ error: () => {} });
    }
    localStorage.removeItem(this.ACCESS_KEY);
    localStorage.removeItem(this.REFRESH_KEY);
    this.currentUser.set(null);
    this.router.navigate(['/login']);
  }

  getAccessToken(): string | null { return localStorage.getItem(this.ACCESS_KEY); }
  getRefreshToken(): string | null { return localStorage.getItem(this.REFRESH_KEY); }

  private setTokens(res: TokenPair): void {
    localStorage.setItem(this.ACCESS_KEY, res.access_token);
    localStorage.setItem(this.REFRESH_KEY, res.refresh_token);
  }

  get isRefreshingNow(): boolean { return this.isRefreshing; }
  setRefreshing(val: boolean): void { this.isRefreshing = val; }
  getRefreshSubject(): BehaviorSubject<string | null> { return this.refreshTokenSubject; }
  ensureUserLoaded(): Observable<UserRead | null> {
  const existing = this.currentUser();
  if (existing) return of(existing);
  if (!this.getAccessToken()) return of(null);
  return this.loadCurrentUser();
}
}
