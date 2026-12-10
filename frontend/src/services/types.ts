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

export interface WarmupStep {
  key: "fx" | "sources" | "search" | "market";
  done: boolean;
  label: Bilingual;
}

export interface SelfTestResult {
  ok: boolean;
  latency_ms: number;
  error: string | null;
  checked_at: string;
}

export interface Warmup {
  active: boolean;
  elapsed_s: number | null;
  max_s: number;
  steps: WarmupStep[];
  selftest: Record<string, SelfTestResult>;
}

export type LightColor = "green" | "yellow" | "red" | "blue";

export interface SystemLight {
  color: LightColor;
  code: string | null;
  reason: Bilingual;
  /** v1.1: other visible messages (expandable) */
  others?: ActiveWarning[];
  /** v1.1: per-chain problems shown as chips */
  chains?: Record<string, string[]>;
  warmup?: Warmup;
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
  verdict: "insufficient_data" | "negative" | "far" | "below" | "reached_on_paper" | "no_goal";
  // v1.2: goal and period come from the profile
  has_goal?: boolean;
  goal_days?: number;
  period_net_eur?: Money;
  required_period_return_pct?: Money;
  actual_period_return_pct?: Money;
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
  base_severity?: "info" | "warning" | "critical";
  chain?: string | null;
}

export interface SourceHealth {
  name: string;
  label?: Bilingual;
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

// ------------------------------------------------------------------ cockpit (v1.1)
export interface Funnel {
  found: number;
  checked: number;
  watched: number;
  blocked: number;
  bought: number;
}

export interface Rejection {
  code: string;
  count: number;
  label: Bilingual;
}

export interface PipelineWindow {
  funnel: Funnel;
  checks: number;
  checks_per_hour: number;
  found_per_hour: number;
  wait_to_check_s: { median: number | null; p90: number | null };
  wait_to_watch_s: { median: number | null; p90: number | null };
  top_rejections: Rejection[];
}

export interface LoopInfo {
  name: string;
  interval_s: number;
  runs: number;
  last_ok_at: string | null;
  last_error_at: string | null;
  last_error: string | null;
  last_duration_s: number | null;
  running: boolean;
}

export interface Pipeline {
  generated_at: string;
  windows: { "1h": PipelineWindow; "24h": PipelineWindow };
  queue: { waiting: number; scheduled: number; watching: number };
  loops: LoopInfo[];
}

export interface SourceStatus {
  name: string;
  label: Bilingual;
  chain: string | null;
  state: "ok" | "degraded" | "down" | "unknown";
  state_text: Bilingual;
  healthy: boolean;
  latency_ms: number | null;
  utilization_pct: number;
  per_minute: number;
  queued: number;
  ok_count: number;
  error_count: number;
  rate_limited_count: number;
  circuit_open: boolean;
  last_ok_at: string | null;
  last_error_at: string | null;
  last_error: Bilingual | null;
  last_error_details: string | null;
}

export interface SourcesResponse {
  system: SystemLight;
  sources: SourceStatus[];
  loops: LoopInfo[];
  uptime_s: number | null;
  paper_only: boolean;
}

export type EquityRange = "1d" | "7d" | "30d" | "all";

export interface EquityResponse {
  range: EquityRange;
  start_capital_eur: string;
  points: { ts: string; equity_eur: string }[];
  total_points: number;
  first_ts: string | null;
  max_drawdown_pct: string;
  range_drawdown_pct: string;
}

// ---------------------------------------------------------------- profile (v1.2)
export type Severity = "ok" | "info" | "warn" | "severe";
export type ProfileValues = Record<string, string>;

export interface Finding {
  code: string;
  severity: Severity;
  symbol: string;
  title: Bilingual;
  text: Bilingual;
  params: Record<string, unknown>;
  suggestion: Record<string, string> | null;
}

export interface SettingSpec {
  key: string;
  kind: "money" | "percent" | "number" | "int" | "days" | "set";
  default: string;
  group: "run" | "goal" | "risk" | "chains";
  apply_mode: "live" | "restart" | "new_run";
  title: Bilingual;
  help: Bilingual;
  example: Bilingual;
  unit: Bilingual;
  min: string | null;
  max: string | null;
  decimals: number;
  choices: string[];
}

export interface Consequences {
  position_eur: string;
  loss_at_stop_eur: string;
  daily_stop_eur: string;
  misses_until_daily_stop: string;
  max_open_positions: string;
  capital_in_use_pct: string;
  min_capital_eur: string;
}

export interface Assessment {
  values: ProfileValues;
  preset: "vorsichtig" | "standard" | "mutig" | "custom";
  findings: Finding[];
  max_severity: Severity;
  needs_confirmation: boolean;
  consequences: Consequences;
  fees_checked: boolean;
  assumptions: { trades_per_day: string };
  measured: { trades_per_day: string; hit_rate: string } | null;
}

export interface ProfileChange {
  id: number;
  ts: string;
  key: string;
  old: string | null;
  new: string;
  source: "wizard" | "dashboard" | "cli" | "seed" | "newrun";
  note: string;
}

export interface ArchivedRun {
  id: number;
  started_at: string | null;
  ended_at: string;
  start_capital_eur: string;
  end_equity_eur: string;
  net_pnl_eur: string;
  trades: number;
  backup_file: string | null;
}

export interface ProfileData {
  values: ProfileValues;
  defaults: ProfileValues;
  specs: SettingSpec[];
  presets: Record<string, { values: ProfileValues; title: Bilingual; consequences: Consequences }>;
  meta: { rev: number; confirmed: boolean; confirmed_at: string | null; run_started_at: string | null };
  pending_newrun: boolean;
  history: ProfileChange[];
  archived_runs: ArchivedRun[];
  assessment: Assessment;
  paper_only: true;
}

export interface ProfileUpdateResponse {
  changed: Record<string, { old: string; new: string }>;
  restart_required: boolean;
  restart_scheduled: boolean;
  restart_hint: string | null;
  findings: Finding[];
  values: ProfileValues;
  rev: number;
}

export interface NewRunResponse {
  ok: boolean;
  values: ProfileValues;
  restart_scheduled: boolean;
}

/** Structured error detail of the profile API (400/409). */
export interface ProfileErrorBody {
  code: string;
  key: string;
  message: Bilingual;
  findings?: Finding[];
}
