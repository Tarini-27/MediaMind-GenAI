import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { ApiService } from './api.service';
import { Session } from './session.service';
import { AskResult, Category, ChatSummary, Collection, Item, ItemChanges, Proposal, Turn } from './models';

export const CATEGORIES: { id: Category; label: string }[] = [
  { id: 'all', label: 'All items' },
  { id: 'food', label: 'Food' },
  { id: 'fitness', label: 'Fitness' },
  { id: 'travel', label: 'Travel' },
  { id: 'learning', label: 'Learning' },
  { id: 'lifestyle', label: 'Lifestyle' },
  { id: 'other', label: 'Other' },
];

function readNum(key: string, fallback: number, min = 320): number {
  try {
    const raw = localStorage.getItem(key);
    const n = Number(raw);
    return raw !== null && Number.isFinite(n) && n >= min ? n : fallback;
  } catch { return fallback; }
}

function readFlag(key: string): boolean {
  try { return localStorage.getItem(key) === '1'; } catch { return false; }
}

/** Single source of UI state (signals). Components read signals and call methods; no component talks to HTTP. */
@Injectable({ providedIn: 'root' })
export class Store {
  private api = inject(ApiService);
  readonly session = inject(Session);
  readonly history = signal<string[]>([]);           // recent searches, for suggestions under the search box

  readonly category = signal<Category>('all');
  /** Home (chat-style landing page) until the user searches or opens a category or collection. */
  readonly home = signal(true);
  /** Items of the open category, loaded only when it is opened (the home page loads none). */
  readonly browseItems = signal<Item[]>([]);
  readonly countsData = signal<Record<string, number>>({});
  /** A category has been opened (so clearing a search returns there, not to home). */
  readonly browsing = signal(false);
  /** Past chats for the side menu, and the one on screen. */
  readonly chats = signal<ChatSummary[]>([]);
  readonly activeChat = signal<number | null>(null);
  /** Width of the item panel on the right (px); dragged by the user, remembered in this browser. */
  readonly detailWidth = signal(readNum('mm.detailWidth', 440));
  /** Width of the left menu (px) when expanded; dragged by the user, remembered in this browser. */
  readonly navWidth = signal(readNum('mm.navWidth', 220, 180));
  /** Side nav collapsed to icons; remembered in this browser. */
  readonly navCollapsed = signal(readFlag('mm.navCollapsed'));
  readonly collections = signal<Collection[]>([]);    // the user's own named collections
  readonly collection = signal<Collection | null>(null);   // set while one is open
  readonly collectionItems = signal<Item[]>([]);
  readonly answer = signal<AskResult | null>(null);   // the latest answer, set while a search is active
  /** The conversation on the results page: each question and its answer, oldest first. */
  readonly turns = signal<Turn[]>([]);
  readonly conversationId = signal<string | null>(null);
  /** A follow-up question being answered right now (shown as a bubble until the answer arrives). */
  readonly pending_q = signal<string | null>(null);
  readonly query = signal('');
  readonly pending = signal<Proposal[]>([]);
  readonly selected = signal<Item | null>(null);      // shown in the detail pane
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly toast = signal<string | null>(null);

  /** Items in the open category or collection. */
  readonly items = computed(() => (this.collection() ? this.collectionItems() : this.browseItems()));
  /** Count per category, for the side nav (from GET /items/counts, not from loading every item). */
  readonly counts = computed(() => this.countsData());
  /** What the middle pane shows: search hits while searching, otherwise the chosen collection. */
  readonly visible = computed(() => (this.answer() ? this.answer()!.records : this.items()));

  mediaUrl = (name: string) => this.api.mediaUrl(name);
  traceUrl = (runId: string, traceId?: string | null) => this.api.traceUrl(runId, traceId);
  previewUrl = (proposalId: string) => this.api.previewUrl(proposalId);
  /** Card image: the thumbnail for videos, the file itself for images. */
  tileUrl = (it: Item) => this.api.mediaUrl(it.kind === 'video' && it.thumb ? it.thumb : it.media);

  /** Check the session cookie; load the library only when logged in. */
  async init() {
    try {
      const me = await firstValueFrom(this.api.me());
      this.session.loginEnabled.set(me.login);
      this.session.me.set(me.user_id);
    } catch {
      this.session.me.set(null);
      return;
    }
    // Home page: only small things at login. Items load when a category or collection is opened.
    await Promise.all([this.loadCounts(), this.loadApprovals(), this.loadCollections(), this.loadHistory(), this.loadChats()]);
  }

