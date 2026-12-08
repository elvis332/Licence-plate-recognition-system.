-- REVIEW ONLY: Valen creates SanderLPR; apply only after approved schema review.
-- No cross-database write, no login creation, no secrets. EMS ID type must be confirmed.
IF DB_NAME() <> N'SanderLPR'
    THROW 51000, 'Migration must target SanderLPR only', 1;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.schema_migrations', N'U') IS NULL
    CREATE TABLE dbo.schema_migrations(version int PRIMARY KEY, applied_at datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET());
IF NOT EXISTS (SELECT 1 FROM dbo.schema_migrations WHERE version=1)
BEGIN
    CREATE TABLE dbo.lpr_permissions(
        ems_user_id nvarchar(128) NOT NULL PRIMARY KEY,
        role varchar(8) NOT NULL CHECK(role IN ('QUERY','ADMIN')),
        assigned_by nvarchar(128) NOT NULL,
        assigned_at datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
    );
    CREATE TABLE dbo.vehicles(
        id bigint IDENTITY PRIMARY KEY,
        plate varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
        owner nvarchar(200) NOT NULL,
        owner_kind varchar(8) NOT NULL CHECK(owner_kind IN ('EMPLOYEE','CUSTOMER')),
        vehicle_kind varchar(10) NOT NULL CHECK(vehicle_kind IN ('CAR','MOTORCYCLE')),
        restricted_access bit NOT NULL DEFAULT 0,
        active bit NOT NULL DEFAULT 1,
        expires_on date NULL,
        created_at datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
        updated_at datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
    );
    CREATE TABLE dbo.access_points(
        id varchar(16) PRIMARY KEY,
        equipment varchar(16) NOT NULL CHECK(equipment IN ('BARRIER','SHUTTER')),
        schedule_mode varchar(16) NOT NULL CHECK(schedule_mode IN ('ALL_DAY','WORK_HOURS_OPEN')),
        control_enabled bit NOT NULL DEFAULT 0 CHECK(control_enabled=0)
    );
    INSERT INTO dbo.access_points(id,equipment,schedule_mode) VALUES
        ('FRONT','BARRIER','ALL_DAY'),('B1_CAR','SHUTTER','WORK_HOURS_OPEN'),('B1_MOTO','SHUTTER','WORK_HOURS_OPEN');
    CREATE TABLE dbo.cameras(
        id bigint IDENTITY PRIMARY KEY,
        access_point_id varchar(16) NOT NULL REFERENCES dbo.access_points(id),
        name nvarchar(100) NOT NULL,
        source_secret_ref nvarchar(256) NOT NULL,
        direction varchar(12) NOT NULL CHECK(direction IN ('ENTRY','EXIT','UNSPECIFIED')),
        enabled bit NOT NULL DEFAULT 0,
        roi_left tinyint NOT NULL DEFAULT 0,
        roi_top tinyint NOT NULL DEFAULT 0,
        roi_width tinyint NOT NULL DEFAULT 100,
        roi_height tinyint NOT NULL DEFAULT 100,
        CHECK(roi_width>=10 AND roi_height>=10 AND roi_left+roi_width<=100 AND roi_top+roi_height<=100)
    );
    CREATE TABLE dbo.events(
        id bigint IDENTITY PRIMARY KEY,
        observation_id uniqueidentifier NOT NULL UNIQUE,
        camera_id bigint NOT NULL REFERENCES dbo.cameras(id),
        plate varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        direction varchar(12) NOT NULL CHECK(direction IN ('ENTRY','EXIT','UNSPECIFIED')),
        decision varchar(10) NOT NULL CHECK(decision IN ('AUTHORIZED','DENIED','UNVERIFIED')),
        confidence decimal(5,4) NOT NULL CHECK(confidence BETWEEN 0 AND 1),
        occurred_at datetimeoffset(3) NOT NULL,
        recorded_at datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
        crop_relative_path nvarchar(512) NULL,
        crop_expires_at datetimeoffset(3) NULL
    );
    CREATE INDEX IX_events_time ON dbo.events(occurred_at DESC);
    CREATE INDEX IX_events_plate_time ON dbo.events(plate,occurred_at DESC);
    CREATE TABLE dbo.audit_log(
        id bigint IDENTITY PRIMARY KEY,
        actor_ems_user_id nvarchar(128) NOT NULL,
        action nvarchar(64) NOT NULL,
        target nvarchar(128) NOT NULL,
        occurred_at datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
        detail_json nvarchar(max) NULL CHECK(detail_json IS NULL OR ISJSON(detail_json)=1)
    );
    CREATE TABLE dbo.retention_settings(
        id tinyint PRIMARY KEY CHECK(id=1),
        event_days int NULL CHECK(event_days IS NULL OR event_days>0),
        crop_days int NOT NULL DEFAULT 180 CHECK(crop_days>0)
    );
    INSERT dbo.retention_settings(id,event_days,crop_days) VALUES(1,NULL,180);
    INSERT dbo.schema_migrations(version) VALUES(1);
END;
COMMIT TRANSACTION;
