import { Component, HostListener, effect, inject, signal } from '@angular/core';
import { DatePipe, KeyValuePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../core/api.service';
import { Extracted, Item } from '../core/models';
import { Store } from '../core/store.service';

/** Right pane: the selected item's media, details, fields and text. On small screens it slides over. */
@Component({
  selector: 'mm-detail',
  imports: [DatePipe, KeyValuePipe, FormsModule],
  host: { '[class.open]': '!!store.selected()' },
  template: `
    @if (store.selected(); as it) {
      <div class="media">
        @if (it.kind === 'video') {
          <video [src]="store.mediaUrl(it.media)" [poster]="it.thumb ? store.mediaUrl(it.thumb) : ''" controls playsinline></video>
        } @else {
          <img [src]="store.mediaUrl(it.media)" [alt]="it.title" />
        }
        <button class="close" (click)="close()" aria-label="Close details">✕</button>
      </div>
      <div class="body">
        <h2>{{ it.title }}</h2>
        <p class="sub"><span class="chip">{{ it.category }}</span>
          {{ it.kind === 'video' ? 'video' : 'image' }}@if (it.created_at) { · saved {{ it.created_at | date:'d MMM' }} } · record {{ it.id }}</p>
        <div class="tabs" role="tablist">
          <button role="tab" [class.on]="tab() === 'summary'" (click)="tab.set('summary')">Summary</button>
          <button role="tab" [class.on]="tab() === 'fields'" (click)="tab.set('fields')">Fields</button>
          <button role="tab" [class.on]="tab() === 'text'" (click)="tab.set('text')">{{ it.kind === 'video' ? 'Transcript' : 'Text' }}</button>
        </div>
        @switch (tab()) {
          @case ('summary') {
            <dl>
              <dt>Category</dt><dd>{{ it.category }}</dd>
              <dt>Type</dt><dd>{{ it.kind }}</dd>
              <dt>Tags</dt><dd>@for (t of it.tags; track t) { <span class="chip">{{ t }}</span> } @empty { none }</dd>
              @if (it.text) { <dt>Note</dt><dd class="note">{{ it.text }}</dd> }
              @if (x()?.summary) { <dt>Summary</dt><dd>{{ x()!.summary }}</dd> }
              @if (it.confidence != null) { <dt>Confidence</dt><dd>{{ it.confidence }}</dd> }
              <dt>Record</dt><dd>{{ it.id }}</dd>
            </dl>
          }
          @case ('fields') {
            @if (x(); as e) {
              @if (e.status === 'ready' || e.status === 'local_ready') {
                @if (e.ingredients?.length) {
                  <h3>Ingredients</h3>
                  <ul>@for (g of e.ingredients; track $index) { <li>{{ g.quantity }} {{ g.name }}</li> }</ul>
                }
                @if (e.steps?.length) { <h3>Steps</h3><ol>@for (t of e.steps; track $index) { <li>{{ t }}</li> }</ol> }
                @if (e.key_points?.length) { <h3>Key points</h3><ul>@for (t of e.key_points; track $index) { <li>{{ t }}</li> }</ul> }
                @if (hasFields(e.fields)) {
                  <dl>@for (f of e.fields | keyvalue; track f.key) { <dt>{{ f.key.replaceAll('_', ' ') }}</dt><dd>{{ show(f.value) }}</dd> }</dl>
                }
                @if (!e.ingredients?.length && !e.steps?.length && !e.key_points?.length && !hasFields(e.fields)) {
                  <p class="none">Nothing structured was found in this file.</p>
                }
              } @else { <p class="none">{{ statusText(e) }}</p> }
            } @else { <p class="none">Loading…</p> }
          }
          @case ('text') {
            @if (x(); as e) {
              @if (e.passages?.length) {
                @for (p of e.passages; track $index) {
                  <p class="passage"><span class="chip">{{ kindLabel(p.kind) }}</span>
                    @if (p.timestamp) { <code>{{ p.timestamp }}</code> } {{ p.text }}</p>
                }
              } @else if (e.status === 'ready' || e.status === 'local_ready') {
                <p class="none">No speech or text was found in this file.</p>
              } @else { <p class="none">{{ statusText(e) }}</p> }
            } @else { <p class="none">Loading…</p> }
          }
        }
        @if (editing()) {
          <form class="edit" (ngSubmit)="propose(it)">
            <label>Title <input name="title" [(ngModel)]="form.title" required maxlength="120" /></label>
            <label>Category
              <select name="category" [(ngModel)]="form.category">
                @for (c of cats; track c) { <option [value]="c">{{ c }}</option> }
              </select>
            </label>
            <label>Tags <input name="tags" [(ngModel)]="form.tags" placeholder="comma separated" /></label>
            <label>Note <textarea name="text" rows="3" [(ngModel)]="form.text" maxlength="2000"></textarea></label>
            @if (editError()) { <p class="err">{{ editError() }}</p> }
            <div class="row">
              <button class="btn" type="submit" [disabled]="busy() || !form.title.trim()">Propose change</button>
              <button class="btn ghost" type="button" (click)="editing.set(false)">Cancel</button>
            </div>
          </form>
        } @else {
        <div class="actions">
          <button class="btn ghost" (click)="startEdit(it)" [disabled]="store.updatePending(it.id)"
                  title="Change title, category (move), tags or note; nothing changes until you approve it">Edit</button>
          <!-- Move: no separate backend action; moving to another category is done in Edit (category field). -->
          <!-- <button class="btn ghost" disabled>Move</button> -->
          <button class="btn danger" (click)="store.proposeDelete(it)" [disabled]="store.deletePending(it.id)"
                  title="Proposes the delete; nothing is removed until you approve it">Delete</button>
          <span class="needs">{{ store.deletePending(it.id) ? 'delete waiting in Approvals'
                                 : store.updatePending(it.id) ? 'edit waiting in Approvals' : 'needs approval' }}</span>
        </div>
        }
      </div>
    } @else {
      <p class="pick">Select an item to see its media, fields and text.</p>
    }`,
  styles: `
    :host { display: flex; flex-direction: column; overflow-y: auto; background: var(--surface); border-left: 1px solid var(--border); }
    .media { position: relative; background: var(--media-bg); }
    .media img, .media video { width: 100%; max-height: min(48vh, 520px); object-fit: contain; display: block; background: var(--media-bg); }
    .close { display: none; position: absolute; top: 8px; right: 8px; border: 0; width: 32px; height: 32px; border-radius: 50%;
      background: #0008; color: #fff; }
    .body { padding: 16px 18px 20px; display: grid; gap: 12px; }
    h2 { margin: 0; font-size: 17px; line-height: 1.3; }
    .sub { margin: 0; color: var(--muted); font-size: 13px; }
    .tabs { display: flex; gap: 18px; border-bottom: 1px solid var(--border); }
    .tabs button { border: 0; background: none; padding: 6px 0; color: var(--muted); border-bottom: 2px solid transparent; margin-bottom: -1px; }
    .tabs button.on { color: var(--text); font-weight: 600; border-bottom-color: var(--brand); }
    dl { display: grid; grid-template-columns: 110px 1fr; gap: 8px 12px; margin: 0; }
    dt { color: var(--muted); text-transform: capitalize; } dd { margin: 0; text-transform: none; }
    .text { margin: 0; white-space: pre-wrap; line-height: 1.55; }
    .none, .pick { color: var(--muted); margin: 0; }
    .pick { padding: 40px 24px; text-align: center; }
    .actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; padding-top: 4px; }
    .needs { color: var(--warm); font-size: 12.5px; margin-left: auto; }
    h3 { margin: 4px 0 0; font-size: 13px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
    ul, ol { margin: 0; padding-left: 20px; display: grid; gap: 4px; line-height: 1.45; }
    .note { white-space: pre-wrap; }
    .passage { margin: 0; line-height: 1.5; } .passage code { font-size: 12px; color: var(--muted); margin-right: 4px; }
    .edit { display: grid; gap: 10px; } .edit label { display: grid; gap: 4px; font-size: 13px; color: var(--muted); }
    .edit input, .edit select, .edit textarea { padding: 7px 9px; border: 1px solid var(--border); border-radius: 8px;
      background: var(--bg); color: var(--text); font: inherit; }
    .edit .row { display: flex; gap: 8px; } .err { color: var(--danger, #c2410c); margin: 0; font-size: 13px; }
    @media (max-width: 1100px) {
      :host { position: fixed; top: 0; right: 0; bottom: 0; width: min(420px, 100vw); z-index: 25; border-left: 1px solid var(--border);
        box-shadow: -8px 0 24px #0003; transform: translateX(100%); transition: transform .2s; }
      :host(.open) { transform: none; }
      .close { display: block; } .pick { display: none; }
    }`,
})
export class Detail {
  store = inject(Store);
  private api = inject(ApiService);
  tab = signal<'summary' | 'fields' | 'text'>('summary');
  /** The library's extraction for the selected item (null while loading). */
  x = signal<Extracted | null>(null);
  editing = signal(false);
  busy = signal(false);
  editError = signal<string | null>(null);
  cats = ['food', 'fitness', 'travel', 'learning', 'lifestyle', 'other'];
  form = { title: '', category: 'other', tags: '', text: '' };

  constructor() {
    effect(() => {                       // a new item is selected: reload its extraction, close the edit form
      const it = this.store.selected();
      this.editing.set(false);
      this.x.set(null);
      if (it) this.load(it.id);
    });
  }

  private async load(id: string) {
    try {
      const e = await firstValueFrom(this.api.extracted(id));
      if (this.store.selected()?.id === id) this.x.set(e);
    } catch { if (this.store.selected()?.id === id) this.x.set({ status: 'unavailable' }); }
  }

  startEdit(it: Item) {
    this.form = { title: it.title, category: it.category, tags: (it.tags ?? []).join(', '), text: it.text ?? '' };
    this.editError.set(null);
    this.editing.set(true);
  }

  async propose(it: Item) {
    this.busy.set(true);
    const err = await this.store.proposeUpdate(it, {
      title: this.form.title.trim(), category: this.form.category, text: this.form.text,
      tags: this.form.tags.split(',').map(t => t.trim()).filter(Boolean),
    });
    this.busy.set(false);
    this.editError.set(err);
    if (!err) this.editing.set(false);
  }

  statusText(e: Extracted) {
    return ({
      queued: 'Waiting to be processed. Fields and text appear once the library has read this file.',
      processing: 'Being processed now (speech, on-screen text, visual description).',
      failed: 'Processing failed' + (e.error ? `: ${e.error}` : '.') + ' It can be retried (POST /library/retry).',
      needs_key: 'Needs the OpenRouter key to finish processing.',
      not_in_library: 'This item is not in the agents\' library yet (it is added when the app starts).',
      agents_off: 'The agents are not loaded, so nothing has been extracted.',
    } as Record<string, string>)[e.status] ?? 'Extraction is not available right now.';
  }
  kindLabel(k: string) {
    return ({ spoken: 'speech', visible_text: 'on screen', visual: 'visual', provided_text: 'note' } as Record<string, string>)[k] ?? k;
  }
  close() { this.store.selected.set(null); }
  hasFields(f?: Record<string, unknown>) { return !!f && Object.keys(f).length > 0; }
  show(v: unknown) { return Array.isArray(v) ? v.join(', ') : typeof v === 'object' && v ? JSON.stringify(v) : String(v); }
  @HostListener('document:keydown.escape') esc() { this.close(); }
}
