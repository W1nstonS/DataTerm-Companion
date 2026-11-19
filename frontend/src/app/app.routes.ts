import { Routes } from '@angular/router';
import { authGuard } from './core/auth/auth.guard';
import { gmGuard } from './core/auth/gm.guard';

export const routes: Routes = [
  { path: 'login', loadComponent: () => import('./features/accounts/login/login.component').then(m => m.LoginComponent) },
  { path: '', canActivate: [authGuard], loadComponent: () => import('./features/dashboard/dashboard').then(m => m.DashboardComponent) },
  { path: 'users/create', canActivate: [authGuard, gmGuard], loadComponent: () => import('./features/accounts/user-create/user-create').then(m => m.UserCreateComponent) },
  { path: 'users/:id/profile', canActivate: [authGuard], loadComponent: () => import('./features/accounts/user-profile.component/user-profile.component').then(m => m.UserProfileComponent) },
  { path: 'users/:id/dossier', canActivate: [authGuard], loadComponent: () => import('./features/accounts/user-dossier.component/user-dossier.component').then(m => m.UserDossierComponent) },
  { path: 'users/:id', canActivate: [authGuard], loadComponent: () => import('./features/accounts/user-detail.component/user-detail.component').then(m => m.UserDetailComponent) },
  { path: 'users', canActivate: [authGuard], loadComponent: () => import('./features/accounts/user-list/user-list').then(m => m.UserListComponent) },
  { path: 'me', canActivate: [authGuard], loadComponent: () => import('./features/accounts/my-profile/my-profile.component').then(m => m.MyProfileComponent) },
  { path: 'messages', canActivate: [authGuard], loadComponent: () => import('./features/messages/messages-page/messages-page.component').then(m => m.MessagesPageComponent) },
  { path: 'messages/:id', canActivate: [authGuard], loadComponent: () => import('./features/messages/conversation-detail/conversation-detail.component').then(m => m.ConversationDetailComponent) },
  { path: 'voice-reference', canActivate: [authGuard], loadComponent: () => import('./features/accounts/voice-reference/voice-reference.component').then(m => m.VoiceReferenceComponent) },
  { path: 'files', canActivate: [authGuard], loadComponent: () => import('./features/interfaces/files/files.component').then(m => m.FilesComponent) },
  { path: 'sites', canActivate: [authGuard], loadComponent: () => import('./features/interfaces/sites-browser/sites-browser.component').then(m => m.SitesBrowserComponent) },
  { path: 'sites/new', canActivate: [authGuard, gmGuard], loadComponent: () => import('./features/interfaces/site-edit/site-edit.component').then(m => m.SiteEditComponent) },
  { path: 'sites/:slug/edit', canActivate: [authGuard, gmGuard], loadComponent: () => import('./features/interfaces/site-edit/site-edit.component').then(m => m.SiteEditComponent) },
  { path: 'sites/:slug', canActivate: [authGuard], loadComponent: () => import('./features/interfaces/site-view/site-view.component').then(m => m.SiteViewComponent) },
  { path: '**', redirectTo: '' }
];
