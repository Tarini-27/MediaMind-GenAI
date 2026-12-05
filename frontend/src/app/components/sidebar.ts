import { Component, inject, output, signal } from '@angular/core';
import { CATEGORIES, Store } from '../core/store.service';

/** Left pane: new search (home), chat history, categories and collections with counts, approvals.
 *  Collapses to an icon rail. */
@Component({
  selector: 'mm-sidebar',
  host: { '[class.mini]': 'store.navCollapsed()' },
  template: `
    <div class="top">
      <button class="icon toggle" (click)="store.toggleNav()"
              [attr.aria-label]="store.navCollapsed() ? 'Expand side menu' : 'Collapse side menu'"
              [title]="store.navCollapsed() ? 'Expand' : 'Collapse'">{{ store.navCollapsed() ? '»' : '«' }}</button>
      <button class="new" [class.on]="store.home()" (click)="store.goHome()" title="New search (home)">
        <span class="ic" aria-hidden="true">＋</span><span class="lbl">New search</span>
      </button>
    </div>
    @if (store.chats().length) {
      <section class="chats" aria-label="Chat history">
        <div class="caps label row2"><span>Chats</span>
          <button class="clear" (click)="store.clearHistory()" title="Delete all chats">Clear</button></div>
        @for (c of store.chats().slice(0, showAll() ? 100 : 8); track c.id) {
          <div class="chat" [class.on]="store.activeChat() === c.id">
            <button class="open" (click)="store.openChat(c)" [title]="c.query + ' · ' + when(c.created_at)">{{ c.query }}@if ((c.turns ?? 1) > 1) {<span class="turns" [title]="c.turns + ' questions in this chat'">{{ c.turns }}</span>}</button>
            <button class="del" (click)="store.deleteChat(c)" aria-label="Delete this chat" title="Delete this chat">✕</button>
          </div>
        }
        @if (store.chats().length > 8) {
          <button class="more" (click)="showAll.set(!showAll())">{{ showAll() ? 'Show less' : 'Show all ' + store.chats().length }}</button>
        }
      </section>
    }
    <nav aria-label="Collections">
      <div class="caps label">Collections</div>
      @for (c of cats; track c.id) {
        <button class="coll" [class.on]="!store.home() && store.category() === c.id && !store.answer() && !store.collection()"
                (click)="store.setCategory(c.id)" [title]="c.label + ' (' + (store.counts()[c.id] ?? 0) + ')'">
          <span class="ic" aria-hidden="true">{{ icons[c.id] }}</span><span class="lbl">{{ c.label }}</span>
          <span class="n">{{ store.counts()[c.id] ?? 0 }}</span>
        </button>
      }
      <div class="caps label mine">My collections</div>
      @for (c of store.collections(); track c.id) {
        <button class="coll" [class.on]="store.collection()?.id === c.id && !store.answer()" (click)="store.openCollection(c)"
                [title]="c.name + ' (' + c.count + ')'">
          <span class="ic letter" aria-hidden="true">{{ c.name[0].toUpperCase() }}</span>
          <span class="lbl nm">{{ c.name }}</span><span class="n">{{ c.count }}</span>
        </button>
      } @empty { <p class="hint">Search, then save the results as a collection.</p> }
    </nav>
    <button class="approvals" [class.has]="store.pending().length" (click)="approvals.emit()" [title]="'Approvals: ' + summary()">
      <span class="row"><span class="ic" aria-hidden="true">✓</span><b class="lbl">Approvals</b>
        @if (store.pending().length) { <span class="badge">{{ store.pending().length }}</span> }</span>
      <small class="lbl">{{ summary() }}</small>
    </button>`,
  styles: `
    :host { display: flex; flex-direction: column; gap: 14px; padding: 12px; min-width: 0;
      background: var(--surface); border-right: 1px solid var(--border); overflow-y: auto; overflow-x: hidden; }
    nav { flex: 1; }
    .chats { display: grid; gap: 1px; }
    .turns { margin-left: 6px; font-size: 11px; padding: 0 6px; border-radius: 999px; background: var(--brand-soft); color: var(--brand); }
    .row2 { display: flex; justify-content: space-between; align-items: center; }
    .clear { border: 0; background: none; color: var(--muted); font-size: 11.5px; cursor: pointer; text-transform: none; letter-spacing: 0; }
    .clear:hover { color: var(--brand); }
    .chat { display: flex; align-items: center; border-radius: 8px; }
    .chat:hover, .chat.on { background: var(--bg); } .chat.on { background: var(--brand-soft); }
    .chat .open { flex: 1; min-width: 0; border: 0; background: none; text-align: left; padding: 7px 10px; color: var(--text);
      font: inherit; font-size: 13.5px; cursor: pointer; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .chat.on .open { color: var(--brand); font-weight: 600; }
    .chat .del { border: 0; background: none; color: var(--muted); padding: 4px 8px; cursor: pointer; font-size: 11px; visibility: hidden; }
    .chat:hover .del, .chat.on .del { visibility: visible; } .chat .del:hover { color: var(--danger, #c2410c); }
    .more { border: 0; background: none; color: var(--brand); font-size: 12.5px; text-align: left; padding: 4px 10px; cursor: pointer; }
    :host(.mini) .chats { display: none; }
    .top { display: flex; gap: 6px; align-items: center; }
    .icon { border: 0; background: none; color: var(--muted); width: 32px; height: 32px; border-radius: 8px; cursor: pointer;
      font-size: 16px; flex: none; }
    .icon:hover { background: var(--bg); color: var(--text); }
    .new { flex: 1; display: flex; align-items: center; gap: 8px; border: 1px solid var(--border); background: var(--bg);
      color: var(--text); border-radius: 10px; padding: 7px 10px; font: inherit; font-weight: 600; cursor: pointer; min-width: 0; }
    .new:hover, .new.on { border-color: var(--brand); color: var(--brand); }
    .ic { width: 20px; flex: none; text-align: center; }
    .letter { font-size: 11px; font-weight: 700; background: var(--brand-soft); color: var(--brand); border-radius: 6px; line-height: 20px; }
    .lbl { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .coll .lbl { flex: 1; }
    /* collapsed: an icon rail */
    :host(.mini) { padding: 12px 8px; align-items: center; }
    :host(.mini) .top { flex-direction: column; }
    :host(.mini) .new { flex: none; width: 40px; justify-content: center; padding: 7px 0; }
    :host(.mini) .lbl, :host(.mini) .label, :host(.mini) .hint, :host(.mini) .n { display: none; }
    :host(.mini) nav { display: grid; gap: 2px; justify-items: center; align-content: start; }
    :host(.mini) .coll { width: 40px; justify-content: center; padding: 8px 0; }
    :host(.mini) .approvals { width: 44px; padding: 8px 0; justify-items: center; }
    :host(.mini) .approvals .row { justify-content: center; gap: 2px; flex-direction: column; }
    .label { padding: 0 10px 8px; } .mine { padding-top: 18px; }
    .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding-right: 8px; }
    .hint { color: var(--muted); font-size: 12.5px; margin: 0; padding: 0 10px; }
    .coll { display: flex; align-items: center; gap: 8px; width: 100%; border: 0; background: none; color: var(--text);
      padding: 8px 10px; border-radius: 8px; text-align: left; }
    .coll:hover { background: var(--bg); }
    .coll.on { background: var(--brand-soft); color: var(--brand); font-weight: 600; }
    .n { color: var(--muted); font-variant-numeric: tabular-nums; } .on .n { color: var(--brand); }
    .approvals { text-align: left; border: 1px solid var(--border); background: var(--surface); color: var(--text);
      border-radius: var(--radius); padding: 12px; display: grid; gap: 4px; }
    .approvals.has { border-color: var(--warm); background: var(--warm-soft); }
    .row { display: flex; justify-content: space-between; align-items: center; }
    .badge { background: var(--warm); color: #fff; border-radius: 999px; font-size: 12px; min-width: 20px; padding: 1px 6px;
      text-align: center; font-weight: 700; }
    small { color: var(--muted); }
    @media (max-width: 720px) {
      :host { flex-direction: row; align-items: center; padding: 8px 12px; border-right: 0; border-bottom: 1px solid var(--border);
        overflow-x: auto; overflow-y: hidden; }
      nav { display: flex; gap: 6px; } .label, .hint { display: none; } .top .toggle { display: none; } .new .lbl { display: none; }
      :host(.mini) .lbl, :host(.mini) .n { display: inline; } :host(.mini) nav { display: flex; } :host(.mini) .coll { width: auto; padding: 6px 12px; }
      .coll { width: auto; white-space: nowrap; gap: 8px; padding: 6px 12px; border: 1px solid var(--border); border-radius: 999px; }
      .approvals { flex: none; padding: 6px 12px; border-radius: 999px; } .approvals small { display: none; }
      .row { gap: 8px; }
    }`,
})
export class Sidebar {
  store = inject(Store);
  cats = CATEGORIES;
  icons: Record<string, string> = { all: '▦', food: '🍳', fitness: '🏋', travel: '📍', learning: '📘', lifestyle: '✨', other: '◇' };
  approvals = output<void>();
  showAll = signal(false);
  /** "14:05" today, "3 Dec" before. */
  when(iso: string) {
    const d = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z');
    return d.toDateString() === new Date().toDateString()
      ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : d.toLocaleDateString([], { day: 'numeric', month: 'short' });
  }
  summary() {
    const p = this.store.pending();
    if (!p.length) return 'Nothing waiting';
    const saves = p.filter(x => x.action === 'library.save').length;
    const colls = p.filter(x => x.action === 'library.collect').length;
    const dels = p.filter(x => x.action === 'library.soft_delete').length;
    const edits = p.filter(x => x.action === 'library.update').length;
    const other = p.length - saves - colls - dels - edits;
    return [saves && `${saves} save${saves > 1 ? 's' : ''}`, colls && `${colls} collection${colls > 1 ? 's' : ''}`,
            dels && `${dels} delete${dels > 1 ? 's' : ''}`, edits && `${edits} edit${edits > 1 ? 's' : ''}`,
            other && `${other} other`].filter(Boolean).join(' · ');
  }
}
