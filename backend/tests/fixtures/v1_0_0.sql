-- Tulipa v1.0.0 database (schema user_version=1), produced by running the v1.0.0 code
-- (main at 1279bda = release 1.0.0): make_system + two entries through the risk
-- manager and executor, then sqlite3 iterdump. Test data only – no secrets, no real trades.
BEGIN TRANSACTION;
CREATE TABLE agents (
        name TEXT PRIMARY KEY,
        status TEXT NOT NULL,
        task_de TEXT NOT NULL,
        task_en TEXT NOT NULL,
        processed INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        updated_at TEXT NOT NULL
    );
INSERT INTO "agents" VALUES('SCOUT','idle','Bereit','Ready',0,NULL,'2026-11-27T10:00:00+00:00');
INSERT INTO "agents" VALUES('FILTER','idle','Bereit','Ready',0,NULL,'2026-11-27T10:00:00+00:00');
INSERT INTO "agents" VALUES('ANALYST','idle','Bereit','Ready',0,NULL,'2026-11-27T10:00:00+00:00');
INSERT INTO "agents" VALUES('EXECUTOR','idle','Wartet auf freigegebene Orders','Waiting for approved orders',2,NULL,'2026-11-27T10:00:00+00:00');
INSERT INTO "agents" VALUES('RISK','idle','Bereit','Ready',0,NULL,'2026-11-27T10:00:00+00:00');
INSERT INTO "agents" VALUES('LOGGER','idle','Bereit','Ready',1,NULL,'2026-11-27T10:00:00+00:00');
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
CREATE TABLE fees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade_id INTEGER NOT NULL REFERENCES trades(id),
        kind TEXT NOT NULL,
        amount_eur TEXT NOT NULL
    );
INSERT INTO "fees" VALUES(1,1,'network_fee','0.018');
INSERT INTO "fees" VALUES(2,1,'dex_fee','0.005638044858545270056812292885387439944613');
INSERT INTO "fees" VALUES(3,1,'spread','0.0009298425860873871082712388344248196398362');
INSERT INTO "fees" VALUES(4,1,'slippage','0.01301779620522341951579734368194747495770');
INSERT INTO "fees" VALUES(5,1,'price_impact','0.00007743035712639238073908421108096731925738');
INSERT INTO "fees" VALUES(6,2,'network_fee','0.009');
INSERT INTO "fees" VALUES(7,2,'dex_fee','0.005968931510329207028457936344145220905249');
INSERT INTO "fees" VALUES(8,2,'spread','0.0009844109777383043474264201376600070001781');
INSERT INTO "fees" VALUES(9,2,'slippage','0.01378175368833626086396988192724009800249');
INSERT INTO "fees" VALUES(10,2,'price_impact','0.00008678512338987572661760098601430887683250');
CREATE TABLE kill_switch_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        kind TEXT NOT NULL,
        action TEXT NOT NULL,
        reason TEXT NOT NULL
    );
CREATE TABLE login_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ip TEXT NOT NULL,
        ts TEXT NOT NULL
    );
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
INSERT INTO "logs" VALUES(1,'2026-11-27T10:00:00+00:00','info','LOGGER',NULL,'Erster Start: 100 € virtuelles Startkapital.','First start: €100 virtual starting capital.',NULL,NULL,NULL);
INSERT INTO "logs" VALUES(2,'2026-11-27T10:00:00+00:00','trade','EXECUTOR',NULL,'Paper-Kauf TKA (solana) für 1.90 € – Kosten 0.04 €. Strategie listing_momentum. ','Paper buy TKA (solana) for €1.90 – costs €0.04. Strategy listing_momentum. ',NULL,'solana','TokenA');
INSERT INTO "logs" VALUES(3,'2026-11-27T10:00:00+00:00','trade','EXECUTOR',NULL,'Paper-Kauf TKA (base) für 2.00 € – Kosten 0.03 €. Strategie listing_momentum. ','Paper buy TKA (base) for €2.00 – costs €0.03. Strategy listing_momentum. ',NULL,'base','TokenB');
CREATE TABLE outages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        started_at TEXT NOT NULL,
        ended_at TEXT
    );
