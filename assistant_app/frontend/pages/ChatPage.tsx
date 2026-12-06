import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  Alert,
  Badge,
  Button,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Spinner,
  errorText,
} from "@shared/index";

import {
  isForbidden,
  isLimitReached,
  isUnavailable,
  useAsk,
  useLatestChat,
  useSuggestedQuestions,
  useUsage,
} from "../api";
import { Markdown } from "../components/Markdown";
import { dataUsedText } from "../format";
import { assistantApp } from "../routes";
import type { DataUsed, HistoryMessage } from "../types";

type ProblemKind = "limit" | "unavailable" | "forbidden" | "other";

interface Entry {
  key: string;
  question: string;
  answer: string | null;
  dataUsed: DataUsed[];
  pending: boolean;
  problem: { kind: ProblemKind; message: string } | null;
}

const MAX_QUESTION = 500;

function fromHistory(messages: HistoryMessage[]): Entry[] {
  return messages.map((m) => ({
    key: m.id,
    question: m.question,
    answer: m.answer,
    dataUsed: m.tools_used,
    pending: false,
    problem:
      m.status === "ok"
        ? null
        : {
            kind: m.status === "limit" ? "limit" : "other",
            message: "This question was not answered.",
          },
  }));
}

function problemOf(error: unknown): { kind: ProblemKind; message: string } {
  const message = errorText(error);
  if (isLimitReached(error)) return { kind: "limit", message };
  if (isUnavailable(error)) return { kind: "unavailable", message };
  if (isForbidden(error)) return { kind: "forbidden", message };
  return { kind: "other", message };
}

function DataUsedNote({ items }: { items: DataUsed[] }) {
  if (items.length === 0) return null;
  return (
    <p className="mt-2 border-t border-slate-100 pt-2 text-xs text-slate-500">
      Data used: {items.map(dataUsedText).join("; ")}
    </p>
  );
}

function ChatEntry({ entry }: { entry: Entry }) {
  return (
    <li className="space-y-2">
      <div className="flex justify-end">
        <p
          dir="auto"
          className="max-w-[85%] rounded-lg bg-brand-600 px-4 py-2 text-sm whitespace-pre-wrap text-white"
        >
          {entry.question}
        </p>
      </div>
      <div className="flex justify-start">
        <div className="max-w-[85%] rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm">
          {entry.pending && (
            <span className="flex items-center gap-2 text-sm text-slate-500">
              <span className="text-brand-600">
                <Spinner size="sm" />
              </span>
              Thinking...
            </span>
          )}
          {entry.answer && <Markdown text={entry.answer} />}
          {entry.problem && (
            <Alert tone={entry.problem.kind === "other" ? "error" : "warning"}>
              {entry.problem.message}
            </Alert>
          )}
          <DataUsedNote items={entry.dataUsed} />
        </div>
      </div>
    </li>
  );
}

function Suggestions({ onPick, disabled }: { onPick: (q: string) => void; disabled: boolean }) {
  const suggestions = useSuggestedQuestions();
  if (!suggestions.data?.length) return null;
  return (
    <div role="group" aria-label="Suggested questions" className="flex flex-wrap gap-2">
      {suggestions.data.map((question) => (
        <button
          key={question}
          type="button"
          dir="auto"
          disabled={disabled}
          onClick={() => onPick(question)}
          className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm text-slate-700 transition hover:border-brand-500 hover:text-brand-700 disabled:opacity-60"
        >
          {question}
        </button>
      ))}
    </div>
  );
}