  /** Returns an error message, or null on success. */
  async login(username: string, password: string, isNew: boolean): Promise<string | null> {
    try {
      await firstValueFrom(isNew ? this.api.signup(username, password) : this.api.login(username, password));
    } catch (e: any) {
      const d = e?.error?.detail;
      return typeof d === 'string' ? d : (e?.status === 0 ? 'The server is not reachable' : 'Could not log in');
    }
    this.reset();
    await this.init();
    return null;
  }

  async logout() {
    try { await firstValueFrom(this.api.logout()); } catch { /* cookie is cleared server-side if reachable */ }
    this.reset();
    this.session.me.set(null);
  }

  /** Forget everything of the previous user. */
  private reset() {
    this.browseItems.set([]); this.countsData.set({}); this.home.set(true); this.browsing.set(false); this.chats.set([]); this.activeChat.set(null); this.collections.set([]); this.collection.set(null); this.collectionItems.set([]);
    this.answer.set(null); this.query.set(''); this.pending.set([]); this.selected.set(null);
    this.turns.set([]); this.conversationId.set(null); this.pending_q.set(null);
    this.history.set([]); this.focus.set(null); this.category.set('all');
  }

  async loadHistory(q = '') {
    try { this.history.set(await firstValueFrom(this.api.history(q))); } catch { /* suggestions are optional */ }
  }

  async clearHistory() {
    try {
      await firstValueFrom(this.api.clearHistory());
      this.history.set([]); this.chats.set([]); this.activeChat.set(null);
    } catch { this.notify('Could not clear history'); }
  }

  async loadChats() {
    try { this.chats.set(await firstValueFrom(this.api.chats())); } catch { /* the side menu just shows none */ }
  }

  /** Reopen a past chat: its saved answer and citations, without asking the agents again. */
  async openChat(c: ChatSummary) {
    this.loading.set(true);
    try {
      const a = await firstValueFrom(this.api.chat(c.id));
      this.browsing.set(false);
      this.collection.set(null);
      this.home.set(false);
      this.query.set(c.query);
      this.setTurns((a.turns?.length ? a.turns : [a]).map(t => ({ question: t.query ?? c.query, result: t })));
      this.conversationId.set(a.conversation_id ?? null);
      this.activeChat.set(c.id);
      this.selected.set(this.answer()?.records[0] ?? null);
    } catch (e: any) {
      if (e?.status === 410) { this.loading.set(false); return this.search(c.query); }   // trace gone: ask again
      this.notify('Could not open that chat');
    } finally {
      this.loading.set(false);
    }
  }

  async deleteChat(c: ChatSummary) {
    try {
      await firstValueFrom(this.api.deleteChat(c.id));
      this.chats.update(list => list.filter(x => x.id !== c.id));
      if (this.activeChat() === c.id) this.goHome();
      void this.loadHistory();
    } catch { this.notify('Could not delete that chat'); }
  }

  setNavWidth(px: number) {
    const w = Math.round(Math.min(Math.max(px, 180), Math.min(420, window.innerWidth * 0.35)));
    this.navWidth.set(w);
    try { localStorage.setItem('mm.navWidth', String(w)); } catch { /* storage is optional */ }
  }

  setDetailWidth(px: number) {
    const w = Math.round(Math.min(Math.max(px, 320), Math.max(320, Math.min(900, window.innerWidth * 0.6))));
    this.detailWidth.set(w);
    try { localStorage.setItem('mm.detailWidth', String(w)); } catch { /* storage is optional */ }
  }

  async loadCollections() {
    try {
      this.collections.set(await firstValueFrom(this.api.collections()));
    } catch { /* surfaced by loadItems */ }
  }

  async openCollection(c: Collection) {
    this.clearSearch();
    this.home.set(false);
    this.collection.set(c);
    this.collectionItems.set(await firstValueFrom(this.api.collectionItems(c.id)));
  }

  /** Back to the home page (the "New search" button and the logo). */
  goHome() {
    this.activeChat.set(null);
    this.browsing.set(false);
    this.collection.set(null);
    this.clearSearch();
    this.selected.set(null);
    this.home.set(true);
  }

