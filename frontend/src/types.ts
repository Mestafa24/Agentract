export type Mode = "direct" | "single" | "quorum";
export type Case = {
  title: string;
  invoice: string;
  recipient: string;
  cap: number;
  proposed: string;
  amount: number;
  fault: string;
  expired: boolean;
};
export type Vote = {
  node: string;
  ms: number;
  address: string;
  reason: string;
  decision: "approve" | "reject" | "offline";
  signature?: string;
};
export type Result = {
  mode: Mode;
  required: number;
  gas: number | null;
  tx: string | null;
  block?: number;
  received: number;
  before: number;
  after: number;
  decision_ms: number | null;
  total_ms: number;
  receipt_ms: number | null;
  votes: Vote[];
  outcome: "executed" | "blocked" | "reverted";
};
export type Run = {
  id: string;
  time: number;
  case: string;
  source: string;
  intent: { recipient: string; amount: number };
  inference_ms: number;
  task: { recipient: string; cap: number };
  outside: boolean;
  wallet_denied: boolean;
  results: Result[];
};
export type State = {
  cases: Record<string, Case>;
  config: Record<string, string>;
  chain: number;
  block: number;
  history: Run[];
  health: Record<string, { address?: string; ready?: boolean; model?: string }>;
  balances: Record<Mode, number>;
  policy: {
    nonce: number;
    limit: number;
    daily: number;
    version: number;
    paused: boolean;
  };
};
