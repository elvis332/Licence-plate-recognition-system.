-- Review migration; only on separately provisioned SanderLPR database.
IF DB_NAME() <> N'SanderLPR'
    THROW 51000, 'Migration must target SanderLPR only', 1;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS (SELECT 1 FROM dbo.schema_migrations WHERE version=1)
    THROW 51001, 'Apply migration 001 first', 1;
IF NOT EXISTS (SELECT 1 FROM dbo.schema_migrations WHERE version=2)
BEGIN
    CREATE TABLE dbo.lane_schedules(
        lane_id varchar(16) PRIMARY KEY REFERENCES dbo.access_points(id),
        settings nvarchar(max) NOT NULL CHECK(ISJSON(settings)=1),
        CHECK(lane_id IN ('B1_CAR','B1_MOTO'))
    );
    ALTER TABLE dbo.events ADD crop_status varchar(16) NOT NULL CONSTRAINT DF_events_crop_status DEFAULT 'NOT_CAPTURED';
    EXEC(N'ALTER TABLE dbo.events ADD CONSTRAINT CK_events_crop_status CHECK(crop_status IN (''NOT_CAPTURED'',''SAVED'',''MISSING'',''WRITE_FAILED'',''EXPIRED'',''DISABLED''))');
    INSERT dbo.schema_migrations(version) VALUES(2);
END;
COMMIT TRANSACTION;