  toggleNav() {
    this.navCollapsed.update(v => !v);
    try { localStorage.setItem('mm.navCollapsed', this.navCollapsed() ? '1' : '0'); } catch { /* storage is optional */ }
  }

  async loadCounts() {
    try {
      this.countsData.set(await firstValueFrom(this.api.counts()));
      this.error.set(null);
    } catch {
      this.error.set('Cannot reach the API. Is the backend running on port 8000?');
    }
  }

  /** The proposal just made by the user: shown at once as a popup, so approving doesn't need a trip to the drawer. */
  readonly focus = signal<string | null>(null);
  readonly focused = computed(() => this.pending().find(p => p.id === this.focus()) ?? null);
  /** Close the popup; the proposal stays in the Approvals queue. */
  later() { this.focus.set(null); this.batch = []; }

  /** True while a delete for this item is waiting in Approvals (so the button isn't pressed twice). */
  deletePending = (id: string) => this.pending().some(p => p.action === 'library.soft_delete' && p.payload.item_id === id);

  /** True while an edit for this item is waiting in Approvals. */
  updatePending = (id: string) => this.pending().some(p => p.action === 'library.update' && p.payload.item_id === id);

  /** Propose new values for an item; the approval popup shows before and after. Returns an error or null. */
  async proposeUpdate(it: Item, changes: ItemChanges): Promise<string | null> {
    try {
      const r = await firstValueFrom(this.api.proposeUpdate(it.id, changes));
      await this.loadApprovals();
      this.focus.set(r.proposal_id);
      return null;
    } catch (e: any) {
      return e?.error?.detail ?? 'Could not propose the change';
    }
  }

  async proposeDelete(it: Item) {
    try {
      const r = await firstValueFrom(this.api.proposeDelete(it.id));
      await this.loadApprovals();
      this.focus.set(r.proposal_id);
    } catch (e: any) {
      this.notify(e?.error?.detail ?? 'Could not propose the delete');
    }
  }

  /** Propose saving the current search results as a collection named after the question. */
  /** Save one turn's cited results as a collection named after its question (the latest turn by default). */
  async saveResultsAsCollection(turn?: Turn) {
    const t = turn ?? this.turns()[this.turns().length - 1];
    if (!t?.result.records.length) return;
    try {
      const r = await firstValueFrom(this.api.proposeCollection(t.question, t.result.records.map(r => r.id)));
      await this.loadApprovals();
      this.focus.set(r.proposal_id);
    } catch (e: any) {
      this.notify(e?.error?.detail ?? 'Could not propose the collection');
    }
  }

  /** Refresh after a write: the counts always, the open category's items only if one is open. */
  async loadItems() {
    await this.loadCounts();
    if (this.home() || this.collection()) return;
    try {
      this.browseItems.set(await firstValueFrom(this.api.items(this.category())));
    } catch {
      this.error.set('Cannot reach the API. Is the backend running on port 8000?');
    }
  }

  async loadApprovals() {
    try {
      this.pending.set(await firstValueFrom(this.api.approvals()));
    } catch { /* surfaced by loadItems */ }
  }

  setCategory(c: Category) {
    this.browsing.set(true);
    this.category.set(c);
    this.collection.set(null);
    this.clearSearch();
    this.home.set(false);
    this.browseItems.set([]);
    void this.loadItems();
  }

  private setTurns(t: Turn[]) {
    this.turns.set(t);
    this.answer.set(t.length ? t[t.length - 1].result : null);
  }

  /** Apply a change to the cited items of every turn (after an edit or delete is approved). */
  private mapRecords(fn: (rs: Item[]) => Item[]) {
    this.setTurns(this.turns().map(t => ({ ...t, result: { ...t.result, records: fn(t.result.records) } })));
  }

  /** A new question from the Ask bar: starts a new conversation. */
  async search(q: string) {
    this.query.set(q);
    if (!q.trim()) return this.clearSearch();
    this.loading.set(true);
    try {
      const a = await firstValueFrom(this.api.ask(q));
      this.home.set(false);
      this.collection.set(null);
      this.setTurns([{ question: q, result: a }]);
      this.conversationId.set(a.conversation_id ?? null);
      await this.loadChats();
      this.activeChat.set(this.chats().find(c => c.conversation_id && c.conversation_id === a.conversation_id)?.id ?? null);
      this.selected.set(a.records[0] ?? null);      // best match opens in the detail pane
      void this.loadHistory();
    } catch {
      this.notify('Search failed');
    } finally {
      this.loading.set(false);
    }
  }

