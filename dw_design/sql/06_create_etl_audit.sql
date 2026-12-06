/* 06 - ETL audit tables and helper procedures

   etl.Run / etl.LoadLog   every master run gets a RunID; every data flow writes one LoadLog
                           row with its row counts (read / inserted / rejected / filtered out)
   etl.usp_StartRun        called at the start of 00_Master
   etl.usp_LogStep         called by an Execute SQL Task after each data flow
   etl.usp_EndRun          called at the end of 00_Master
   etl.usp_ResetWarehouse  empties the fact and the dimensions before a reload.
                           We can't TRUNCATE the dimensions (the fact's foreign keys point to
                           them), so we DELETE and reseed the identity instead. The -1
                           "Unknown" rows are kept.
   etl.vw_RowReconciliation  row counts of the latest run, used in the ETL report */
USE AidDW;
GO

DROP VIEW IF EXISTS etl.vw_RowReconciliation;
DROP TABLE IF EXISTS etl.LoadLog;
DROP TABLE IF EXISTS etl.Run;
GO

CREATE TABLE etl.Run (
    RunID       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Run PRIMARY KEY,
    StartedAt   DATETIME2(0) NOT NULL CONSTRAINT DF_Run_StartedAt DEFAULT SYSDATETIME(),
    FinishedAt  DATETIME2(0) NULL,
    Status      NVARCHAR(20) NOT NULL CONSTRAINT DF_Run_Status DEFAULT N'Running'
);

CREATE TABLE etl.LoadLog (
    LoadLogID        INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_LoadLog PRIMARY KEY,
    RunID            INT NOT NULL CONSTRAINT FK_LoadLog_Run REFERENCES etl.Run (RunID),
    PackageName      NVARCHAR(100) NOT NULL,
    StepName         NVARCHAR(150) NOT NULL,
    TargetTable      NVARCHAR(100) NOT NULL,
    RowsRead         INT NOT NULL,
    RowsInserted     INT NOT NULL,
    RowsRejected     INT NOT NULL,   -- errors: unreadable lines, failed conversions
    RowsFilteredOut  INT NOT NULL,   -- excluded on purpose: out of scope, duplicates, already loaded
    LoggedAt         DATETIME2(0) NOT NULL CONSTRAINT DF_LoadLog_LoggedAt DEFAULT SYSDATETIME()
);
GO

CREATE OR ALTER PROCEDURE etl.usp_StartRun
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO etl.Run DEFAULT VALUES;
END
GO

CREATE OR ALTER PROCEDURE etl.usp_EndRun
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE etl.Run SET FinishedAt = SYSDATETIME(), Status = N'Succeeded'
    WHERE RunID = (SELECT MAX(RunID) FROM etl.Run);
END
GO

CREATE OR ALTER PROCEDURE etl.usp_LogStep
    @PackageName     NVARCHAR(100),
    @StepName        NVARCHAR(150),
    @TargetTable     NVARCHAR(100),
    @RowsRead        INT,
    @RowsInserted    INT,
    @RowsRejected    INT = 0,
    @RowsFilteredOut INT = 0
AS
BEGIN
    SET NOCOUNT ON;
    -- a package run on its own (outside 00_Master) opens its own run
    IF NOT EXISTS (SELECT 1 FROM etl.Run WHERE Status = N'Running')
        INSERT INTO etl.Run DEFAULT VALUES;

    INSERT INTO etl.LoadLog (RunID, PackageName, StepName, TargetTable, RowsRead, RowsInserted,
                             RowsRejected, RowsFilteredOut)
    VALUES ((SELECT MAX(RunID) FROM etl.Run), @PackageName, @StepName, @TargetTable,
            @RowsRead, @RowsInserted, @RowsRejected, @RowsFilteredOut);
END
GO

CREATE OR ALTER PROCEDURE etl.usp_ResetWarehouse
AS
BEGIN
    SET NOCOUNT ON;
    TRUNCATE TABLE dw.FactAidFlow;

    DELETE FROM dw.DimDonor     WHERE DonorKey     <> -1;
    DELETE FROM dw.DimRecipient WHERE RecipientKey <> -1;
    DELETE FROM dw.DimSector    WHERE SectorKey    <> -1;
    DELETE FROM dw.DimFlowType  WHERE FlowTypeKey  <> -1;
    DELETE FROM dw.DimChannel   WHERE ChannelKey   <> -1;

    DBCC CHECKIDENT ('dw.DimDonor',     RESEED, 0) WITH NO_INFOMSGS;
    DBCC CHECKIDENT ('dw.DimRecipient', RESEED, 0) WITH NO_INFOMSGS;
    DBCC CHECKIDENT ('dw.DimSector',    RESEED, 0) WITH NO_INFOMSGS;
    DBCC CHECKIDENT ('dw.DimFlowType',  RESEED, 0) WITH NO_INFOMSGS;
    DBCC CHECKIDENT ('dw.DimChannel',   RESEED, 0) WITH NO_INFOMSGS;
END
GO

CREATE VIEW etl.vw_RowReconciliation
AS
SELECT l.RunID, l.LoggedAt, l.PackageName, l.StepName, l.TargetTable,
       l.RowsRead, l.RowsInserted, l.RowsRejected, l.RowsFilteredOut,
       l.RowsRead - (l.RowsInserted + l.RowsRejected + l.RowsFilteredOut) AS Difference
FROM etl.LoadLog AS l
WHERE l.RunID = (SELECT MAX(RunID) FROM etl.LoadLog);
GO
