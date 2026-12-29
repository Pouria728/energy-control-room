if schema_id('raw') is null exec('create schema raw');
if schema_id('ops') is null exec('create schema ops');
if schema_id('clean') is null exec('create schema clean');
if schema_id('report') is null exec('create schema report');
GO
-- datetimeoffset keys compare as instants, so both 02:00 hours of the October clock change survive.
if object_id('raw.demand') is null
create table raw.demand (
    ts datetimeoffset(0) not null primary key,
    value_mwh float null,
    loaded_at datetime2(0) not null default sysutcdatetime(),
    updated_at datetime2(0) null);

if object_id('raw.generation') is null
create table raw.generation (
    ts datetimeoffset(0) not null,
    technology_id varchar(20) not null,
    technology nvarchar(80) not null,
    technology_type nvarchar(40) null,
    value_mwh float null,
    loaded_at datetime2(0) not null default sysutcdatetime(),
    updated_at datetime2(0) null,
    primary key (ts, technology_id));

if object_id('raw.price') is null
create table raw.price (
    ts datetimeoffset(0) not null,
    series_id varchar(20) not null,
    series nvarchar(80) not null,
    value_eur_mwh float null,
    loaded_at datetime2(0) not null default sysutcdatetime(),
    updated_at datetime2(0) null,
    primary key (ts, series_id));

if object_id('raw.weather') is null
create table raw.weather (
    ts datetimeoffset(0) not null,
    city varchar(40) not null,
    temperature_c float null,
    temperature_forecast_c float null,  -- issued two days before ts
    loaded_at datetime2(0) not null default sysutcdatetime(),
    updated_at datetime2(0) null,
    primary key (ts, city));

if object_id('ops.load_log') is null
create table ops.load_log (
    id int identity primary key,
    source varchar(20) not null,
    window_start date not null,
    window_end date not null,
    status varchar(10) not null,
    rows_changed int null,
    error nvarchar(1000) null,
    finished_at datetime2(0) not null default sysutcdatetime());

if object_id('ops.demand_forecast') is null
create table ops.demand_forecast (
    ts datetimeoffset(0) not null,
    run_type varchar(10) not null,      -- 'backtest' or 'live'
    baseline_mwh float null,
    model_mwh float null,
    loaded_at datetime2(0) not null default sysutcdatetime(),
    updated_at datetime2(0) null,
    primary key (ts, run_type));

if object_id('ops.alert_log') is null
create table ops.alert_log (
    alert_date date not null,
    kind varchar(40) not null,
    message nvarchar(500) not null,
    created_at datetime2(0) not null default sysutcdatetime(),
    primary key (alert_date, kind));
GO
-- The assistant's identity: SELECT on the report schema and nothing else.
if database_principal_id('assistant_reader') is null
    create user assistant_reader without login;
grant select on schema::report to assistant_reader;
GO
