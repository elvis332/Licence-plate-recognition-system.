-- Apply only to the separately provisioned SanderLPR database.
IF DB_NAME() <> N'SanderLPR' THROW 51000,'Wrong database',1;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS(SELECT 1 FROM dbo.schema_migrations WHERE version=2) THROW 51001,'Apply 002 first',1;
IF NOT EXISTS(SELECT 1 FROM dbo.schema_migrations WHERE version=3)
BEGIN
 CREATE TABLE dbo.visitor_requests(
 id bigint IDENTITY PRIMARY KEY,plate varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
 origin varchar(8) NOT NULL CHECK(origin IN ('CAMERA','INTERCOM')),
 event_id bigint NULL,camera_id bigint NULL,created_at datetimeoffset(3) NOT NULL,
 last_seen_at datetimeoffset(3) NOT NULL,expires_at datetimeoffset(3) NOT NULL,
 status varchar(8) NOT NULL CHECK(status IN ('PENDING','APPROVED','DENIED','EXPIRED')),
 resolved_by nvarchar(128) NULL,resolved_at datetimeoffset(3) NULL,reason nvarchar(200) NOT NULL DEFAULT '');
 CREATE INDEX IX_visitor_request_plate ON dbo.visitor_requests(plate,status,expires_at);
 CREATE TABLE dbo.visitor_permits(
 id bigint IDENTITY PRIMARY KEY,plate varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
 category varchar(10) NOT NULL CHECK(category IN ('GUEST','CUSTOMER','TAXI','DELIVERY','CONTRACTOR')),
 visitor_name nvarchar(100) NOT NULL,host nvarchar(120) NOT NULL,purpose nvarchar(200) NOT NULL,
 vehicle_kind varchar(10) NOT NULL CHECK(vehicle_kind IN ('CAR','MOTORCYCLE')),
 b1 bit NOT NULL,starts_at datetimeoffset(3) NOT NULL,ends_at datetimeoffset(3) NOT NULL,
 revoked_at datetimeoffset(3) NULL,created_by nvarchar(128) NOT NULL,created_at datetimeoffset(3) NOT NULL,
 request_id bigint NULL REFERENCES dbo.visitor_requests(id),
 CHECK(ends_at>starts_at),CHECK(b1=0 OR category NOT IN ('TAXI','DELIVERY')));
 CREATE UNIQUE INDEX UX_visitor_request_permit ON dbo.visitor_permits(request_id) WHERE request_id IS NOT NULL;
 CREATE INDEX IX_visitor_permit_plate ON dbo.visitor_permits(plate,starts_at,ends_at);
 CREATE TABLE dbo.visitor_parking(vehicle_kind varchar(10) PRIMARY KEY CHECK(vehicle_kind IN ('CAR','MOTORCYCLE')),capacity int NOT NULL CHECK(capacity BETWEEN 0 AND 500));
 INSERT dbo.visitor_parking VALUES('CAR',0),('MOTORCYCLE',0);
 ALTER TABLE dbo.events ADD visitor_permit_id bigint NULL REFERENCES dbo.visitor_permits(id);
 INSERT dbo.schema_migrations(version) VALUES(3);
END;
COMMIT TRANSACTION;
