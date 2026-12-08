IF DB_NAME() <> N'SanderLPR' THROW 51000,'Wrong database',1;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS(SELECT 1 FROM dbo.schema_migrations WHERE version=4) THROW 51001,'Apply 004 first',1;
IF NOT EXISTS(SELECT 1 FROM dbo.schema_migrations WHERE version=5)
BEGIN
 CREATE TABLE dbo.operational_alerts(
 id bigint IDENTITY PRIMARY KEY,alert_key varchar(160) NOT NULL,
 severity varchar(8) NOT NULL CHECK(severity IN ('warning','critical')),
 first_at datetimeoffset(3) NOT NULL,last_at datetimeoffset(3) NOT NULL,
 cleared_at datetimeoffset(3) NULL,acknowledged_by nvarchar(128) NULL,acknowledged_at datetimeoffset(3) NULL);
 CREATE UNIQUE INDEX UX_active_operational_alert ON dbo.operational_alerts(alert_key) WHERE cleared_at IS NULL;
 INSERT dbo.schema_migrations(version) VALUES(5);
END;
COMMIT TRANSACTION;
