export type Category = 'all' | 'food' | 'fitness' | 'travel' | 'learning' | 'lifestyle' | 'other';

export interface Item {
  id: string;
  user_id: string;
  media: string;
  title: string;
  category: string;
  kind: 'image' | 'video';
  thumb: string | null;     // thumbnail file for videos
  tags: string[];
  text: string;                       // the user's own note (editable); extracted text is in GET /items/{id}/extracted
  fields?: Record<string, unknown>;   // schema-guided extraction (empty until the agents exist)
  confidence?: number | null;
  created_at?: string;
}

export interface AskResult {
  answer: string;
  citations: string[];
  records: Item[];
  blocked: string | null;
  /** The traced run behind this answer (Grafana: MediaMind traces dashboard, Run ID box). */
  run_id?: string;
  /** Its OpenTelemetry trace in Tempo (null when tracing is off). */
  trace_id?: string | null;
  /** The agents' library: how many saved files are queued, processing, ready or failed. */
  library?: Record<string, number>;
  /** The agents' answer, claim by claim: each cites our items and quotes the evidence it rests on. */
  claims?: Claim[];
  /** What the question asked for that the saves don't contain. */
  unknowns?: string[];
  /** Set when reopened from the chat history. */
  query?: string;
  chat_id?: number;
  asked_at?: string;
  /** The conversation this answer belongs to; send it back with a follow-up question. */
  conversation_id?: string | null;
  /** Reopened chats: every turn of the conversation, oldest first. */
  turns?: AskResult[];
  /** Notes from the agents and guardrails, e.g. "Some saved text was quarantined by the guardrail." */
  warnings?: string[];
}

export interface Claim {
  text: string;
  type: 'fact' | 'suggestion' | string;   // suggestion = the agents' own arrangement (a plan, an itinerary)
  section?: string | null;                 // e.g. "Day 1 · Morning"
  citations: string[];                     // our item ids
  quotes: { text: string; kind?: string; timestamp?: string }[];
  /** exact_source_quote | model_checked_not_guaranteed | suggestion_model_checked | suggestion_cited_sources */
  verification?: string | null;
}

export interface Proposal {
  id: string;
  action: string;
  payload: {
    user_id: string;
    // library.save (an upload)
    title?: string; category?: string; media?: string;
    kind?: 'image' | 'video'; duration_s?: number; original_name?: string; sha256?: string;
    // library.collect (group items into a named collection)
    name?: string; item_ids?: string[]; item_titles?: string[]; existing?: boolean;
    // library.soft_delete (hide one item; recoverable)
    item_id?: string; thumb?: string | null;
    // library.update (edit title, category = move, tags, note): new values above, old ones here
    tags?: string[]; text?: string;
    before?: { title: string; category: string; tags: string[]; text: string };
  };
  hash: string;
}

export interface Collection {
  id: string;
  name: string;
  count: number;
}

export interface ProposeResult {
  proposal_id: string;
  hash: string;
  payload: Proposal['payload'];
  status: string;
}

/** What the agents' library extracted from an item's file (GET /items/{id}/extracted). */
export interface Extracted {
  status: string;                 // ready | queued | processing | failed | needs_key | not_in_library | ...
  error?: string | null;
  summary?: string;
  ingredients?: { name: string; quantity: string }[];
  steps?: string[];
  key_points?: string[];
  fields?: Record<string, unknown>;
  passages?: { kind: 'spoken' | 'visible_text' | 'visual' | 'provided_text'; text: string; timestamp: string }[];
  warnings?: string[];
}

/** The fields a user can change on a saved item (each change is a proposal). */
export interface ItemChanges { title?: string; category?: string; tags?: string[]; text?: string; }

/** One past chat in the side menu (GET /chats). */
export interface ChatSummary { id: number; query: string; run_id: string | null; created_at: string;
  conversation_id?: string | null; turns?: number; }

/** One question and its answer in a conversation on the results page. */
export interface Turn { question: string; result: AskResult; }
