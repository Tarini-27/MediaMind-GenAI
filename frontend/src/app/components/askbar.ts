import { Component, ElementRef, HostListener, computed, effect, inject, input, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Store } from '../core/store.service';

/** The main feature: a large, centred "ask" bar at the top of the middle column, where the agents answer.
 *  Recent searches as suggestions, example questions to click, "/" anywhere to jump here. */
@Component({
  selector: 'mm-askbar',
  imports: [FormsModule],
  host: { '[class.hero]': 'hero()' },
  template: `
    <div class="wrap">
      @if (hero()) {
        <div class="greet">
          <svg class="mark" viewBox="0 0 64 64" aria-hidden="true">
            <defs>
              <linearGradient id="mm-grad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" style="stop-color: var(--brand-strong)" />
                <stop offset="1" style="stop-color: var(--brand)" />
              </linearGradient>
            </defs>
            <rect x="2" y="2" width="60" height="60" rx="18" fill="url(#mm-grad)" />
            <!-- "mm": media + mind; the second m lighter, like a reflection of the first -->
            <path d="M9 43V29.5a4.5 4.5 0 0 1 9 0V43M18 29.5a4.5 4.5 0 0 1 9 0V43" fill="none" stroke="#fff" stroke-width="4"
                  stroke-linecap="round" stroke-linejoin="round" />
            <path d="M37 43V29.5a4.5 4.5 0 0 1 9 0V43M46 29.5a4.5 4.5 0 0 1 9 0V43" fill="none" stroke="#fff" stroke-width="4"
                  stroke-linecap="round" stroke-linejoin="round" opacity=".7" />
            <path d="M30 22v24" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity=".35" />
          </svg>
          <h1>{{ greeting() }}</h1>
          <p class="sub">Ask anything about your saved photos, screenshots and videos. Answers cite the media they come from.</p>
        </div>
      } @else if (!store.answer()) { <h1>Ask your saved photos, screenshots and videos</h1> }
      <form class="bar" (ngSubmit)="ask()" role="search" [class.busy]="store.loading()">
        <span class="mag" aria-hidden="true">⌕</span>
        <input #box name="q" [ngModel]="q()" (ngModelChange)="q.set($event); pick.set(-1); focused.set(true)" autocomplete="off"
               aria-label="Ask about your saved media" placeholder="Ask anything, e.g. no-oven recipes or leg workouts"
               role="combobox" [attr.aria-expanded]="showSuggest()" aria-controls="mm-suggest"
               (focus)="focused.set(true)" (blur)="focused.set(false)" (keydown)="key($event)" />
        @if (q() || store.query()) {
          <button type="button" class="x" (click)="clear()" aria-label="Clear search">✕</button>
        }
        <kbd aria-hidden="true">/</kbd>
        <button class="go" [disabled]="!q().trim() || store.loading()">{{ store.loading() ? 'Asking…' : 'Ask' }}</button>
        @if (showSuggest()) {
          <div class="suggest" id="mm-suggest" role="listbox">
            <div class="shead"><span>Recent searches</span>
              <button type="button" (mousedown)="$event.preventDefault(); store.clearHistory()">Clear</button></div>
            @for (s of suggestions(); track s; let i = $index) {
              <button type="button" role="option" class="sitem" [class.on]="i === pick()" [attr.aria-selected]="i === pick()"
                      (mousedown)="$event.preventDefault(); choose(s)"><span class="clock" aria-hidden="true">↺</span>{{ s }}</button>
            }
          </div>
        }
      </form>
      @if (!store.answer()) {
        <div class="chips" aria-label="Example questions">
          @for (e of examples; track e) { <button type="button" (click)="choose(e)">{{ e }}</button> }
        </div>
      }
      @if (hero() && store.history().length) {
        <section class="recent" aria-label="Recent searches">
          <div class="rhead"><span>Recent searches</span>
            <button type="button" (click)="store.clearHistory()">Clear</button></div>
          @for (s of store.history().slice(0, 5); track s) {
            <button type="button" class="ritem" (click)="choose(s)"><span class="clock" aria-hidden="true">↺</span>{{ s }}</button>
          }
        </section>
      }
    </div>`,
  styles: `
    :host { display: block; padding: 22px 20px 14px; background: var(--bg); border-bottom: 1px solid var(--border); }
    .wrap { max-width: 760px; margin: 0 auto; display: grid; gap: 12px; }
    h1 { margin: 0; text-align: center; font-size: 20px; font-weight: 650; letter-spacing: -.2px; }
    .bar { position: relative; display: flex; align-items: center; gap: 10px; height: 54px; padding: 0 6px 0 18px;
      background: var(--surface); border: 2px solid var(--brand); border-radius: 999px; box-shadow: 0 6px 24px #6d28d91f; }
    .bar:focus-within { box-shadow: 0 0 0 4px var(--brand-soft), 0 6px 24px #6d28d92e; }
    .mag { color: var(--brand); font-size: 22px; line-height: 1; }
    input { flex: 1; min-width: 0; border: 0; outline: none; background: none; font-size: 16px; color: var(--text); }
    input::placeholder { color: var(--muted); opacity: 1; }
    .x { border: 0; background: none; color: var(--muted); font-size: 15px; cursor: pointer; padding: 6px; }
    kbd { font: 12px/1 inherit; color: var(--muted); border: 1px solid var(--border); border-radius: 6px; padding: 4px 7px; }
    .go { height: 42px; padding: 0 22px; border: 0; border-radius: 999px; background: var(--brand); color: #fff;
      font: inherit; font-weight: 600; font-size: 15px; cursor: pointer; }
    .go:disabled { opacity: .55; cursor: default; }
    .busy .go { opacity: .8; }
    .chips { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; }
    .chips button { border: 1px solid var(--border); background: var(--surface); color: var(--text); border-radius: 999px;
      padding: 6px 14px; font: inherit; font-size: 13.5px; cursor: pointer; }
    .chips button:hover { border-color: var(--brand); color: var(--brand); }
    .suggest { position: absolute; top: calc(100% + 8px); left: 0; right: 0; z-index: 15; background: var(--surface);
      border: 1px solid var(--border); border-radius: 16px; box-shadow: 0 12px 30px #0002; padding: 6px; }
    .shead { display: flex; justify-content: space-between; align-items: center; padding: 4px 10px 6px;
      font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }
    .shead button { border: 0; background: none; color: var(--brand); font-size: 12px; cursor: pointer; text-transform: none; letter-spacing: 0; }
    .sitem { display: flex; gap: 10px; align-items: center; width: 100%; text-align: left; border: 0; background: none;
      padding: 9px 12px; border-radius: 10px; color: var(--text); font: inherit; cursor: pointer;
      overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .sitem:hover, .sitem.on { background: var(--brand-soft); }
    .clock { color: var(--muted); }
    /* Home page: chat-app style, everything centred in the page */
    :host(.hero) { border-bottom: 0; background: none; height: 100%; display: grid; place-items: center; padding: 24px 20px 12vh; }
    :host(.hero) .wrap { width: 100%; gap: 18px; }
    .greet { text-align: center; display: grid; gap: 8px; justify-items: center; }
    .mark { width: 56px; height: 56px; filter: drop-shadow(0 6px 14px #5b3cc440); margin-bottom: 4px; }
    :host(.hero) h1 { font-size: 28px; font-weight: 700; letter-spacing: -.4px; }
    .sub { margin: 0; color: var(--muted); font-size: 15px; max-width: 520px; line-height: 1.5; }
    :host(.hero) .bar { height: 60px; }
    .recent { display: grid; gap: 2px; max-width: 560px; width: 100%; margin: 6px auto 0; }
    .rhead { display: flex; justify-content: space-between; padding: 0 12px 4px; font-size: 11.5px; text-transform: uppercase;
      letter-spacing: .06em; color: var(--muted); }
    .rhead button { border: 0; background: none; color: var(--brand); font-size: 12px; cursor: pointer; }
    .ritem { display: flex; gap: 10px; align-items: center; border: 0; background: none; text-align: left; padding: 8px 12px;
      border-radius: 10px; color: var(--text); font: inherit; font-size: 14px; cursor: pointer;
      overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .ritem:hover { background: var(--brand-soft); }
    @media (max-width: 720px) { :host { padding: 14px 12px 10px; } :host(.hero) h1 { font-size: 22px; } h1 { font-size: 17px; } kbd { display: none; }
      .bar { height: 50px; padding-left: 14px; } .go { padding: 0 16px; } }`,
})
export class Askbar {
  store = inject(Store);
  /** Home page mode: big, centred, with a greeting and recent searches. */
  hero = input(false);
  greeting = computed(() => {
    const h = new Date().getHours();
    const part = h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
    const me = this.store.session.me();
    return me && me !== 'demo' ? `${part}, ${me}` : part;
  });
  box = viewChild<ElementRef<HTMLInputElement>>('box');
  examples = ['no-oven recipes', 'leg workouts for beginners', 'places to visit in Goa', 'high protein breakfast'];
  q = signal('');
  constructor() { effect(() => this.q.set(this.store.query())); }   // follow-up questions show here too
  ask() { this.focused.set(false); if (this.q().trim()) this.store.search(this.q()); }
  clear() { this.q.set(''); this.store.clearSearch(); this.focused.set(false); }

