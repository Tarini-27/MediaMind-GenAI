import { Component, OnInit, inject, signal } from '@angular/core';
import { Approvals } from './components/approvals';
import { Askbar } from './components/askbar';
import { Detail } from './components/detail';
import { Header } from './components/header';
import { Login } from './components/login';
import { Results } from './components/results';
import { Sidebar } from './components/sidebar';
import { Upload } from './components/upload';
import { Store } from './core/store.service';

/** Home page (centred Ask bar) after login; after a search or opening a category, three panes:
 *  side nav (collapsible) · ask bar and results · selected item. */
@Component({
  selector: 'app-root',
  imports: [Header, Askbar, Sidebar, Results, Detail, Approvals, Upload, Login],
  template: `
    @if (store.session.me() === null) {
      <mm-login />
    } @else if (store.session.me()) {
    <mm-header (upload)="uploadOpen.set(true)" />
    <div class="shell" [class.home]="store.home()" [class.mini]="store.navCollapsed()" [class.dragging]="dragging()"
         [style.--detail.px]="store.detailWidth()">
      <mm-sidebar (approvals)="approvalsOpen.set(true)" />
      @if (store.home()) {
        <!-- Home: the default page after login, chat-app style. Loads no items. -->
        <main class="mid"><mm-askbar [hero]="true" /></main>
      } @else {
        <main class="mid"><mm-askbar /><mm-results /></main>
        <div class="resizer" role="separator" aria-orientation="vertical" aria-label="Resize the item panel"
             title="Drag to resize · double-click to reset" tabindex="0"
             (pointerdown)="startResize($event)" (dblclick)="store.setDetailWidth(440)"
             (keydown.arrowleft)="store.setDetailWidth(store.detailWidth() + 40)"
             (keydown.arrowright)="store.setDetailWidth(store.detailWidth() - 40)"></div>
        <mm-detail />
      }
    </div>
    <mm-approvals [open]="approvalsOpen()" (closed)="approvalsOpen.set(false)" />
    <mm-upload [open]="uploadOpen()" (closed)="uploadOpen.set(false)" />
    }
    @if (store.toast(); as t) { <div class="toast" role="status">{{ t }}</div> }`,
  styles: `
    :host { display: flex; flex-direction: column; height: 100vh; }
    .mid { display: flex; flex-direction: column; min-height: 0; min-width: 0; }
    .mid mm-results { flex: 1; min-height: 0; }
    .shell { --nav: 220px; --detail: 440px; flex: 1; min-height: 0; display: grid;
      grid-template-columns: var(--nav) minmax(0, 1fr) 6px var(--detail); transition: grid-template-columns .18s ease; }
    .shell.dragging { transition: none; user-select: none; cursor: col-resize; }
    .shell.mini { --nav: 64px; }
    .shell.home { grid-template-columns: var(--nav) minmax(0, 1fr); }
    .resizer { cursor: col-resize; background: var(--border); position: relative; outline: none; }
    .resizer::after { content: ''; position: absolute; inset: 0 -4px; }            /* wider grab area */
    .resizer:hover, .resizer:focus-visible, .dragging .resizer { background: var(--brand); }
    @media (max-width: 1100px) { .shell { grid-template-columns: var(--nav) minmax(0, 1fr); } .resizer { display: none; } }
    @media (max-width: 720px) { .shell { grid-template-columns: 1fr; grid-template-rows: auto 1fr; } }
    .toast { position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%); background: var(--text); color: var(--bg);
      padding: 10px 18px; border-radius: 10px; z-index: 40; font-size: 14px; }`,
})
export class App implements OnInit {
  store = inject(Store);
  approvalsOpen = signal(false);
  uploadOpen = signal(false);
  dragging = signal(false);
  ngOnInit() { this.store.init(); }

  /** Drag the bar between results and the item panel; the width is remembered in this browser. */
  startResize(e: PointerEvent) {
    e.preventDefault();
    const bar = e.target as HTMLElement;
    bar.setPointerCapture(e.pointerId);
    this.dragging.set(true);
    const right = (bar.parentElement as HTMLElement).getBoundingClientRect().right;
    const move = (m: PointerEvent) => this.store.setDetailWidth(right - m.clientX);
    const up = () => {
      this.dragging.set(false);
      bar.removeEventListener('pointermove', move);
      bar.removeEventListener('pointerup', up);
      bar.removeEventListener('pointercancel', up);
    };
    bar.addEventListener('pointermove', move);
    bar.addEventListener('pointerup', up);
    bar.addEventListener('pointercancel', up);
  }
}
