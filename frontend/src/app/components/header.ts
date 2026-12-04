import { Component, inject, output } from '@angular/core';
import { Store } from '../core/store.service';

/** Top bar: name, upload, user. The question box is the Ask bar at the top of the middle column. */
@Component({
  selector: 'mm-header',
  imports: [],
  template: `
    <header>
      <button class="logo" (click)="store.goHome()" title="Home">MediaMind</button>
      <span class="spacer"></span>
      <button class="btn upload" (click)="upload.emit()">+ Upload media</button>
      <div class="me">
        <span class="avatar" aria-hidden="true">{{ (store.session.me() ?? '?')[0].toUpperCase() }}</span>
        <span class="name">{{ store.session.me() }}</span>
        @if (store.session.loginEnabled()) { <button class="out" (click)="store.logout()">Log out</button> }
      </div>
    </header>`,
  styles: `
    header { height: 60px; display: flex; align-items: center; gap: 20px; padding: 0 20px;
      background: var(--surface); border-bottom: 1px solid var(--border); }
    .logo { font-size: 18px; font-weight: 700; letter-spacing: -.2px; color: var(--text); width: 180px; flex: none;
      border: 0; background: none; text-align: left; padding: 0; cursor: pointer; font-family: inherit; }
    .spacer { flex: 1; }
    .upload { flex: none; }
    .me { display: flex; align-items: center; gap: 8px; flex: none; }
    .avatar { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; font-weight: 700; font-size: 13px;
      background: var(--brand-soft); color: var(--brand); }
    .name { font-size: 14px; max-width: 110px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .out { border: 0; background: none; color: var(--muted); font-size: 13px; cursor: pointer; text-decoration: underline; }
    @media (max-width: 720px) { .logo { width: auto; font-size: 16px; } header { gap: 10px; padding: 0 12px; }
      .upload { padding: 8px 12px; } }
    @media (max-width: 900px) { .name { display: none; } }
    @media (max-width: 480px) { .logo { display: none; } .avatar { display: none; } }`,
})
export class Header {
  store = inject(Store);
  upload = output<void>();
}
