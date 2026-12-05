import { Component, ElementRef, effect, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AskResult } from '../core/models';
import { CATEGORIES, Store } from '../core/store.service';

/** Middle pane: the collection as cards, or the chat answer with its cited results. */
@Component({
  selector: 'mm-results',
  imports: [FormsModule],
  template: `
    @if (store.error(); as e) { <p class="err">{{ e }}</p> }
    @if (store.turns().length) {
      @for (t of store.turns(); track $index; let i = $index) {
        @let a = t.result;
        <section class="chat" [id]="'turn-' + i">
          <div class="bubble">{{ t.question }}</div>
          @if (a.claims?.length && !a.blocked) {
            <div class="claims">
              @for (c of a.claims; track $index) {
                @if (c.section && c.section !== a.claims![$index - 1]?.section) { <h3 class="section">{{ c.section }}</h3> }
                <div class="claim">
                  <p>
                    @if (c.type === 'suggestion') { <span class="tag sug" title="The agents' own arrangement of your saves">suggestion</span> }
                    {{ c.text }}
                    @for (id of c.citations; track id) {
                      <button class="ref" (click)="open(a, id)" [title]="titleOf(a, id)">{{ refNo(a, id) }}</button>
                    }
                    <span class="tag" [class.ok]="c.verification === 'exact_source_quote'" [title]="verifyHelp(c.verification)">
                      {{ verifyLabel(c.verification) }}</span>
                  </p>
                  @if (c.quotes.length) {
                    <details><summary>Evidence ({{ c.quotes.length }})</summary>
                      @for (q of c.quotes; track $index) {
                        <blockquote><span class="kind">{{ kindLabel(q.kind) }}@if (q.timestamp) { · {{ q.timestamp }} }</span>
                          “{{ q.text }}”</blockquote>
                      }
                    </details>
                  }
                </div>
              }
            </div>
          } @else {
            <p class="answer" [class.blocked]="a.blocked">{{ a.answer }}</p>
          }
          <!-- Only guardrail notices are shown here (e.g. saved text quarantined). The agents' "not found" notes and the
               library's technical notes stay in the trace (View trace) instead of cluttering the answer. -->
          @for (w of guardrailNotes(a); track $index) { <p class="why warn">⚠ {{ w }}</p> }
          @if (a.blocked) { <p class="why">Blocked by guardrail: {{ a.blocked }}</p> }
          @if (a.run_id) {
            <a class="trace" [href]="store.traceUrl(a.run_id, a.trace_id)" target="_blank" rel="noopener"
               title="Open this run's trace in Grafana (agents, model and tool calls, guardrail checks)">View trace ↗</a>
          }
          @if (pending(a.library); as n) {
            <p class="why pending">{{ n }} saved {{ n === 1 ? 'file is' : 'files are' }} still being processed and will be searchable soon.</p>
          }
          <div class="list">
            @for (it of a.records; track it.id) {
              <button class="row" [class.on]="store.selected()?.id === it.id" (click)="store.selected.set(it)">
                <span class="thumb">
                  @if (it.kind === 'video' && !it.thumb) { <span class="ph">▶</span> }
                  @else { <img [src]="store.tileUrl(it)" alt="" loading="lazy" /> }
                  @if (it.kind === 'video') { <span class="play">▶</span> }
                </span>
                <span class="meta"><b>@if (a.claims?.length) { <span class="no">{{ refNo(a, it.id) }}</span> }{{ it.title }}</b>
                  <small>{{ it.category }} · {{ it.kind === 'video' ? 'video' : 'image' }}</small>
                  <small class="cited">cited as {{ it.id }}</small></span>
              </button>
            }
          </div>
          @if (a.records.length && !a.blocked) {
            <button class="btn ghost save" (click)="store.saveResultsAsCollection(t)">
              Save {{ a.records.length }} result{{ a.records.length > 1 ? 's' : '' }} as collection “{{ t.question }}”
            </button>
          }
        </section>
      }
      @if (store.pending_q(); as q) {
        <section class="chat" id="turn-pending"><div class="bubble">{{ q }}</div>
          <p class="thinking"><span class="dot"></span>Searching your saves…</p></section>
      }
      <!-- Follow-up: same conversation, so the agents see the earlier turns ("the second one", "what about oats?") -->
      <form class="followup" (ngSubmit)="follow()">
        <input name="f" [(ngModel)]="f" placeholder="Ask a follow-up about these results" aria-label="Ask a follow-up question"
               autocomplete="off" [disabled]="store.loading()" />
        <button class="send" [disabled]="!f.trim() || store.loading()" aria-label="Ask the follow-up">➤</button>
      </form>
    } @else {
      <div class="head"><h2>{{ title() }}</h2><span class="caps">{{ store.items().length }} items</span></div>
      @if (!store.items().length && !store.error()) { <p class="empty">Nothing here yet. Use + Upload media.</p> }
      <div class="grid">
        @for (it of store.items(); track it.id) {
          <button class="card" [class.on]="store.selected()?.id === it.id" (click)="store.selected.set(it)" [attr.aria-label]="it.title">
            <span class="thumb">
              @if (it.kind === 'video' && !it.thumb) { <span class="ph">▶</span> }
              @else { <img [src]="store.tileUrl(it)" [alt]="it.title" loading="lazy" /> }
              @if (it.kind === 'video') { <span class="play">▶</span> }
            </span>
            <span class="meta"><b>{{ it.title }}</b><small>{{ it.category }} · {{ it.kind === 'video' ? 'video' : 'image' }}</small></span>
          </button>
        }
      </div>
    }`,
  styles: `
    :host { display: flex; flex-direction: column; overflow-y: auto; padding: 20px; gap: 12px; }
    .head { display: flex; align-items: baseline; justify-content: space-between; }
    h2 { margin: 0; font-size: 17px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 14px; }
    .card, .row { border: 1px solid var(--border); background: var(--surface); border-radius: var(--radius); padding: 0;
      color: var(--text); text-align: left; overflow: hidden; }
    .card { display: flex; flex-direction: column; }
    .card:hover, .row:hover { border-color: var(--brand); }
    .card.on, .row.on { border-color: var(--brand); box-shadow: 0 0 0 2px var(--brand-soft); }
    .thumb { position: relative; display: block; overflow: hidden; background: var(--media-bg); }
    .card .thumb { aspect-ratio: 4 / 3; }
    .thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: top; display: block; }
    .play { position: absolute; left: 8px; bottom: 6px; color: #fff; font-size: 13px; text-shadow: 0 1px 3px #000; }
    .ph { display: grid; place-items: center; height: 100%; color: #fff; font-size: 26px; }
    .meta { display: grid; gap: 2px; padding: 10px 12px; } .meta b { font-size: 14px; line-height: 1.3; }
    small { color: var(--muted); text-transform: capitalize; } .cited { color: var(--brand); text-transform: none; }
    .chat { display: grid; gap: 12px; flex: none; align-content: start; }
    .chat:has(+ .followup) { flex: 1; }   /* the latest turn fills the space, so the follow-up box sits at the bottom */
    .bubble { justify-self: end; background: var(--bg); border: 1px solid var(--border); border-radius: 16px 16px 4px 16px;
      padding: 8px 14px; max-width: 80%; }
    .answer { margin: 0; line-height: 1.5; }
    .claims { display: grid; gap: 10px; } .claim p { margin: 0; line-height: 1.55; }
    .section { margin: 6px 0 0; font-size: 12.5px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
    .ref, .no { display: inline-grid; place-items: center; min-width: 18px; height: 18px; padding: 0 4px; margin-left: 3px;
      border-radius: 9px; background: var(--brand-soft); color: var(--brand); font-size: 11px; font-weight: 700; border: 0;
      cursor: pointer; vertical-align: 1px; }
    .no { margin: 0 6px 0 0; cursor: default; }
    .tag { font-size: 11px; color: var(--muted); border: 1px solid var(--border); border-radius: 6px; padding: 0 5px; margin-left: 6px; }
    .tag.ok { color: #15803d; border-color: #86efac; } .tag.sug { margin: 0 6px 0 0; color: var(--warm); border-color: var(--warm); }
    details { margin-top: 4px; font-size: 13px; } summary { color: var(--muted); cursor: pointer; }
    blockquote { margin: 6px 0 0; padding: 4px 10px; border-left: 3px solid var(--border); color: var(--text); }
    .kind { display: block; font-size: 11.5px; color: var(--muted); }
    .warn { color: var(--warm); } .trace { font-size: 12.5px; color: var(--muted); justify-self: start; } .trace:hover { color: var(--brand); } .why.pending { color: var(--muted, #888); } .answer.blocked { color: var(--danger); }
    .why { margin: 0; color: var(--danger); font-size: 13px; }
    .list { display: grid; gap: 10px; }
    .row { display: grid; grid-template-columns: 96px 1fr; align-items: stretch; }
    .row .thumb { min-height: 72px; }
    .cites { margin: 0; font-size: 12.5px; color: var(--muted); }
    .save { justify-self: start; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .followup { display: flex; gap: 8px; align-items: center; border: 1px solid var(--border); border-radius: 999px;
      padding: 4px 4px 4px 16px; background: var(--surface); position: sticky; bottom: 0; margin-top: 4px;
      box-shadow: 0 -10px 18px var(--bg); }
    .followup:focus-within { border-color: var(--brand); }
    .followup input { flex: 1; border: 0; outline: none; background: none; padding: 8px 0; min-width: 0; }
    .send { border: 0; width: 34px; height: 34px; border-radius: 50%; background: var(--brand); color: #fff; }
    .send:disabled { opacity: .5; }
    .chat + .chat { border-top: 1px solid var(--border); padding-top: 16px; }
    .thinking { margin: 0; color: var(--muted); font-size: 14px; display: flex; align-items: center; gap: 8px; }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--brand); animation: mmblink 1s ease-in-out infinite; }
    @keyframes mmblink { 50% { opacity: .25; } }
    .empty, .err { color: var(--muted); text-align: center; padding: 40px 0; } .err { color: var(--danger); }
    @media (max-width: 720px) { :host { padding: 14px; } .grid { grid-template-columns: repeat(2, 1fr); gap: 10px; } }`,
})
export class Results {
  store = inject(Store);
  private host = inject(ElementRef<HTMLElement>);

