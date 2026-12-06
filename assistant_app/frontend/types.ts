// Shapes of the AI Assistant API replies (assistant_app/backend/router.py).

export interface DataUsed {
  tool: string;
  period: string | null;
  branch: string | null;
}

export interface AskInput {
  question: string;
  conversation_id?: string | null;
}

export interface AskReply {
  id: string;
  conversation_id: string;
  answer: string;
  tools_used: DataUsed[];
  provider: string | null;
  remaining_this_month: number;
}

export interface HistoryMessage {
  id: string;
  question: string;
  answer: string | null;
  status: "ok" | "error" | "limit";
  tools_used: DataUsed[];
  provider: string | null;
  created_at: string;
}

export interface History {
  conversation_id: string | null;
  messages: HistoryMessage[];
}

export interface Usage {
  used: number;
  limit: number;
  remaining: number;
  resets_on: string;
  configured: boolean;
}
