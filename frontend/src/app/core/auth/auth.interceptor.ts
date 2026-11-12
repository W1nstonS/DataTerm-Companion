import { HttpInterceptorFn, HttpErrorResponse, HttpEvent, HttpHandlerFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError, filter, take, Observable } from 'rxjs';
import { AuthService } from './auth.service';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const token = auth.getAccessToken();

  const isAuthUrl = req.url.includes('api/accounts/login')
    || req.url.includes('api/accounts/refresh')
    || req.url.includes('api/accounts/logout');

  let authReq = req;
  if (token && !isAuthUrl) {
    authReq = req.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  }

  return next(authReq).pipe(
    catchError((error: HttpErrorResponse) => {
      if (error.status === 401 && !isAuthUrl) {
        return handle401Error(authReq, next, auth);
      }
      return throwError(() => error);
    })
  );
};

function handle401Error(
  req: HttpRequest<unknown>,
  next: HttpHandlerFn,
  auth: AuthService
): Observable<HttpEvent<unknown>> {
  if (!auth.isRefreshingNow) {
    auth.setRefreshing(true);
    auth.getRefreshSubject().next(null);

    return auth.refreshToken().pipe(
      switchMap(() => {
        auth.setRefreshing(false);
        const newToken = auth.getAccessToken();
        auth.getRefreshSubject().next(newToken);
        return next(req.clone({ setHeaders: { Authorization: `Bearer ${newToken}` } }));
      }),
      catchError(err => {
        auth.setRefreshing(false);
        return throwError(() => err);
      })
    );
  } else {
    return auth.getRefreshSubject().pipe(
      filter((token): token is string => token !== null),
      take(1),
      switchMap(token => next(req.clone({ setHeaders: { Authorization: `Bearer ${token}` } })))
    );
  }
}