CREATE TABLE performance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        equity_eur TEXT NOT NULL,
        cash_eur TEXT NOT NULL,
        open_value_eur TEXT NOT NULL
    );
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
INSERT INTO "positions" VALUES(1,'buy-9824061aff26e9cffa07c7cd','solana','TokenA','TKA','pair-TokenA','listing_momentum',1,'open','2026-11-27T10:00:00+00:00',NULL,'2.066316857971971351713864076499599199640','1.007541636271711433226382131277802150122','1','0.9067874726445402899037439181500219351098','1.360181208966810434855615877225032902665','2026-11-27T12:00:00+00:00','1.897348286181756685604097628462479981538','0.03766311400698246906161995961284070186141','0.9','1','2026-11-27T10:00:00+00:00','100000','0.2467406904165919238794344266410988033247','','',NULL,NULL,NULL,NULL,NULL);
INSERT INTO "positions" VALUES(2,'buy-d4f791f31241df574ddc528b','base','TokenB','TKA','pair-TokenB','listing_momentum',1,'open','2026-11-27T10:00:00+00:00',NULL,'2.187579950529565216503155861466682222554','1.007544079721453973194902708243468305704','1','0.9067896717493085758754124374191214751336','1.360184507623962863813118656128682212700','2026-11-27T12:00:00+00:00','1.998643836776402342819312114715073635083','0.02982188129979364796647183939505963478475','0.9','1','2026-11-27T10:00:00+00:00','100000','0.2411125945755259594562360587339297898688','','',NULL,NULL,NULL,NULL,NULL);
CREATE TABLE reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        lang TEXT NOT NULL,
        created_at TEXT NOT NULL,
        path TEXT NOT NULL,
        content TEXT NOT NULL
    );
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
INSERT INTO "risk_state" VALUES(1,'96.10400787704184097157659025682244638338','100','2026-11-27','100',0,0,NULL,0,NULL,'2026-11-27T10:00:00+00:00');
CREATE TABLE sessions (
        id TEXT PRIMARY KEY,
        csrf TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    );
CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
INSERT INTO "settings" VALUES('language','de');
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
INSERT INTO "strategies" VALUES(1,'listing_momentum',1,'{"max_age_hours": "24", "min_buy_ratio": "0.55", "min_change_h1": "8", "min_change_m5": "1.5", "min_score": "55", "stop_pct": "10", "time_stop_min": "120", "tp_pct": "35"}',1,'default','Startversion','2026-11-27T10:00:00+00:00');
INSERT INTO "strategies" VALUES(2,'liquidity_breakout',1,'{"min_change_h1": "3", "min_history_minutes": "15", "min_liquidity_growth_pct": "20", "min_score": "50", "min_volume_accel": "1.2", "stop_pct": "9", "time_stop_min": "180", "tp_pct": "30"}',1,'default','Startversion','2026-11-27T10:00:00+00:00');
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
CREATE TABLE test_phase (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        started_at TEXT NOT NULL,
        start_day TEXT NOT NULL,
        report_generated_at TEXT
    );
INSERT INTO "test_phase" VALUES(1,'2026-11-27T10:00:00+00:00','2026-11-27',NULL);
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
INSERT INTO "trades" VALUES(1,'buy-9824061aff26e9cffa07c7cd',1,'buy','solana','TokenA','2026-11-27T10:00:00+00:00','2.066316857971971351713864076499599199640','1','1.007541636271711433226382131277802150122','1.897348286181756685604097628462479981538','0.02363804485854527005681229288538743994461','0.01402506914843719900480766672745326191680','0.9',NULL,'entry','listing_momentum',1);
INSERT INTO "trades" VALUES(2,'buy-d4f791f31241df574ddc528b',2,'buy','base','TokenB','2026-11-27T10:00:00+00:00','2.187579950529565216503155861466682222554','1','1.007544079721453973194902708243468305704','1.998643836776402342819312114715073635083','0.01496893151032920702845793634414522090525','0.01485294978946444093801390305091441387950','0.9',NULL,'entry','listing_momentum',1);
CREATE INDEX idx_tokens_status ON tokens(status, updated_at);
CREATE INDEX idx_snapshots_token ON snapshots(chain, address, ts);
CREATE INDEX idx_analyses_ts ON token_analyses(ts);
CREATE INDEX idx_analyses_token ON token_analyses(chain, address);
CREATE INDEX idx_positions_status ON positions(status);
CREATE INDEX idx_positions_token ON positions(chain, address);
CREATE INDEX idx_trades_ts ON trades(ts);
CREATE INDEX idx_fees_trade ON fees(trade_id);
CREATE INDEX idx_performance_ts ON performance(ts);
CREATE INDEX idx_logs_ts ON logs(ts);
CREATE INDEX idx_login_attempts ON login_attempts(ip, ts);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('strategies',2);
INSERT INTO "sqlite_sequence" VALUES('logs',3);
INSERT INTO "sqlite_sequence" VALUES('positions',2);
INSERT INTO "sqlite_sequence" VALUES('trades',2);
INSERT INTO "sqlite_sequence" VALUES('fees',10);
COMMIT;