  constructor() {
    // A new turn (or the follow-up being answered) scrolls into view at its question, not the bottom of the page.
    effect(() => {
      const n = this.store.turns().length, waiting = !!this.store.pending_q();
      if (n < 2 && !waiting) return;
      setTimeout(() => this.host.nativeElement.querySelector(waiting ? '#turn-pending' : `#turn-${n - 1}`)
        ?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    });
  }

  /** Files the agents can't search yet (queued or being processed). 0 hides the note. */
  pending(lib?: Record<string, number>): number {
    return lib ? (lib['queued'] ?? 0) + (lib['processing'] ?? 0) : 0;
  }
  f = '';

  /** Warnings worth showing a person: only what a guardrail did (quarantine, block). */
  guardrailNotes(a: AskResult) { return (a.warnings ?? []).filter(w => /quarantin|guardrail/i.test(w)); }

  /** Citation number for an item: its position in the cited results below. */
  refNo(a: AskResult, id: string) { return a.records.findIndex(r => r.id === id) + 1 || '?'; }
  titleOf(a: AskResult, id: string) { return a.records.find(r => r.id === id)?.title ?? id; }
  open(a: AskResult, id: string) { const r = a.records.find(x => x.id === id); if (r) this.store.selected.set(r); }
  verifyLabel(v?: string | null) {
    return ({ exact_source_quote: 'quoted', model_checked_not_guaranteed: 'checked', suggestion_model_checked: 'checked',
              suggestion_cited_sources: 'cited' } as Record<string, string>)[v ?? ''] ?? 'unverified';
  }
  verifyHelp(v?: string | null) {
    return ({ exact_source_quote: 'Exact quote from the saved file, checked in code',
              model_checked_not_guaranteed: 'Paraphrase; a model checked it against the evidence',
              suggestion_model_checked: 'A suggestion; a model checked it against the cited saves',
              suggestion_cited_sources: 'A suggestion built from the cited saves' } as Record<string, string>)[v ?? '']
           ?? 'Not verified';
  }
  kindLabel(k?: string) {
    return ({ spoken: 'speech', visible_text: 'on screen', visual: 'visual', provided_text: 'note' } as Record<string, string>)[k ?? ''] ?? 'evidence';
  }
  title() {
    return this.store.collection()?.name ?? CATEGORIES.find(c => c.id === this.store.category())?.label ?? 'All items';
  }
  follow() { const q = this.f.trim(); if (q) { this.f = ''; this.store.followUp(q); } }
}