  /** A follow-up from the box under the results: same conversation, so "the second one" or "what about oats?" work. */
  async followUp(q: string) {
    const cid = this.conversationId();
    if (!q.trim()) return;
    if (!cid) return this.search(q);
    this.pending_q.set(q);
    this.loading.set(true);
    try {
      const a = await firstValueFrom(this.api.ask(q, cid));
      this.setTurns([...this.turns(), { question: q, result: a }]);
      this.selected.set(a.records[0] ?? this.selected());
      void this.loadChats();
    } catch {
      this.notify('Follow-up failed');
    } finally {
      this.pending_q.set(null);
      this.loading.set(false);
    }
  }

  clearSearch() {
    this.query.set('');
    this.setTurns([]);
    this.conversationId.set(null);
    if (!this.browsing() && !this.collection()) this.home.set(true);
  }

  // ---- approvals
  /** Propose saving one file. With focus (default) its approval popup opens at once; a batch opens them afterwards. */
  async upload(file: File, title: string, category: string, focus = true): Promise<{ id?: string; error?: string }> {
    try {
      const p = await firstValueFrom(this.api.propose(file, title || file.name, category));
      try {
        await firstValueFrom(this.api.uploadBlob(p.proposal_id, file));
      } finally {
        await this.loadApprovals();   // a refused file is removed from the queue server-side
      }
      if (focus) this.focus.set(p.proposal_id);
      return { id: p.proposal_id };
    } catch (e: any) {
      return { error: e?.error?.detail ?? 'Upload failed' };
    }
  }

  /** Several uploads at once: show their approval popups one after another. "Decide later" stops the sequence. */
  private batch: string[] = [];
  reviewUploads(ids: string[]) {
    this.batch = [...ids];
    this.nextInBatch();
  }
  private nextInBatch(done?: string) {
    this.batch = this.batch.filter(id => id !== done && this.pending().some(p => p.id === id));
    this.focus.set(this.batch[0] ?? null);
  }

  async approve(p: Proposal) {
    const batch = this.batch;
    this.later();
    try {
      const res: any = await firstValueFrom(this.api.approve(p.id));
      this.notify({ 'library.collect': 'Collection saved', 'library.soft_delete': 'Deleted', 'library.update': 'Updated' }[p.action]
                  ?? 'Saved to your library');
      if (p.action === 'library.update' && res?.record) {
        const rec: Item = res.record;
        if (this.selected()?.id === rec.id) this.selected.set(rec);
        this.mapRecords(rs => rs.map(r => r.id === rec.id ? rec : r));
      }
      if (p.action === 'library.soft_delete') {
        const gone = p.payload.item_id;
        if (this.selected()?.id === gone) this.selected.set(null);
        this.mapRecords(rs => rs.filter(r => r.id !== gone));
      }
      await Promise.all([this.loadApprovals(), this.loadItems(), this.loadCollections()]);
      const open = this.collection();
      if (open) await this.openCollection(this.collections().find(c => c.id === open.id) ?? open);
      if (batch.length) { this.batch = batch; this.nextInBatch(p.id); }   // next upload's popup
    } catch (e: any) {
      this.notify(e?.error?.detail ?? 'Approval failed');
      await this.loadApprovals();
    }
  }

  /** Editing changes the payload hash, so any earlier approval is void and the item stays pending. */
  async edit(p: Proposal, value: string) {
    const field = p.action === 'library.collect' ? 'name' : 'title';
    await firstValueFrom(this.api.edit(p.id, { ...p.payload, [field]: value }));
    this.notify('Edited. Earlier approval is void; approve the new version.');
    await this.loadApprovals();
  }

  async reject(p: Proposal) {
    const batch = this.batch;
    if (this.focus() === p.id) this.later();
    await firstValueFrom(this.api.reject(p.id));
    this.notify('Rejected, nothing saved');
    await this.loadApprovals();
    if (batch.length) { this.batch = batch; this.nextInBatch(p.id); }
  }

  notify(msg: string) {
    this.toast.set(msg);
    setTimeout(() => this.toast.set(null), 3500);
  }
}
