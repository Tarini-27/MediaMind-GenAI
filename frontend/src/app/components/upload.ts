import { Component, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Store } from '../core/store.service';

/** One file waiting to be proposed: its own title and category, and an error if the server refused it. */
interface Pick { file: File; url: string; video: boolean; title: string; category: string; error?: string; }

/** Upload up to MAX files at once. Each becomes its own save proposal; the approval popups then come one by one. */
@Component({
  selector: 'mm-upload',
  imports: [FormsModule],
  template: `
    @if (open()) {
      <div class="scrim" (click)="close()">
        <form (click)="$event.stopPropagation()" (ngSubmit)="submit()" role="dialog" aria-label="Upload">
          <h2>Add to MediaMind <small>up to {{ max }} at a time</small></h2>
          @if (files().length < max) {
            <label class="drop" [class.small]="files().length">
              <span>{{ files().length ? '+ Add another (' + (max - files().length) + ' left)' : 'Choose up to ' + max + ' photos, screenshots or short videos' }}</span>
              <input type="file" multiple accept="image/png,image/jpeg,image/webp,video/mp4,video/webm" (change)="pick($event)" hidden />
            </label>
          }
          @for (f of files(); track f.url; let i = $index) {
            <div class="file" [class.bad]="f.error">
              <span class="thumb">
                @if (f.video) { <video [src]="f.url" muted playsinline></video><span class="play">▶</span> }
                @else { <img [src]="f.url" alt="" /> }
              </span>
              <div class="fields">
                <input [name]="'t' + i" [(ngModel)]="f.title" [placeholder]="f.file.name" aria-label="Title" />
                <select [name]="'c' + i" [(ngModel)]="f.category" aria-label="Category">
                  @for (c of cats; track c) { <option [value]="c">{{ c }}</option> }
                </select>
                @if (f.error) { <p class="err">{{ f.error }}</p> }
              </div>
              <button type="button" class="x" (click)="remove(i)" [attr.aria-label]="'Remove ' + f.file.name">✕</button>
            </div>
          }
          @if (note()) { <p class="note">{{ note() }}</p> }
          <p class="hint">Each file goes to your approval queue first. Nothing is saved until you approve it.</p>
          <div class="row">
            <button type="button" class="btn ghost" (click)="close()">Cancel</button>
            <button class="btn" [disabled]="!files().length || busy()">
              {{ busy() ? 'Uploading…' : files().length > 1 ? 'Propose ' + files().length + ' saves' : 'Propose save' }}</button>
          </div>
        </form>
      </div>
    }`,
  styles: `
    .scrim { position: fixed; inset: 0; background: #000b; z-index: 30; display: grid; place-items: center; padding: 16px; }
    form { background: var(--surface); border-radius: 14px; padding: 20px; width: min(480px, 100%); display: grid; gap: 12px;
      max-height: calc(100vh - 32px); overflow-y: auto; }
    h2 { margin: 0; font-size: 18px; } h2 small { font-size: 12.5px; font-weight: 400; color: var(--muted); margin-left: 6px; }
    .drop { border: 2px dashed var(--border); border-radius: var(--radius); min-height: 130px; display: grid; place-items: center;
      color: var(--muted); cursor: pointer; text-align: center; padding: 10px; }
    .drop.small { min-height: 0; padding: 10px; font-size: 14px; }
    .drop:hover { border-color: var(--brand); color: var(--brand); }
    .file { display: grid; grid-template-columns: 72px 1fr auto; gap: 10px; align-items: start; padding: 8px;
      border: 1px solid var(--border); border-radius: 10px; }
    .file.bad { border-color: var(--danger); }
    .thumb { position: relative; width: 72px; height: 72px; border-radius: 8px; overflow: hidden; background: var(--bg); }
    .thumb img, .thumb video { width: 100%; height: 100%; object-fit: cover; }
    .play { position: absolute; inset: 0; display: grid; place-items: center; color: #fff; text-shadow: 0 1px 4px #000; }
    .fields { display: grid; gap: 6px; min-width: 0; }
    input:not([hidden]), select { padding: 7px 9px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg); min-width: 0; }
    .x { border: 0; background: none; color: var(--muted); cursor: pointer; font-size: 15px; padding: 4px; }
    .row { display: flex; justify-content: flex-end; gap: 8px; }
    .hint, .note { color: var(--muted); font-size: 13px; margin: 0; } .note { color: var(--warm); }
    .err { color: var(--danger); margin: 0; font-size: 12.5px; }`,
})
export class Upload {
  store = inject(Store);
  open = input.required<boolean>();
  closed = output<void>();
  readonly max = 3;
  cats = ['food', 'fitness', 'travel', 'learning', 'lifestyle', 'other'];
  files = signal<Pick[]>([]);
  note = signal<string | null>(null);
  busy = signal(false);
  private proposed: string[] = [];                       // accepted while others still need fixing

  pick(e: Event) {
    const el = e.target as HTMLInputElement;
    const chosen = Array.from(el.files ?? []);
    el.value = '';                                       // choosing the same file again still fires (change)
    const room = this.max - this.files().length;
    this.note.set(chosen.length > room ? `Up to ${this.max} files at a time: the first ${room} ${room === 1 ? 'was' : 'were'} added.` : null);
    const added = chosen.slice(0, room).map(file => {
      const video = file.type.startsWith('video/');
      return { file, url: URL.createObjectURL(file), video, title: '', category: video ? 'fitness' : 'food' };
    });
    this.files.update(list => [...list, ...added]);
  }

  remove(i: number) {
    URL.revokeObjectURL(this.files()[i].url);
    this.files.update(list => list.filter((_, k) => k !== i));
    this.note.set(null);
  }

  /** Propose each file in turn. Accepted ones leave the list; refused ones stay with the reason, to fix or remove. */
  async submit() {
    if (!this.files().length) return;
    this.busy.set(true);
    const left: Pick[] = [];
    for (const f of this.files()) {
      const r = await this.store.upload(f.file, f.title, f.category, false);
      if (r.error) left.push({ ...f, error: r.error });
      else { this.proposed.push(r.id!); URL.revokeObjectURL(f.url); }
    }
    this.busy.set(false);
    this.files.set(left);
    if (!left.length) this.close();                      // the approval popups open once this dialog closes
  }

  close() {
    this.files().forEach(f => URL.revokeObjectURL(f.url));
    this.files.set([]); this.note.set(null);
    this.closed.emit();
    if (this.proposed.length) { this.store.reviewUploads(this.proposed); this.proposed = []; }   // one popup per file
  }
}
