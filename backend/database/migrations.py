"""Simple, ordered schema migrations tracked with ``PRAGMA user_version``.

Rules: never edit a released migration – append a new one. Money columns are TEXT
(Decimal as string) so no float rounding ever touches money.
The chain is part of every token key: ``(chain, address)``.
"""

from __future__ import annotations

MIGRATIONS: list[str] = [
    # 1 – initial schema
    """
    CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );

    CREATE TABLE tokens (
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        symbol TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL DEFAULT '',
        pair_address TEXT NOT NULL DEFAULT '',
        dex_id TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'new',
        reject_code TEXT,
        reject_reason_de TEXT,
        reject_reason_en TEXT,
        score INTEGER,
        price_usd TEXT,
        liquidity_usd TEXT,
        pair_created_at TEXT,
        first_seen TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        watch_until TEXT,
        PRIMARY KEY (chain, address)
    );
    CREATE INDEX idx_tokens_status ON tokens(status, updated_at);

    CREATE TABLE snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        ts TEXT NOT NULL,
        price_usd TEXT NOT NULL,
        liquidity_usd TEXT NOT NULL,
        volume_m5 TEXT NOT NULL,
        volume_h1 TEXT NOT NULL
    );
    CREATE INDEX idx_snapshots_token ON snapshots(chain, address, ts);

    CREATE TABLE token_analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        ts TEXT NOT NULL,
        agent TEXT NOT NULL,
        verdict TEXT NOT NULL,
        score INTEGER,
        reason_de TEXT NOT NULL,
        reason_en TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX idx_analyses_ts ON token_analyses(ts);
    CREATE INDEX idx_analyses_token ON token_analyses(chain, address);

    CREATE TABLE positions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT NOT NULL UNIQUE,
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        symbol TEXT NOT NULL,
        pair_address TEXT NOT NULL,
        strategy TEXT NOT NULL,
        strategy_version INTEGER NOT NULL,
        status TEXT NOT NULL,
        opened_at TEXT NOT NULL,
        closed_at TEXT,
        qty TEXT NOT NULL,
        entry_price_usd TEXT NOT NULL,
        entry_mid_usd TEXT NOT NULL,
        stop_price_usd TEXT NOT NULL,
        tp_price_usd TEXT NOT NULL,
        time_stop_at TEXT NOT NULL,
        cost_eur TEXT NOT NULL,
        entry_fees_eur TEXT NOT NULL,
        fx_entry TEXT NOT NULL,
        last_price_usd TEXT NOT NULL,
        last_price_at TEXT NOT NULL,
        liquidity_usd TEXT NOT NULL,
        planned_loss_eur TEXT NOT NULL,
        entry_reason_de TEXT NOT NULL DEFAULT '',
        entry_reason_en TEXT NOT NULL DEFAULT '',
        exit_price_usd TEXT,
        proceeds_eur TEXT,
        exit_fees_eur TEXT,
        pnl_eur TEXT,
        exit_reason TEXT
    );
    CREATE INDEX idx_positions_status ON positions(status);
    CREATE INDEX idx_positions_token ON positions(chain, address);

    CREATE TABLE trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT NOT NULL UNIQUE,
        position_id INTEGER NOT NULL REFERENCES positions(id),
        side TEXT NOT NULL,
        chain TEXT NOT NULL,
        address TEXT NOT NULL,
        ts TEXT NOT NULL,
        qty TEXT NOT NULL,
        mid_price_usd TEXT NOT NULL,
        fill_price_usd TEXT NOT NULL,
        notional_eur TEXT NOT NULL,
        fees_eur TEXT NOT NULL,
        slippage_eur TEXT NOT NULL,
        fx_rate TEXT NOT NULL,
        pnl_eur TEXT,
        reason TEXT NOT NULL DEFAULT '',
        strategy TEXT NOT NULL,
        strategy_version INTEGER NOT NULL
    );
    CREATE INDEX idx_trades_ts ON trades(ts);

    CREATE TABLE fees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade_id INTEGER NOT NULL REFERENCES trades(id),
        kind TEXT NOT NULL,
        amount_eur TEXT NOT NULL
    );
    CREATE INDEX idx_fees_trade ON fees(trade_id);

    CREATE TABLE agents (
        name TEXT PRIMARY KEY,
        status TEXT NOT NULL,
        task_de TEXT NOT NULL,
        task_en TEXT NOT NULL,
        processed INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE strategies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        version INTEGER NOT NULL,
        params TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 0,
        source TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        UNIQUE (name, version)
    );

    CREATE TABLE strategy_proposals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        strategy TEXT NOT NULL,
        base_version INTEGER NOT NULL,
        params TEXT NOT NULL,
        reason_de TEXT NOT NULL,
        reason_en TEXT NOT NULL,
        metrics TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT NOT NULL,
        decided_at TEXT,
        resulting_version INTEGER
    );

    CREATE TABLE performance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        equity_eur TEXT NOT NULL,
        cash_eur TEXT NOT NULL,
        open_value_eur TEXT NOT NULL
    );
    CREATE INDEX idx_performance_ts ON performance(ts);

    CREATE TABLE logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        level TEXT NOT NULL,
        agent TEXT NOT NULL,
        code TEXT,
        message_de TEXT NOT NULL,
        message_en TEXT NOT NULL,
        details TEXT,
        chain TEXT,
        address TEXT
    );
    CREATE INDEX idx_logs_ts ON logs(ts);

    CREATE TABLE risk_state (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        cash_eur TEXT NOT NULL,
        peak_equity_eur TEXT NOT NULL,
        trading_day TEXT NOT NULL,
        day_start_equity_eur TEXT NOT NULL,
        daily_limit_active INTEGER NOT NULL DEFAULT 0,
        manual_kill INTEGER NOT NULL DEFAULT 0,
        manual_kill_at TEXT,
        system_halt INTEGER NOT NULL DEFAULT 0,
        system_halt_reason TEXT,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE kill_switch_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        kind TEXT NOT NULL,
        action TEXT NOT NULL,
        reason TEXT NOT NULL
    );

    CREATE TABLE daily_stats (
        day TEXT PRIMARY KEY,
        start_equity_eur TEXT NOT NULL,
        end_equity_eur TEXT NOT NULL,
        realized_pnl_eur TEXT NOT NULL DEFAULT '0',
        trades_opened INTEGER NOT NULL DEFAULT 0,
        trades_closed INTEGER NOT NULL DEFAULT 0,
        fees_eur TEXT NOT NULL DEFAULT '0',
        daily_limit_hit INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE outages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        started_at TEXT NOT NULL,
        ended_at TEXT
    );

    CREATE TABLE test_phase (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        started_at TEXT NOT NULL,
        start_day TEXT NOT NULL,
        report_generated_at TEXT
    );

    CREATE TABLE reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        lang TEXT NOT NULL,
        created_at TEXT NOT NULL,
        path TEXT NOT NULL,
        content TEXT NOT NULL
    );

    CREATE TABLE sessions (
        id TEXT PRIMARY KEY,
        csrf TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    );

    CREATE TABLE login_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ip TEXT NOT NULL,
        ts TEXT NOT NULL
    );
    CREATE INDEX idx_login_attempts ON login_attempts(ip, ts);

    CREATE TABLE candles (
        chain TEXT NOT NULL,
        pool TEXT NOT NULL,
        timeframe TEXT NOT NULL,
        ts INTEGER NOT NULL,
        o TEXT NOT NULL,
        h TEXT NOT NULL,
        l TEXT NOT NULL,
        c TEXT NOT NULL,
        v TEXT NOT NULL,
        PRIMARY KEY (chain, pool, timeframe, ts)
    );
    """,
    # 2 – v1.1: planned re-checks, fair queue, pipeline statistics
    """
    ALTER TABLE tokens ADD COLUMN retry_at TEXT;
    ALTER TABLE tokens ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0;
    CREATE INDEX idx_tokens_queue ON tokens(status, chain, retry_at);
    CREATE INDEX idx_tokens_first_seen ON tokens(first_seen);
    CREATE INDEX idx_analyses_agent_ts ON token_analyses(agent, ts);
    CREATE INDEX idx_trades_side_ts ON trades(side, ts);
    """,
    # 3 – v1.2: user profile (test run + rules), change history, archived test runs
    """
    CREATE TABLE profile (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE profile_changes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        key TEXT NOT NULL,
        old TEXT,
        new TEXT NOT NULL,
        source TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX idx_profile_changes_ts ON profile_changes(ts);

    CREATE TABLE profile_meta (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        rev INTEGER NOT NULL DEFAULT 0,
        confirmed_at TEXT,
        run_started_at TEXT,
        run_profile_json TEXT NOT NULL DEFAULT '{}'
    );

    CREATE TABLE archived_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        started_at TEXT NOT NULL,
        ended_at TEXT NOT NULL,
        start_capital_eur TEXT NOT NULL,
        end_equity_eur TEXT NOT NULL,
        net_pnl_eur TEXT NOT NULL,
        trades INTEGER NOT NULL,
        profile_json TEXT NOT NULL,
        backup_file TEXT NOT NULL
    );
    """,
]
