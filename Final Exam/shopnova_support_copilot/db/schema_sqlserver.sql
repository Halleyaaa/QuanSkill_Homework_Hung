-- ShopNova Support Copilot, tables for SQL Server. Run by db/setup_db.py; safe to run again (existing tables are kept).
IF OBJECT_ID('dbo.Users') IS NULL CREATE TABLE dbo.Users (
    username        NVARCHAR(30)  NOT NULL CONSTRAINT PK_Users PRIMARY KEY,
    full_name       NVARCHAR(80)  NOT NULL,
    email           NVARCHAR(254) NOT NULL CONSTRAINT UQ_Users_email UNIQUE,
    password_hash   VARCHAR(200)  NOT NULL,          -- scrypt with a random salt; the password itself is never stored
    recovery_hash   VARCHAR(200)  NOT NULL,          -- same, for the recovery code
    failed_attempts INT           NOT NULL CONSTRAINT DF_Users_failed DEFAULT 0,
    locked_until    DATETIME2(0)  NULL,              -- all times are UTC
    created_at      DATETIME2(0)  NOT NULL,
    last_login_at   DATETIME2(0)  NULL
);
IF OBJECT_ID('dbo.Policies') IS NULL CREATE TABLE dbo.Policies (
    kb_id          VARCHAR(10)   NOT NULL CONSTRAINT PK_Policies PRIMARY KEY,
    title_en       NVARCHAR(200) NOT NULL,
    title_vi       NVARCHAR(200) NOT NULL,
    version        VARCHAR(20)   NOT NULL,
    category       VARCHAR(50)   NOT NULL,
    rule_en        NVARCHAR(500) NOT NULL,
    owner          NVARCHAR(100) NOT NULL,
    origin         NVARCHAR(200) NOT NULL,
    last_reviewed  DATE          NOT NULL,
    approved       BIT           NOT NULL
);
IF OBJECT_ID('dbo.PolicySentences') IS NULL CREATE TABLE dbo.PolicySentences (
    kb_id        VARCHAR(10)    NOT NULL CONSTRAINT FK_Sentences_Policies REFERENCES dbo.Policies(kb_id) ON DELETE CASCADE,
    paragraph_no INT            NOT NULL,
    sentence_no  INT            NOT NULL,
    text_en      NVARCHAR(1000) NOT NULL,
    text_vi      NVARCHAR(1000) NOT NULL,
    CONSTRAINT PK_PolicySentences PRIMARY KEY (kb_id, paragraph_no, sentence_no)
);
IF OBJECT_ID('dbo.PolicyExceptions') IS NULL CREATE TABLE dbo.PolicyExceptions (
    kb_id        VARCHAR(10)    NOT NULL CONSTRAINT FK_Exceptions_Policies REFERENCES dbo.Policies(kb_id) ON DELETE CASCADE,
    exception_no INT            NOT NULL,
    text_en      NVARCHAR(1000) NOT NULL,
    text_vi      NVARCHAR(1000) NOT NULL,
    CONSTRAINT PK_PolicyExceptions PRIMARY KEY (kb_id, exception_no)
);
IF OBJECT_ID('dbo.PolicyDecisions') IS NULL CREATE TABLE dbo.PolicyDecisions (
    kb_id       VARCHAR(10)   NOT NULL CONSTRAINT FK_Decisions_Policies REFERENCES dbo.Policies(kb_id) ON DELETE CASCADE,
    decision_no INT           NOT NULL,
    action_en   NVARCHAR(100) NOT NULL,
    action_vi   NVARCHAR(100) NOT NULL,
    intent      NVARCHAR(500) NOT NULL,              -- pattern that recognises the request
    CONSTRAINT PK_PolicyDecisions PRIMARY KEY (kb_id, decision_no)
);
IF OBJECT_ID('dbo.PolicyConditions') IS NULL CREATE TABLE dbo.PolicyConditions (
    kb_id        VARCHAR(10)   NOT NULL,
    decision_no  INT           NOT NULL,
    condition_no INT           NOT NULL,
    fact         VARCHAR(50)   NOT NULL,
    operator     VARCHAR(10)   NOT NULL,
    value_json   NVARCHAR(200) NOT NULL,             -- 30 or ["unused"]
    text_en      NVARCHAR(200) NOT NULL,
    text_vi      NVARCHAR(200) NOT NULL,
    CONSTRAINT PK_PolicyConditions PRIMARY KEY (kb_id, decision_no, condition_no),
    CONSTRAINT FK_Conditions_Decisions FOREIGN KEY (kb_id, decision_no) REFERENCES dbo.PolicyDecisions(kb_id, decision_no) ON DELETE CASCADE
);
IF OBJECT_ID('dbo.Tickets') IS NULL CREATE TABLE dbo.Tickets (
    ticket_id VARCHAR(20)   NOT NULL CONSTRAINT PK_Tickets PRIMARY KEY,
    title     NVARCHAR(200) NOT NULL
);
IF OBJECT_ID('dbo.Notes') IS NULL CREATE TABLE dbo.Notes (
    memory_id       VARCHAR(40)   NOT NULL CONSTRAINT PK_Notes PRIMARY KEY,
    memory_type     VARCHAR(30)   NOT NULL,
    text            NVARCHAR(400) NOT NULL,
    scope_type      VARCHAR(10)   NOT NULL,          -- agent or ticket
    scope_id        NVARCHAR(40)  NOT NULL,          -- username or ticket ID
    source_turn_ids NVARCHAR(MAX) NOT NULL,
    importance      FLOAT         NOT NULL,
    active          BIT           NOT NULL,
    created_at      DATETIME2(6)  NOT NULL,
    updated_at      DATETIME2(6)  NOT NULL,
    expires_at      DATETIME2(6)  NULL,
    INDEX IX_Notes_scope (scope_type, scope_id)
);
IF OBJECT_ID('dbo.UsageEvents') IS NULL CREATE TABLE dbo.UsageEvents (   -- never holds the question or the draft
    event_id    INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_UsageEvents PRIMARY KEY,
    event_time  DATETIME2(0)  NOT NULL,
    event       VARCHAR(20)   NOT NULL,              -- request, wrong_draft or resolved
    request_id  VARCHAR(40)   NOT NULL,
    username    NVARCHAR(30)  NULL,
    status      VARCHAR(20)   NULL,
    review_kind VARCHAR(20)   NULL,
    policies    VARCHAR(200)  NULL,
    latency_ms  FLOAT         NULL,
    INDEX IX_UsageEvents_time (event_time)
);
