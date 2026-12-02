BEGIN TRANSACTION;
CREATE TABLE conversations (
    session_id TEXT NOT NULL,
    tool TEXT NOT NULL,
    conversation TEXT NOT NULL,
    started REAL NOT NULL,
    last_seen REAL NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (session_id, conversation)
);
INSERT INTO "conversations" VALUES('aaaa1111','claude','11111111-2222-3333-4444-555555555555',1.79621542676380562e+09,1.79621542676380562e+09,'');
CREATE TABLE groups (
    name TEXT PRIMARY KEY,
    position INTEGER NOT NULL DEFAULT 0,
    folded INTEGER NOT NULL DEFAULT 0
, level TEXT NOT NULL DEFAULT '', access TEXT NOT NULL DEFAULT '');
INSERT INTO "groups" VALUES('Shop',0,0,'edits','');
CREATE TABLE machine_requests (
    id TEXT PRIMARY KEY,
    sid TEXT NOT NULL,
    kind TEXT NOT NULL,
    params TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pending',
    result TEXT NOT NULL DEFAULT '{}',
    created REAL NOT NULL,
    decided REAL NOT NULL DEFAULT 0
);
CREATE TABLE mcp_servers (
    name TEXT PRIMARY KEY,
    kind TEXT NOT NULL,              -- http or stdio
    url TEXT NOT NULL DEFAULT '',
    command TEXT NOT NULL DEFAULT '',
    args TEXT NOT NULL DEFAULT '[]',
    everywhere INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    added REAL NOT NULL DEFAULT 0,
    last_test TEXT NOT NULL DEFAULT ''
);
CREATE TABLE repos (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    local_path TEXT NOT NULL DEFAULT '',
    fingerprint TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'waiting',
    message TEXT NOT NULL DEFAULT '',
    created REAL NOT NULL,
    checked_at REAL NOT NULL DEFAULT 0,
    last_used REAL NOT NULL DEFAULT 0
, key_made REAL NOT NULL DEFAULT 0, key_type TEXT NOT NULL DEFAULT 'ed25519');
CREATE TABLE review_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    path TEXT NOT NULL,
    line INTEGER NOT NULL DEFAULT 0,
    code TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created REAL NOT NULL,
    sent_at REAL NOT NULL DEFAULT 0
);
INSERT INTO "review_comments" VALUES(1,'aaaa1111','app.py',3,'x = 1','Name it better','open',1.79621542678758215e+09,0.0);
CREATE TABLE sandbox_config (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE sandbox_runs (sandbox TEXT NOT NULL, size TEXT NOT NULL, start REAL NOT NULL, stop REAL,
    PRIMARY KEY (sandbox, start));
CREATE TABLE sandbox_sessions (session_id TEXT PRIMARY KEY, sandbox TEXT NOT NULL, tmux TEXT NOT NULL,
    worktree INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE sandboxes (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL DEFAULT '',
    app TEXT NOT NULL,
    machine TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL,
    size TEXT NOT NULL,
    secret TEXT NOT NULL,
    brain_client TEXT NOT NULL DEFAULT '',
    repo_id TEXT NOT NULL DEFAULT '',
    workdir TEXT NOT NULL DEFAULT '/work',
    finished INTEGER NOT NULL DEFAULT 0,
    destroyed INTEGER NOT NULL DEFAULT 0,
    created REAL NOT NULL
, kind TEXT NOT NULL DEFAULT 'sandbox', name TEXT NOT NULL DEFAULT '', port INTEGER NOT NULL DEFAULT 0, volume_gb INTEGER NOT NULL DEFAULT 0, exposed INTEGER NOT NULL DEFAULT 0, door INTEGER NOT NULL DEFAULT 0, own_app INTEGER NOT NULL DEFAULT 0, persist INTEGER NOT NULL DEFAULT 0);
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    tool TEXT NOT NULL,
    cwd TEXT NOT NULL,
    grp TEXT NOT NULL DEFAULT '',
    created REAL NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
, position INTEGER NOT NULL DEFAULT 0, parent TEXT NOT NULL DEFAULT '', worktree TEXT NOT NULL DEFAULT '', base_repo TEXT NOT NULL DEFAULT '', brain_client TEXT NOT NULL DEFAULT '', start_commit TEXT NOT NULL DEFAULT '', repo_id TEXT NOT NULL DEFAULT '', remote_control INTEGER NOT NULL DEFAULT 0, brain_document INTEGER NOT NULL DEFAULT 0, archived_at REAL NOT NULL DEFAULT 0, role TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '', level TEXT NOT NULL DEFAULT 'auto', access TEXT NOT NULL DEFAULT '', extra_dirs TEXT NOT NULL DEFAULT '[]', os_sandbox INTEGER NOT NULL DEFAULT 0, git_push TEXT NOT NULL DEFAULT '', git_merge TEXT NOT NULL DEFAULT '', secrets TEXT NOT NULL DEFAULT '[]', expert TEXT NOT NULL DEFAULT '', machines_auto INTEGER NOT NULL DEFAULT 0, mcps TEXT NOT NULL DEFAULT '[]');
INSERT INTO "sessions" VALUES('aaaa1111','Lead','claude','/home/you/code/shop','Shop',1.79621542670685791e+09,0,0,'','','','','','',1,0,0.0,'','opus','edits','contained','[]',0,'','','[]','',0,'[]');
INSERT INTO "sessions" VALUES('bbbb2222','Helper','shell','/home/you/code/shop','Shop',1.79621542673059225e+09,0,1,'aaaa1111','','','','','',0,0,0.0,'','','auto','','[]',0,'','','[]','',0,'[]');
INSERT INTO "sessions" VALUES('cccc3333','Old one','codex','/home/you/code/docs','',1.79621542674173927e+09,1,0,'','','','','','',0,0,1763000000.0,'','','auto','','[]',0,'','','[]','',0,'[]');
CREATE TABLE summaries (
    session_id TEXT NOT NULL,
    conversation TEXT NOT NULL DEFAULT '',
    cwd TEXT NOT NULL,
    created REAL NOT NULL,
    path TEXT NOT NULL,
    text TEXT NOT NULL
);
INSERT INTO "summaries" VALUES('aaaa1111','11111111-2222-3333-4444-555555555555','/home/you/code/shop',1.79621542677616667e+09,'/home/you/summary.md','## What was done
A summary.');
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('review_comments',1);
COMMIT;
