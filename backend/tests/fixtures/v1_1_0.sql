-- Tulipa v1.1.0 database (schema user_version=2), produced by running the v1.1.0 code
-- (tag v1.1.0): make_system with start_capital_eur=250, three entries through the risk
-- manager and executor (TokenA, TokenB on solana, TokenC on base), TokenB closed
-- manually, then sqlite3 iterdump. Test data only – no secrets, no real trades.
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
INSERT INTO "agents" VALUES('SCOUT','idle','Bereit','Ready',0,NULL,'2026-12-05T10:00:00+00:00');
INSERT INTO "agents" VALUES('FILTER','idle','Bereit','Ready',0,NULL,'2026-12-05T10:00:00+00:00');
INSERT INTO "agents" VALUES('ANALYST','idle','Bereit','Ready',0,NULL,'2026-12-05T10:00:00+00:00');
INSERT INTO "agents" VALUES('EXECUTOR','idle','Wartet auf freigegebene Orders','Waiting for approved orders',4,NULL,'2026-12-05T10:00:00+00:00');
INSERT INTO "agents" VALUES('RISK','idle','Bereit','Ready',0,NULL,'2026-12-05T10:00:00+00:00');
INSERT INTO "agents" VALUES('LOGGER','idle','Bereit','Ready',1,NULL,'2026-12-05T10:00:00+00:00');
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
INSERT INTO "fees" VALUES(2,1,'dex_fee','0.01494600000000000000000000000000000000000');
INSERT INTO "fees" VALUES(3,1,'spread','0.002464769202303959333090252307368199011695');
INSERT INTO "fees" VALUES(4,1,'slippage','0.03450676883225543066326353230315478616373');
INSERT INTO "fees" VALUES(5,1,'price_impact','0.0005440573575219438231416006530789912473749');
INSERT INTO "fees" VALUES(6,2,'network_fee','0.018');
INSERT INTO "fees" VALUES(7,2,'dex_fee','0.01493874059018237484332159638202116726911');
INSERT INTO "fees" VALUES(8,2,'spread','0.002463572172258406869957662877768713427923');
INSERT INTO "fees" VALUES(9,2,'slippage','0.03449001041161769617940728028876198799093');
INSERT INTO "fees" VALUES(10,2,'price_impact','0.0005435290365860632991864989210770320168453');
INSERT INTO "fees" VALUES(11,3,'network_fee','0.009');
INSERT INTO "fees" VALUES(12,3,'dex_fee','0.01495848368849459219726785049324997513791');
INSERT INTO "fees" VALUES(13,3,'spread','0.002466827682045576823263191300896123872340');
INSERT INTO "fees" VALUES(14,3,'slippage','0.03453558754863807552568467821254573421276');
INSERT INTO "fees" VALUES(15,3,'price_impact','0.0005449664878655080166851759510521347526007');
INSERT INTO "fees" VALUES(16,4,'network_fee','0.018');
INSERT INTO "fees" VALUES(17,4,'dex_fee','0.01466895401289412575832492977544865690540');
INSERT INTO "fees" VALUES(18,4,'spread','0.002463572172258406869957662877768713427833');
INSERT INTO "fees" VALUES(19,4,'slippage','0.03449001041161769617940728028876198798966');
INSERT INTO "fees" VALUES(20,4,'price_impact','0.0005394243015623840909842205546771857789024');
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
INSERT INTO "logs" VALUES(1,'2026-12-05T10:00:00+00:00','info','LOGGER',NULL,'Erster Start: 250 € virtuelles Startkapital.','First start: €250 virtual starting capital.',NULL,NULL,NULL);
INSERT INTO "logs" VALUES(2,'2026-12-05T10:00:00+00:00','trade','EXECUTOR',NULL,'Paper-Kauf TKA (solana) für 5.00 € – Kosten 0.07 €. Strategie listing_momentum. ','Paper buy TKA (solana) for €5.00 – costs €0.07. Strategy listing_momentum. ',NULL,'solana','TokenA');
INSERT INTO "logs" VALUES(3,'2026-12-05T10:00:00+00:00','trade','EXECUTOR',NULL,'Paper-Kauf TKA (solana) für 5.00 € – Kosten 0.07 €. Strategie listing_momentum. ','Paper buy TKA (solana) for €5.00 – costs €0.07. Strategy listing_momentum. ',NULL,'solana','TokenB');
INSERT INTO "logs" VALUES(4,'2026-12-05T10:00:00+00:00','trade','EXECUTOR',NULL,'Paper-Kauf TKA (base) für 5.00 € – Kosten 0.06 €. Strategie listing_momentum. ','Paper buy TKA (base) for €5.00 – costs €0.06. Strategy listing_momentum. ',NULL,'base','TokenC');
INSERT INTO "logs" VALUES(5,'2026-12-05T10:00:00+00:00','trade','EXECUTOR',NULL,'Paper-Verkauf TKA (solana): Manuell geschlossen. Ergebnis -0.14 €.','Paper sell TKA (solana): Closed manually. Result €-0.14.',NULL,'solana','TokenB');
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
INSERT INTO "positions" VALUES(1,'buy-975e86a0769ad6aad037cdc5','solana','TokenA','TKA','pair-TokenA','listing_momentum',1,'open','2026-12-05T10:00:00+00:00',NULL,'5.477264894008798517978338460818220026197','1.007610366795603698432606345087182429559','1','0.9068493301160433285893457105784641866031','1.360273995174064992884018565867696279905','2026-12-05T12:00:00+00:00','5.000000000000000000000000000000000000000','0.07046159539208133381949538526360197642279','0.9','1','2026-12-05T10:00:00+00:00','100000','0.5949321904670381896208618187963900023175','','',NULL,NULL,NULL,NULL,NULL);
INSERT INTO "positions" VALUES(2,'buy-4405974494476144932821e2','solana','TokenB','TKA','pair-TokenB','listing_momentum',1,'closed','2026-12-05T10:00:00+00:00','2026-12-05T10:00:00+00:00','5.474604827240904155461473061708252061848','1.007610313195348322014601917395025813736','1','0.9068492818758134898131417256555232323624','1.360273922813720234719712588483284848544','2026-12-05T12:00:00+00:00','4.997580196727458281107198794007055756368','0.07043585221064454119187303846962890070482','0.9','1','2026-12-05T10:00:00+00:00','100000','0.5946604970516678710747447534230866629173','','','0.9923905198906618833032039035214448277851','4.856982383618481127016651662040770311561','0.07016196089833261289867409349665654410180','-0.140597813108977154090547131966285444807','manual');
INSERT INTO "positions" VALUES(3,'buy-965b446f9c313567beb95c1c','base','TokenC','TKA','pair-TokenC','listing_momentum',1,'open','2026-12-05T10:00:00+00:00',NULL,'5.481839293434615162807091779769164160734','1.007610458969597260924286733131119081564','1','0.9068494130726375348318580598180071734076','1.360274119608956302247787089727010760111','2026-12-05T12:00:00+00:00','4.995161229498197399089283497749991712636','0.06150586540704375256290089595774396797561','0.9','1','2026-12-05T10:00:00+00:00','100000','0.5773994101989397514533255284175464100356','','',NULL,NULL,NULL,NULL,NULL);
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
INSERT INTO "risk_state" VALUES(1,'239.8642409573928254468201693702837228426','250','2026-12-05','250',0,0,NULL,0,NULL,'2026-12-05T10:00:00+00:00');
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
INSERT INTO "strategies" VALUES(1,'listing_momentum',1,'{"max_age_hours": "24", "min_buy_ratio": "0.55", "min_change_h1": "8", "min_change_m5": "1.5", "min_score": "55", "stop_pct": "10", "time_stop_min": "120", "tp_pct": "35"}',1,'default','Startversion','2026-12-05T10:00:00+00:00');
INSERT INTO "strategies" VALUES(2,'liquidity_breakout',1,'{"min_change_h1": "3", "min_history_minutes": "15", "min_liquidity_growth_pct": "20", "min_score": "50", "min_volume_accel": "1.2", "stop_pct": "9", "time_stop_min": "180", "tp_pct": "30"}',1,'default','Startversion','2026-12-05T10:00:00+00:00');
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
        watch_until TEXT, retry_at TEXT, retry_count INTEGER NOT NULL DEFAULT 0,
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
INSERT INTO "trades" VALUES(1,'buy-975e86a0769ad6aad037cdc5',1,'buy','solana','TokenA','2026-12-05T10:00:00+00:00','5.477264894008798517978338460818220026197','1','1.007610366795603698432606345087182429559','5.000000000000000000000000000000000000000','0.03294600000000000000000000000000000000000','0.03751559539208133381949538526360197642279','0.9',NULL,'entry','listing_momentum',1);
INSERT INTO "trades" VALUES(2,'buy-4405974494476144932821e2',2,'buy','solana','TokenB','2026-12-05T10:00:00+00:00','5.474604827240904155461473061708252061848','1','1.007610313195348322014601917395025813736','4.997580196727458281107198794007055756368','0.03293874059018237484332159638202116726911','0.03749711162046216634855144208760773343571','0.9',NULL,'entry','listing_momentum',1);
INSERT INTO "trades" VALUES(3,'buy-965b446f9c313567beb95c1c',3,'buy','base','TokenC','2026-12-05T10:00:00+00:00','5.481839293434615162807091779769164160734','1','1.007610458969597260924286733131119081564','4.995161229498197399089283497749991712636','0.02395848368849459219726785049324997513791','0.03754738171854916036563304546449399283770','0.9',NULL,'entry','listing_momentum',1);
INSERT INTO "trades" VALUES(4,'sell-2',2,'sell','solana','TokenB','2026-12-05T10:00:00+00:00','5.474604827240904155461473061708252061848','1','0.9923905198906618833032039035214448277851','4.856982383618481127016651662040770311561','0.03266895401289412575832492977544865690540','0.03749300688543848714034916372120788719640','0.9','-0.140597813108977154090547131966285444807','manual','listing_momentum',1);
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
CREATE INDEX idx_tokens_queue ON tokens(status, chain, retry_at);
CREATE INDEX idx_tokens_first_seen ON tokens(first_seen);
CREATE INDEX idx_analyses_agent_ts ON token_analyses(agent, ts);
CREATE INDEX idx_trades_side_ts ON trades(side, ts);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('strategies',2);
INSERT INTO "sqlite_sequence" VALUES('logs',5);
INSERT INTO "sqlite_sequence" VALUES('positions',3);
INSERT INTO "sqlite_sequence" VALUES('trades',4);
INSERT INTO "sqlite_sequence" VALUES('fees',20);
COMMIT;