  /** "/" anywhere (outside a text field) jumps to the ask bar, as in Gmail or GitHub. */
  @HostListener('document:keydown', ['$event'])
  slash(e: KeyboardEvent) {
    const t = e.target as HTMLElement;
    if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && !t.isContentEditable) {
      e.preventDefault(); this.box()?.nativeElement.focus();
    }
  }

  // Suggestions: the user's own recent searches that contain what is typed, newest first.
  focused = signal(false);
  pick = signal(-1);
  suggestions = computed(() => {
    const t = this.q().trim().toLowerCase();
    return this.store.history().filter(s => s.toLowerCase() !== t && s.toLowerCase().includes(t)).slice(0, 6);
  });
  showSuggest = computed(() => this.focused() && this.suggestions().length > 0);
  choose(s: string) { this.q.set(s); this.pick.set(-1); this.focused.set(false); this.store.search(s); }
  key(e: KeyboardEvent) {
    if (!this.showSuggest()) return;
    const n = this.suggestions().length;
    if (e.key === 'ArrowDown') { e.preventDefault(); this.pick.set((this.pick() + 1) % n); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); this.pick.set((this.pick() - 1 + n) % n); }
    else if (e.key === 'Enter' && this.pick() >= 0) { e.preventDefault(); this.choose(this.suggestions()[this.pick()]); }
    else if (e.key === 'Escape') { this.focused.set(false); }
  }
}
