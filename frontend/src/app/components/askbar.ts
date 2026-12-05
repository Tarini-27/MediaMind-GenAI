import { Component, ElementRef, HostListener, computed, effect, inject, input, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../core/api.service';
import { Store } from '../core/store.service';
import { ChatSummary } from '../core/models';

/** The main feature: a large, centred "ask" bar at the top of the middle column, where the agents answer.
 *  While typing: matching past chats, which reopen without asking again. Example questions to click,
 *  "/" anywhere to jump here. */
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
        @if (micSupported) {
          <button type="button" class="mic" [class.rec]="voice() === 'recording'" [class.busy]="voice() === 'transcribing'"
                  (click)="toggleMic()" [disabled]="voice() === 'transcribing' || store.loading()"
                  [attr.aria-label]="voice() === 'recording' ? 'Stop recording' : 'Ask by voice'"
                  [title]="voice() === 'recording' ? 'Stop (' + left() + ' s left)' : 'Ask by voice: English, Hindi or Marathi'">
            @if (voice() === 'transcribing') { <span class="spin" aria-hidden="true"></span> }
            @else if (voice() === 'recording') { <span class="stop" aria-hidden="true"></span> }
            @else {
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z"/>
                <path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" fill="none"/></svg>
            }
          </button>
        }
        <kbd aria-hidden="true">/</kbd>
        <button class="go" [disabled]="!q().trim() || store.loading()">{{ store.loading() ? 'Asking…' : 'Ask' }}</button>
        @if (showSuggest()) {
          <div class="suggest" id="mm-suggest" role="listbox">
            <div class="shead"><span>Past chats</span><span class="hint">opens the saved answer · Enter asks again</span></div>
            @for (c of suggestions(); track c.id; let i = $index) {
              <button type="button" role="option" class="sitem" [class.on]="i === pick()" [attr.aria-selected]="i === pick()"
                      (mousedown)="$event.preventDefault(); openPast(c)">
                <span class="clock" aria-hidden="true">↺</span>
                <span class="txt">@for (p of parts(c.query); track $index) {@if (p.hit) {<mark>{{ p.text }}</mark>} @else {{{ p.text }}}}</span>
                <span class="when">{{ when(c.created_at) }}</span>
              </button>
            }
          </div>
        }
      </form>
      @if (voice() === 'recording') { <p class="vnote live">Listening… speak your question, then press ■ ({{ left() }} s)</p> }
      @else if (voice() === 'transcribing') { <p class="vnote">Transcribing on your server…</p> }
      @else if (heard(); as h) { <p class="vnote">Heard in {{ h.lang }}: “{{ h.text }}”. Translated above, check it and press Ask.</p> }
      @else if (voiceError(); as e) { <p class="vnote err">{{ e }}</p> }
      @if (!store.answer()) {
        <div class="chips" aria-label="Example questions">
          @for (e of examples; track e) { <button type="button" (click)="choose(e)">{{ e }}</button> }
        </div>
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
    .mic { width: 38px; height: 38px; flex: none; border: 0; border-radius: 50%; background: var(--brand-soft); color: var(--brand);
      display: grid; place-items: center; cursor: pointer; }
    .mic svg { width: 19px; height: 19px; fill: currentColor; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; }
    .mic:hover { background: var(--brand); color: #fff; } .mic:disabled { opacity: .6; cursor: default; }
    .mic.rec { background: #dc2626; color: #fff; animation: mmpulse 1.2s ease-in-out infinite; }
    .stop { width: 12px; height: 12px; border-radius: 2px; background: #fff; }
    .spin { width: 16px; height: 16px; border-radius: 50%; border: 2px solid currentColor; border-right-color: transparent;
      animation: mmspin .8s linear infinite; }
    @keyframes mmpulse { 0%, 100% { box-shadow: 0 0 0 0 #dc262666; } 50% { box-shadow: 0 0 0 8px #dc262600; } }
    @keyframes mmspin { to { transform: rotate(360deg); } }
    .vnote { margin: -2px 0 0; text-align: center; font-size: 13px; color: var(--muted); }
    .vnote.live { color: #dc2626; } .vnote.err { color: var(--warm); }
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
    .clock { color: var(--muted); flex: none; }
    .sitem .txt { overflow: hidden; text-overflow: ellipsis; }
    .sitem mark { background: none; color: var(--brand); font-weight: 650; }
    .sitem .when { margin-left: auto; padding-left: 12px; flex: none; font-size: 12px; color: var(--muted); }
    .shead .hint { text-transform: none; letter-spacing: 0; }
    /* Home page: chat-app style, everything centred in the page */
    :host(.hero) { border-bottom: 0; background: none; height: 100%; display: grid; place-items: center; padding: 24px 20px 12vh; }
    :host(.hero) .wrap { width: 100%; gap: 18px; }
    .greet { text-align: center; display: grid; gap: 8px; justify-items: center; }
    .mark { width: 56px; height: 56px; filter: drop-shadow(0 6px 14px #5b3cc440); margin-bottom: 4px; }
    :host(.hero) h1 { font-size: 28px; font-weight: 700; letter-spacing: -.4px; }
    .sub { margin: 0; color: var(--muted); font-size: 15px; max-width: 520px; line-height: 1.5; }
    :host(.hero) .bar { height: 60px; }
    @media (max-width: 720px) { :host { padding: 14px 12px 10px; } :host(.hero) h1 { font-size: 22px; } h1 { font-size: 17px; } kbd { display: none; }
      .bar { height: 50px; padding-left: 14px; } .go { padding: 0 16px; } }`,
})
export class Askbar {
  store = inject(Store);
  /** Home page mode: big, centred, with a greeting and example questions. */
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
  ask() { this.focused.set(false); this.heard.set(null); if (this.q().trim()) this.store.search(this.q()); }
  clear() { this.q.set(''); this.store.clearSearch(); this.focused.set(false); }

  // ---- voice: record in the browser, transcribe (and translate) on our own server, fill the box for review
  private api = inject(ApiService);
  readonly micSupported = typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
                          && typeof MediaRecorder !== 'undefined';
  voice = signal<'idle' | 'recording' | 'transcribing'>('idle');
  heard = signal<{ lang: string; text: string } | null>(null);
  voiceError = signal<string | null>(null);
  left = signal(30);
  private rec: MediaRecorder | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;

  async toggleMic() {
    if (this.voice() === 'recording') { this.rec?.stop(); return; }
    this.heard.set(null); this.voiceError.set(null);
    let stream: MediaStream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { this.voiceError.set('Microphone blocked: allow it in the browser (address bar → site settings) and try again.'); return; }
    const type = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']
      .find(t => MediaRecorder.isTypeSupported(t));
    const chunks: Blob[] = [];
    this.rec = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    this.rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    this.rec.onstop = () => {
      stream.getTracks().forEach(t => t.stop());                 // the mic light goes off at once
      if (this.timer) { clearInterval(this.timer); this.timer = null; }
      void this.send(new Blob(chunks, { type: this.rec?.mimeType || type || 'audio/webm' }));
    };
    this.rec.start();
    this.voice.set('recording'); this.left.set(30);
    this.timer = setInterval(() => {                             // hard stop at 30 s (the server's limit)
      this.left.update(n => n - 1);
      if (this.left() <= 0) this.rec?.stop();
    }, 1000);
  }

  private async send(audio: Blob) {
    if (audio.size < 1000) { this.voice.set('idle'); this.voiceError.set('That was too short, try again.'); return; }
    this.voice.set('transcribing');
    try {
      const r = await firstValueFrom(this.api.transcribe(audio));
      this.q.set(r.english || r.text);
      if (r.language !== 'en') this.heard.set({ lang: r.language_name, text: r.text });
      this.box()?.nativeElement.focus();
    } catch (e: any) {
      const d = e?.error?.detail;
      const st = e?.status ?? 0;
      this.voiceError.set(typeof d === 'string' ? d
        : st === 0 ? "Can't reach the API. Is it running? (docker compose ps)"
        : st === 502 || st === 504 ? 'The server took too long: the speech model may still be downloading. Try again in a minute.'
        : `Transcription failed (HTTP ${st}). See: docker compose logs api --tail 40`);
    } finally {
      this.voice.set('idle');
    }
  }

  /** "/" anywhere (outside a text field) jumps to the ask bar, as in Gmail or GitHub. */
  @HostListener('document:keydown', ['$event'])
  slash(e: KeyboardEvent) {
    const t = e.target as HTMLElement;
    if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && !t.isContentEditable) {
      e.preventDefault(); this.box()?.nativeElement.focus();
    }
  }

  // Suggestions while typing: past chats whose question contains the typed text, newest first, one per question.
  focused = signal(false);
  pick = signal(-1);
  suggestions = computed(() => {
    const t = this.q().trim().toLowerCase();
    if (!t) return [];
    const seen = new Set<string>();
    return this.store.chats().filter(c => {
      const k = c.query.trim().toLowerCase();
      if (seen.has(k) || !k.includes(t)) return false;
      seen.add(k); return true;
    }).slice(0, 6);
  });
  /** Split a past question around the typed text, so the match can be highlighted. */
  parts(s: string) {
    const t = this.q().trim(), i = s.toLowerCase().indexOf(t.toLowerCase());
    if (!t || i < 0) return [{ text: s, hit: false }];
    return [{ text: s.slice(0, i), hit: false }, { text: s.slice(i, i + t.length), hit: true }, { text: s.slice(i + t.length), hit: false }];
  }
  when(iso: string) {
    const d = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z');
    return d.toDateString() === new Date().toDateString()
      ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : d.toLocaleDateString([], { day: 'numeric', month: 'short' });
  }
  /** A past chat reopens its saved answer: instant, and no new model calls. */
  openPast(c: ChatSummary) { this.q.set(c.query); this.pick.set(-1); this.focused.set(false); this.store.openChat(c); }
  showSuggest = computed(() => this.focused() && this.suggestions().length > 0);
  choose(s: string) { this.q.set(s); this.pick.set(-1); this.focused.set(false); this.store.search(s); }
  key(e: KeyboardEvent) {
    if (!this.showSuggest()) return;
    const n = this.suggestions().length;
    if (e.key === 'ArrowDown') { e.preventDefault(); this.pick.set((this.pick() + 1) % n); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); this.pick.set((this.pick() - 1 + n) % n); }
    else if (e.key === 'Enter' && this.pick() >= 0) { e.preventDefault(); this.openPast(this.suggestions()[this.pick()]); }
    else if (e.key === 'Escape') { this.focused.set(false); }
  }
}
