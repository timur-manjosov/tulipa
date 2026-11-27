/** API response types (money as strings = exact decimals). */

export type Bilingual = { de: string; en: string };
export type Money = string | null;

export interface PublicInfo {
  product: string;
  paper_only: boolean;
  start_capital_eur: string;
  test_phase_days: number;
  has_password: boolean;
  language: "de" | "en";
  https: boolean;
}

export interface SystemLight {
  color: "green" | "yellow" | "red";
  code: string | null;
  reason: Bilingual;
}

export interface Metrics {
  trades: number;
  wins: number;
  losses: number;
  net_pnl_eur: string;
  win_rate_pct: Money;
  avg_win_eur: Money;
  avg_loss_eur: Money;
  profit_factor: Money;
  max_drawdown_pct: string;
  avg_hold_minutes: Money;
  fees_eur: string;
  slippage_eur: string;
}

export interface TestPhase {
  started_at: string;
  start_day: string;
  day: number;
  total_days: number;
  finished: boolean;
  percent: number;
  report_generated_at: string | null;
  ends_at: string;
}

export interface Overview {
  start_capital_eur: string;
  equity_eur: string;
  cash_eur: string;
  open_value_eur: string;
  total_pnl_eur: string;
  realized_pnl_eur: string;
  unrealized_pnl_eur: string;
  day_pnl_eur: string;
  net_profit_eur: string;
  metrics: Metrics;
  equity_curve: { ts: string; equity_eur: string }[];
  test_phase: TestPhase;
  system: SystemLight;
  open_positions: number;
}

export interface Goal {
  target_eur: string;
  equity_eur: string;
  required_monthly_return_pct: Money;
  capital_table: { monthly_return_pct: string; capital_needed_eur: string }[];
  enough_data: boolean;
  min_trades: number;
  min_days: number;
  trades: number;
  days_running: string;
  net_profit_eur: string;
  net_profit_total_eur: string;
  costs_eur: string;
  gross_before_costs_eur: string;
  losses_eur: string;
  monthly_net_eur: Money;
  actual_monthly_return_pct: Money;
  gap_eur: Money;
  factor_missing: Money;
  verdict: "insufficient_data" | "negative" | "far" | "below" | "reached_on_paper";
}

export interface ChainStats {
  found_24h: number;
  rejected_24h: number;
  accepted_24h: number;
  interesting_24h: number;
  median_liquidity_usd: Money;
  network_fee_usd: Money;
  rejected_for_costs_24h: number;
  metrics: Metrics;
  avg_cost_per_trade_eur: Money;
  best_strategy: string | null;
}

export interface Position {
  id: number;
  chain: string;
  address: string;
  symbol: string;
  strategy: string;
  strategy_version: number;
  opened_at: string;
  closed_at: string | null;
  entry_price_usd: string;
  last_price_usd: string;
  stop_price_usd: string;
  tp_price_usd: string;
  time_stop_at: string;
  qty: string;
  cost_eur: string;
  value_eur: Money;
  pnl_eur: Money;
  exit_reason: string | null;
  exit_price_usd: Money;
  planned_loss_eur: string;
  reason: Bilingual;
  url: string | null;
}

export interface AgentInfo {
  name: string;
  status: "idle" | "working" | "waiting" | "error" | "stopped";
  task: Bilingual;
  processed: number;
  updated_at: string;
}

export interface TokenRow {
  chain: string;
  address: string;
  symbol: string;
  status: string;
  score: number | null;
  source: string;
  reason: Bilingual | null;
  code: string | null;
  liquidity_usd: Money;
  price_usd: Money;
  first_seen: string;
  updated_at: string;
  url: string | null;
}

export interface Decision {
  ts: string;
  agent: string;
  chain: string;
  address: string;
  verdict: string;
  reason: Bilingual;
}

export interface AgentsResponse {
  agents: AgentInfo[];
  counts_24h: Record<string, number>;
  tokens: TokenRow[];
  decisions: Decision[];
}

export interface ActiveWarning {
  code: string;
  scope: string;
  since: string;
  details: string;
  severity: "info" | "warning" | "critical";
}

export interface SourceHealth {
  name: string;
  healthy: boolean;
  ok_count: number;
  error_count: number;
  last_ok_at: string | null;
  last_error: string | null;
}

export interface Safety {
  day: string;
  day_start_equity_eur: string;
  daily_loss_eur: string;
  daily_loss_pct: string;
  daily_limit_pct: string;
  daily_limit_eur: string;
  remaining_budget_eur: string;
  max_risk_per_trade_pct: string;
  max_position_pct: string;
  manual_kill: boolean;
  manual_kill_at: string | null;
  daily_limit_active: boolean;
  system_halt: boolean;
  system_halt_reason: string | null;
  data_pause: boolean;
  warnings: ActiveWarning[];
  sources: SourceHealth[];
  events: { id: number; ts: string; kind: string; action: string; reason: string }[];
  system: SystemLight;
}

export interface CatalogEntry {
  code: string;
  severity: "info" | "warning" | "critical";
  title: Bilingual;
  what: Bilingual;
  serious: Bilingual;
  action: Bilingual;
}

export interface SplitResult {
  trades: number;
  wins: number;
  win_rate_pct: Money;
  net_usd: string;
  costs_usd: string;
}

export interface Proposal {
  id: number;
  strategy: string;
  base_version: number;
  params: Record<string, string>;
  status: "pending" | "approved" | "rejected" | "superseded";
  reason: Bilingual;
  metrics: {
    backtest?: { splits: Record<string, SplitResult> };
    baseline?: { splits: Record<string, SplitResult> };
    paper_current_version?: Metrics;
  };
  created_at: string;
  decided_at: string | null;
  resulting_version: number | null;
}

export interface StrategyInfo {
  name: string;
  title: Bilingual;
  description: Bilingual;
  versions: {
    version: number;
    params: Record<string, string>;
    active: boolean;
    source: string;
    note: string;
    created_at: string;
  }[];
}

export interface LogRow {
  id: number;
  ts: string;
  level: "info" | "warning" | "error" | "trade" | "decision";
  agent: string;
  code: string | null;
  message: Bilingual;
  details: string | null;
  chain: string | null;
  address: string | null;
}

export interface SettingsData {
  language: "de" | "en";
  coingecko_demo_key_set: boolean;
  coingecko_demo_key_hint: string | null;
  domain: string | null;
  log_retention_days: number;
  backup_keep: number;
  version: string;
}