/** The AI Assistant chat: questions, answers with the data used, and the monthly limit. */
export default function ChatPage() {
  const usage = useUsage();
  const latest = useLatestChat();
  const ask = useAsk();
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [conversationId, setConversationId] = useState<string | null | undefined>(undefined);
  const [question, setQuestion] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  const shown = entries ?? fromHistory(latest.data?.messages ?? []);
  const chatId =
    conversationId === undefined ? (latest.data?.conversation_id ?? null) : conversationId;
  const busy = ask.isPending;
  const notSetUp = usage.data?.configured === false;
  const limitReached = usage.data !== undefined && usage.data.remaining <= 0;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [shown.length, busy]);

  function send(text: string) {
    const clean = text.trim();
    if (!clean || busy) return;
    const key = `local-${Date.now()}`;
    const pendingEntry: Entry = {
      key,
      question: clean,
      answer: null,
      dataUsed: [],
      pending: true,
      problem: null,
    };
    setEntries([...shown, pendingEntry]);
    setQuestion("");
    const update = (change: Partial<Entry>) =>
      setEntries((current) =>
        (current ?? []).map((e) => (e.key === key ? { ...e, ...change, pending: false } : e)),
      );
    ask.mutate(
      { question: clean, conversation_id: chatId },
      {
        onSuccess: (reply) => {
          setConversationId(reply.conversation_id);
          update({ answer: reply.answer, dataUsed: reply.tools_used });
        },
        onError: (error) => update({ problem: problemOf(error) }),
      },
    );
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    send(question);
  }

  function newChat() {
    setEntries([]);
    setConversationId(null);
  }

  if (usage.isError && isForbidden(usage.error)) {
    return (
      <>
        <PageHeader title={assistantApp.name} tagline={assistantApp.tagline} />
        <EmptyState
          title="The AI Assistant chat is turned off for your store"
          message="Ask your Store Admin if you need it."
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title={assistantApp.name}
        tagline={assistantApp.tagline}
        actions={
          <div className="flex items-center gap-3">
            {usage.data && (
              <Badge tone={usage.data.remaining > 0 ? "blue" : "red"}>
                {usage.data.remaining} of {usage.data.limit} questions left this month
              </Badge>
            )}
            <Button variant="secondary" onClick={newChat} disabled={busy}>
              New chat
            </Button>
          </div>
        }
      />

      <div className="mx-auto max-w-3xl space-y-4">
        {notSetUp && (
          <Alert tone="warning">
            The AI assistant is not set up yet: there is no Gemini or Groq API key. Ask your
            administrator to add one.
          </Alert>
        )}
        {limitReached && !notSetUp && (
          <Alert tone="warning">
            Your store has used all {usage.data?.limit} questions for this month. The limit starts
            again on {usage.data?.resets_on}.
          </Alert>
        )}
        {usage.isError && !isForbidden(usage.error) && (
          <ErrorState message={errorText(usage.error)} onRetry={() => void usage.refetch()} />
        )}

        {latest.isPending && entries === null ? (
          <LoadingState label="Loading your chat..." />
        ) : shown.length === 0 ? (
          <EmptyState
            title="Ask a question about your store"
            message="Answers use your own data: sales, stock, prices and products bought together. The assistant only reads data; it never changes anything."
          />
        ) : (
          <ol aria-label="Chat" className="space-y-5">
            {shown.map((entry) => (
              <ChatEntry key={entry.key} entry={entry} />
            ))}
          </ol>
        )}
        <div ref={endRef} />

        <Suggestions onPick={send} disabled={busy || notSetUp || limitReached} />

        <form onSubmit={onSubmit} className="flex items-end gap-2">
          <label htmlFor="assistant-question" className="sr-only">
            Your question
          </label>
          <input
            id="assistant-question"
            dir="auto"
            value={question}
            maxLength={MAX_QUESTION}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask in English or Urdu, e.g. What were my sales last week?"
            disabled={notSetUp || limitReached}
            className="block w-full rounded-md border border-slate-300 px-3 py-2 text-sm shadow-sm placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/30 focus:outline-none disabled:bg-slate-50"
          />
          <Button
            type="submit"
            loading={busy}
            disabled={!question.trim() || notSetUp || limitReached}
          >
            Ask
          </Button>
        </form>
        <p className="text-xs text-slate-500">
          Numbers come from your store data, not from the AI. Your question and small data results
          are sent to Gemini or Groq to write the answer.
        </p>
      </div>
    </>
  );
}
