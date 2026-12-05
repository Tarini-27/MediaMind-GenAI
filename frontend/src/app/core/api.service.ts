import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { AskResult, ChatSummary, Collection, Extracted, Item, ItemChanges, Proposal, ProposeResult } from './models';

/** Thin typed wrapper over the FastAPI endpoints. `/api` is proxied (dev) or reverse-proxied (nginx). */
@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  // No user_id is sent: the server takes the user from the HttpOnly session cookie, which the browser adds itself.

  /** Grafana (docker compose --profile monitoring): the traces dashboard opened on one run. */
  traceUrl(runId: string, traceId?: string | null): string {
    const t = traceId ? `&var-trace_id=${encodeURIComponent(traceId)}` : '';   // opens the waterfall and its content directly
    return `http://${location.hostname}:3000/d/mediamind-traces/mediamind-traces?var-run_id=${encodeURIComponent(runId)}${t}`;
  }

  mediaUrl(name: string): string {
    return `/api/media/${encodeURIComponent(name)}`;
  }

  /** Owner-only preview of a file that is still waiting for approval (videos return their thumbnail). */
  previewUrl(proposalId: string): string {
    return `/api/uploads/${proposalId}/preview`;
  }

  me() { return this.http.get<{ user_id: string; login: boolean }>('/api/auth/me'); }
  login(username: string, password: string) {
    return this.http.post<{ user_id: string }>('/api/auth/login', { username, password });
  }
  signup(username: string, password: string) {
    return this.http.post<{ user_id: string }>('/api/auth/signup', { username, password });
  }
  logout() { return this.http.post('/api/auth/logout', {}); }

  /** Recent searches, newest first, starting with or containing what is typed. */
  history(q: string) { return this.http.get<string[]>('/api/history', { params: { q } }); }
  clearHistory() { return this.http.delete('/api/history'); }

  /** Speak a question: transcribed (and translated to English if needed) on our own server. */
  transcribe(audio: Blob) {
    const form = new FormData();
    const ext = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'm4a' : 'webm';
    form.append('audio', audio, `question.${ext}`);
    return this.http.post<{ text: string; language: string; language_name: string; english: string }>('/api/voice/transcribe', form);
  }

  /** Past chats, newest first. */
  chats() { return this.http.get<ChatSummary[]>('/api/chats'); }
  /** A past chat's answer, from its trace (the agents are not asked again). */
  chat(id: number) { return this.http.get<AskResult>(`/api/chats/${id}`); }
  deleteChat(id: number) { return this.http.delete(`/api/chats/${id}`); }

  /** Live items per category (and 'all'), for the side nav. */
  counts() { return this.http.get<Record<string, number>>('/api/items/counts'); }

  items(category: string) {
    return this.http.get<Item[]>('/api/items', { params: { category } });
  }

  collectionItems(collectionId: string) {
    return this.http.get<Item[]>('/api/items', { params: { collection: collectionId } });
  }

  collections() {
    return this.http.get<Collection[]>('/api/collections');
  }

  /** A proposal only: the item stays until a person approves the delete. */
  proposeDelete(itemId: string) {
    return this.http.post<ProposeResult>(`/api/items/${encodeURIComponent(itemId)}/delete`, {});
  }

  /** A proposal only: the item changes only after a person approves the exact new values. */
  proposeUpdate(itemId: string, changes: ItemChanges) {
    return this.http.post<ProposeResult>(`/api/items/${encodeURIComponent(itemId)}/update`, changes);
  }

  /** What the agents' library extracted from the item's file (summary, fields, transcript, on-screen text). */
  extracted(itemId: string) {
    return this.http.get<Extracted>(`/api/items/${encodeURIComponent(itemId)}/extracted`);
  }

  /** A proposal only: nothing is created until a person approves it. */
  proposeCollection(name: string, itemIds: string[]) {
    return this.http.post<ProposeResult>('/api/collections/propose', { name, item_ids: itemIds });
  }

  /** A new question, or a follow-up when conversationId is given (the agents then see the earlier turns). */
  ask(question: string, conversationId?: string | null) {
    return this.http.post<AskResult>('/api/ask', conversationId ? { question, conversation_id: conversationId } : { question });
  }

  approvals() {
    return this.http.get<Proposal[]>('/api/approvals');
  }

  propose(file: File, title: string, category: string) {
    return this.http.post<ProposeResult>('/api/uploads/propose', {
      filename: file.name,
      content_type: file.type || 'application/octet-stream',
      size_bytes: file.size,
      title,
      category,
    });
  }

  uploadBlob(proposalId: string, file: File) {
    return this.http.post(`/api/uploads/${proposalId}/blob`, file, {
      headers: { 'Content-Type': file.type || 'application/octet-stream' },
    });
  }

  approve(id: string) {
    return this.http.post<{ status: string; record: Item }>(`/api/approvals/${id}/approve`, {});
  }

  edit(id: string, payload: Partial<Proposal['payload']>) {
    return this.http.post<{ status: string; hash: string; payload: Proposal['payload'] }>(
      `/api/approvals/${id}/edit`, { payload });
  }

  reject(id: string) {
    return this.http.post(`/api/approvals/${id}/reject`, {});
  }
}
