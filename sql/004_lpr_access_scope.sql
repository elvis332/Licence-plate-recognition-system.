-- Only on SanderLPR. Preserve permanent access scope and event lane.
IF DB_NAME() <> N'SanderLPR' THROW 51000,'Wrong database',1;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS(SELECT 1 FROM dbo.schema_migrations WHERE version=3) THROW 51001,'Apply 003 first',1;
IF NOT EXISTS(SELECT 1 FROM dbo.schema_migrations WHERE version=4)
BEGIN
 ALTER TABLE dbo.vehicles ADD zones varchar(5) NOT NULL CONSTRAINT DF_vehicle_zones DEFAULT 'BOTH';
 EXEC(N'ALTER TABLE dbo.vehicles ADD CONSTRAINT CK_vehicle_zones CHECK(zones IN (''B1'',''FRONT'',''BOTH''))');
 ALTER TABLE dbo.events ADD lane_id varchar(16) NULL REFERENCES dbo.access_points(id);
 -- Prior observations lack a historical lane snapshot; leave it unknown.
 INSERT dbo.schema_migrations(version) VALUES(4);
END;
COMMIT TRANSACTION;
