/* AidDW - complete creation script (scripts 01 to 06 in one file).
   Following the Aid - Yessin Cheikhrouhou, Nour Douzi. Run in SSMS on SQL Server 2022/2025. */

-- =============================================================== 01_create_database.sql
/* =====================================================================
   Following the Aid: data warehouse
   01. Database and schemas
   ---------------------------------------------------------------------
   Database : AidDW (SQL Server 2025)
   Schemas  : stg  -> landing (raw text) and cleaned staging tables
              dw   -> star schema (dimensions + fact)
              etl  -> ETL audit / row-count reconciliation
   Safe to re-run: objects are created only if missing.
   ===================================================================== */
USE master;
GO

IF DB_ID(N'AidDW') IS NULL
BEGIN
    CREATE DATABASE AidDW;
END
GO

-- Staging is reloaded on every run, so full logging is not needed.
ALTER DATABASE AidDW SET RECOVERY SIMPLE;
GO

USE AidDW;
GO

IF SCHEMA_ID(N'stg') IS NULL EXEC (N'CREATE SCHEMA stg AUTHORIZATION dbo;');
IF SCHEMA_ID(N'dw')  IS NULL EXEC (N'CREATE SCHEMA dw  AUTHORIZATION dbo;');
IF SCHEMA_ID(N'etl') IS NULL EXEC (N'CREATE SCHEMA etl AUTHORIZATION dbo;');
GO
GO

-- =============================================================== 02_create_staging.sql
/* =====================================================================
   Following the Aid: data warehouse
   02. Staging area
   ---------------------------------------------------------------------
   stg.CRS_Raw     Landing table. One row per line of the six OECD CRS
                   yearly files (2019-2024), ALL regions, stored as text
                   exactly as read (no conversion). Loaded by SSIS
                   package 01_Load_Staging (truncate + load).
   stg.CRS_Reject  Lines the SSIS flat-file parser could not read
                   (wrong number of fields, bad quoting...).
   stg.CRS_Clean   Cleaned, typed, de-duplicated MENA subset. Loaded by
                   SSIS package 02_Clean_Staging. Source of every
                   dimension and of the fact table.
   stg.Lkp_*       Code lists from the OECD CRS codebook (Excel source).

   Column widths come from etl/profiling/column_widths.csv (measured
   max length over 2.15 M rows) plus headroom.
   ===================================================================== */
USE AidDW;
GO

/* ---------------------------------------------------------------------
   Landing table: raw text, columns kept from the 102 source columns.
   Columns not needed for analysis (long descriptions, loan terms, PSI
   descriptions, national-currency amounts...) are not loaded.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS stg.CRS_Raw;
CREATE TABLE stg.CRS_Raw (
    SourceFile            NVARCHAR(260) NOT NULL,   -- file name, set by the SSIS loop
    LoadDateTime          DATETIME2(0)  NOT NULL CONSTRAINT DF_CRS_Raw_LoadDateTime DEFAULT SYSDATETIME(),
    [Year]                NVARCHAR(10)  NULL,
    DonorCode             NVARCHAR(10)  NULL,
    DEDonorcode           NVARCHAR(20)  NULL,
    DonorName             NVARCHAR(100) NULL,
    AgencyCode            NVARCHAR(10)  NULL,
    AgencyName            NVARCHAR(150) NULL,
    CrsID                 NVARCHAR(30)  NULL,
    ProjectNumber         NVARCHAR(60)  NULL,
    InitialReport         NVARCHAR(5)   NULL,
    RecipientCode         NVARCHAR(10)  NULL,
    DERecipientcode       NVARCHAR(10)  NULL,
    RecipientName         NVARCHAR(60)  NULL,
    RegionCode            NVARCHAR(10)  NULL,
    RegionName            NVARCHAR(50)  NULL,
    IncomegroupCode       NVARCHAR(10)  NULL,
    IncomegroupName       NVARCHAR(50)  NULL,
    FlowCode              NVARCHAR(5)   NULL,
    FlowName              NVARCHAR(60)  NULL,
    Bi_Multi              NVARCHAR(5)   NULL,
    Category              NVARCHAR(5)   NULL,
    Finance_T             NVARCHAR(10)  NULL,
    Aid_T                 NVARCHAR(10)  NULL,
    USD_Commitment        NVARCHAR(30)  NULL,
    USD_Disbursement      NVARCHAR(30)  NULL,
    USD_Received          NVARCHAR(30)  NULL,
    USD_Commitment_Defl   NVARCHAR(30)  NULL,
    USD_Disbursement_Defl NVARCHAR(30)  NULL,
    USD_GrantEquiv        NVARCHAR(30)  NULL,
    ShortDescription      NVARCHAR(200) NULL,
    ProjectTitle          NVARCHAR(400) NULL,
    PurposeCode           NVARCHAR(10)  NULL,
    PurposeName           NVARCHAR(120) NULL,
    SectorCode            NVARCHAR(10)  NULL,
    SectorName            NVARCHAR(100) NULL,
    ChannelCode           NVARCHAR(10)  NULL,
    ChannelName           NVARCHAR(300) NULL,
    ParentChannelCode     NVARCHAR(10)  NULL,
    ExpectedStartDate     NVARCHAR(20)  NULL,
    CompletionDate        NVARCHAR(20)  NULL,
    CommitmentDate        NVARCHAR(20)  NULL,
    Gender                NVARCHAR(5)   NULL,
    Environment           NVARCHAR(5)   NULL,
    ClimateMitigation     NVARCHAR(5)   NULL,
    ClimateAdaptation     NVARCHAR(5)   NULL,
    Biodiversity          NVARCHAR(5)   NULL,
    Desertification       NVARCHAR(5)   NULL,
    Nutrition             NVARCHAR(5)   NULL,
    Disability            NVARCHAR(5)   NULL
);
GO

/* Rows the flat-file source rejected (SSIS error output). */
DROP TABLE IF EXISTS stg.CRS_Reject;
CREATE TABLE stg.CRS_Reject (
    RejectID       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_CRS_Reject PRIMARY KEY,
    SourceFile     NVARCHAR(260)  NULL,
    ErrorCode      INT            NULL,
    ErrorColumn    INT            NULL,
    RawLine        NVARCHAR(MAX)  NULL,
    RejectStage    NVARCHAR(50)   NOT NULL CONSTRAINT DF_CRS_Reject_Stage DEFAULT N'Flat file parse',
    LoadDateTime   DATETIME2(0)   NOT NULL CONSTRAINT DF_CRS_Reject_LoadDateTime DEFAULT SYSDATETIME()
);
GO

/* ---------------------------------------------------------------------
   Cleaned staging: MENA scope only, typed, trimmed, defaults applied,
   exact duplicates removed. One row = one CRS activity record.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS stg.CRS_Clean;
CREATE TABLE stg.CRS_Clean (
    CleanRowID              INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_CRS_Clean PRIMARY KEY,
    SourceFile              NVARCHAR(260)  NOT NULL,
    ReportingYear           SMALLINT       NOT NULL,
    -- donor
    DonorCode               INT            NOT NULL,
    DonorISOCode            NVARCHAR(20)   NULL,      -- DEDonorcode
    DonorName               NVARCHAR(100)  NOT NULL,
    DonorType               NVARCHAR(40)   NOT NULL,  -- derived from DEDonorcode
    AgencyCode              INT            NOT NULL,  -- blank -> 0
    AgencyName              NVARCHAR(150)  NOT NULL,  -- blank -> 'Unspecified agency'
    -- recipient
    RecipientCode           INT            NOT NULL,
    RecipientISOCode        NVARCHAR(10)   NULL,      -- DERecipientcode (ISO-3 for countries)
    RecipientName           NVARCHAR(60)   NOT NULL,
    RegionCode              INT            NULL,
    RegionName              NVARCHAR(50)   NOT NULL,
    IncomeGroupName         NVARCHAR(50)   NOT NULL,  -- blank -> 'Unspecified'
    -- flow type
    CategoryCode            SMALLINT       NOT NULL,
    FlowCode                SMALLINT       NOT NULL,
    FlowName                NVARCHAR(60)   NOT NULL,
    FinanceTypeCode         SMALLINT       NOT NULL,
    AidTypeCode             NVARCHAR(10)   NOT NULL,  -- blank -> 'UNK'
    BiMultiCode             TINYINT        NULL,
    -- sector
    PurposeCode             INT            NOT NULL,
    PurposeName             NVARCHAR(120)  NOT NULL,
    SectorCode              INT            NULL,
    SectorName              NVARCHAR(100)  NOT NULL,  -- prefix like 'I.5.a.' removed
    SectorGroupCode         NVARCHAR(10)   NULL,      -- prefix like 'I.5.a.'
    -- channel
    ChannelCode             INT            NOT NULL,  -- blank -> 0
    ChannelName             NVARCHAR(300)  NOT NULL,  -- blank -> 'Unspecified channel'
    ParentChannelCode       INT            NULL,
    -- degenerate attributes
    CrsID                   NVARCHAR(30)   NULL,
    ProjectNumber           NVARCHAR(60)   NULL,
    ProjectTitle            NVARCHAR(400)  NOT NULL,  -- blank -> short description -> 'Not provided'
    -- dates
    CommitmentDate          DATE           NULL,
    ExpectedStartDate       DATE           NULL,
    CompletionDate          DATE           NULL,
    -- measures (USD millions)
    USD_Commitment          DECIMAL(19,6)  NOT NULL,  -- blank -> 0
    USD_Disbursement        DECIMAL(19,6)  NOT NULL,
    USD_Received            DECIMAL(19,6)  NOT NULL,
    USD_Commitment_Defl     DECIMAL(19,6)  NOT NULL,
    USD_Disbursement_Defl   DECIMAL(19,6)  NOT NULL,
    USD_GrantEquiv          DECIMAL(19,6)  NOT NULL,
    IsCommitmentBlank       BIT            NOT NULL,
    IsDisbursementBlank     BIT            NOT NULL,
    -- policy markers: 0 not targeted, 1 significant, 2 principal, NULL not screened
    GenderMarker            TINYINT        NULL,
    EnvironmentMarker       TINYINT        NULL,
    ClimateMitigationMarker TINYINT        NULL,
    ClimateAdaptationMarker TINYINT        NULL,
    BiodiversityMarker      TINYINT        NULL,
    DesertificationMarker   TINYINT        NULL,
    NutritionMarker         TINYINT        NULL,
    DisabilityMarker        TINYINT        NULL,
    LoadDateTime            DATETIME2(0)   NOT NULL CONSTRAINT DF_CRS_Clean_LoadDateTime DEFAULT SYSDATETIME()
);
GO

/* ---------------------------------------------------------------------
   Code lists from the OECD CRS codebook (second source, Excel).
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS stg.Lkp_AidType;
CREATE TABLE stg.Lkp_AidType (
    AidTypeCode  NVARCHAR(10)  NOT NULL CONSTRAINT PK_Lkp_AidType PRIMARY KEY,
    AidTypeName  NVARCHAR(200) NOT NULL
);

DROP TABLE IF EXISTS stg.Lkp_FinanceType;
CREATE TABLE stg.Lkp_FinanceType (
    FinanceTypeCode  SMALLINT      NOT NULL CONSTRAINT PK_Lkp_FinanceType PRIMARY KEY,
    FinanceTypeName  NVARCHAR(200) NOT NULL
);

DROP TABLE IF EXISTS stg.Lkp_Category;
CREATE TABLE stg.Lkp_Category (
    CategoryCode  SMALLINT      NOT NULL CONSTRAINT PK_Lkp_Category PRIMARY KEY,
    CategoryName  NVARCHAR(200) NOT NULL
);

DROP TABLE IF EXISTS stg.Lkp_BiMulti;
CREATE TABLE stg.Lkp_BiMulti (
    BiMultiCode  TINYINT       NOT NULL CONSTRAINT PK_Lkp_BiMulti PRIMARY KEY,
    BiMultiName  NVARCHAR(200) NOT NULL
);

DROP TABLE IF EXISTS stg.Lkp_DonorGroup;
CREATE TABLE stg.Lkp_DonorGroup (
    DonorCode   INT          NOT NULL CONSTRAINT PK_Lkp_DonorGroup PRIMARY KEY,
    DonorGroup  NVARCHAR(40) NOT NULL   -- DAC member / Multilateral organisation / Non-DAC country / Private donor
);

DROP TABLE IF EXISTS stg.Lkp_ChannelCategory;
CREATE TABLE stg.Lkp_ChannelCategory (
    ChannelCategoryCode  INT           NOT NULL CONSTRAINT PK_Lkp_ChannelCategory PRIMARY KEY,  -- 10000, 20000, ...
    ChannelCategoryName  NVARCHAR(100) NOT NULL
);
GO
GO

-- =============================================================== 03_create_dimensions.sql
/* =====================================================================
   Following the Aid: data warehouse
   03. Dimension tables (star schema)
   ---------------------------------------------------------------------
   - Every dimension has an INT surrogate key (IDENTITY) and keeps the
     source code(s) as the business / natural key (UNIQUE constraint).
   - Every dimension has an "Unknown" member with key -1. The fact load
     maps failed lookups to -1 instead of losing rows.
   - The fact table is dropped first (script 04 re-creates it) because
     its foreign keys reference these tables.
   ===================================================================== */
USE AidDW;
GO

DROP TABLE IF EXISTS dw.FactAidFlow;
GO

/* ---------------------------------------------------------------------
   DimDate: calendar 1970-01-01 .. 2035-12-31 (populated by script 05).
   Hierarchy: Year > Quarter > Month > Day.
   Role-playing: used as Reporting Date and as Commitment Date.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS dw.DimDate;
CREATE TABLE dw.DimDate (
    DateKey           INT           NOT NULL CONSTRAINT PK_DimDate PRIMARY KEY,  -- yyyymmdd, -1 = unknown
    FullDate          DATE          NULL,
    [Year]            SMALLINT      NULL,
    QuarterNumber     TINYINT       NULL,
    QuarterName       NVARCHAR(2)   NULL,   -- Q1..Q4
    YearQuarter       NVARCHAR(7)   NULL,   -- 2024-Q1
    MonthNumber       TINYINT       NULL,
    MonthName         NVARCHAR(10)  NULL,
    MonthShortName    NVARCHAR(3)   NULL,
    YearMonth         INT           NULL,   -- 202403 (sort key)
    YearMonthName     NVARCHAR(8)   NULL,   -- 2024-03
    DayOfMonth        TINYINT       NULL,
    DayOfWeekNumber   TINYINT       NULL,   -- 1 = Monday
    DayName           NVARCHAR(10)  NULL,
    IsWeekend         BIT           NULL,
    PeriodPhase       NVARCHAR(30)  NULL    -- Pre-COVID / COVID / Recovery (business period)
);
GO

/* ---------------------------------------------------------------------
   DimDonor: one row per donor + agency.
   Hierarchy: Donor Type > Donor > Agency.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS dw.DimDonor;
CREATE TABLE dw.DimDonor (
    DonorKey      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimDonor PRIMARY KEY,
    DonorCode     INT            NOT NULL,
    AgencyCode    INT            NOT NULL,
    DonorISOCode  NVARCHAR(20)   NULL,
    DonorName     NVARCHAR(100)  NOT NULL,
    AgencyName    NVARCHAR(150)  NOT NULL,
    DonorGroup    NVARCHAR(40)   NOT NULL,   -- official OECD list: DAC member, multilateral, non-DAC, private
    DonorType     NVARCHAR(40)   NOT NULL,   -- finer family: UN, World Bank Group, Arab & OPEC funds ...
    CONSTRAINT UQ_DimDonor_Natural UNIQUE (DonorCode, AgencyCode)
);
GO

/* ---------------------------------------------------------------------
   DimRecipient: one row per recipient country / regional bucket.
   Hierarchy: Region > Recipient.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS dw.DimRecipient;
CREATE TABLE dw.DimRecipient (
    RecipientKey      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimRecipient PRIMARY KEY,
    RecipientCode     INT           NOT NULL CONSTRAINT UQ_DimRecipient_Code UNIQUE,
    RecipientISOCode  NVARCHAR(10)  NULL,
    RecipientName     NVARCHAR(60)  NOT NULL,
    MapCountryName    NVARCHAR(60)  NULL,      -- name Power BI maps recognise (NULL for regional buckets)
    RegionCode        INT           NULL,
    RegionName        NVARCHAR(50)  NOT NULL,
    SubRegion         NVARCHAR(30)  NOT NULL,  -- Maghreb / Mashreq / Gulf & Other
    IncomeGroupName   NVARCHAR(50)  NOT NULL,
    IsRegionalBucket  BIT           NOT NULL,  -- 1 = "..., regional" (not a country)
    IsTunisia         BIT           NOT NULL
);
GO

/* ---------------------------------------------------------------------
   DimSector: one row per CRS purpose code.
   Hierarchy: Sector Pillar > Sector > Purpose.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS dw.DimSector;
CREATE TABLE dw.DimSector (
    SectorKey        INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimSector PRIMARY KEY,
    PurposeCode      INT            NOT NULL CONSTRAINT UQ_DimSector_Purpose UNIQUE,
    PurposeName      NVARCHAR(120)  NOT NULL,
    SectorCode       INT            NULL,
    SectorName       NVARCHAR(100)  NOT NULL,
    SectorGroupCode  NVARCHAR(10)   NULL,      -- e.g. I.5.a.
    SectorPillar     NVARCHAR(60)   NOT NULL   -- e.g. I. Social Infrastructure & Services
);
GO

/* ---------------------------------------------------------------------
   DimFlowType: one row per combination of category, flow, finance type
   and aid type.
   Hierarchy: Category > Flow > Finance Type > Aid Type.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS dw.DimFlowType;
CREATE TABLE dw.DimFlowType (
    FlowTypeKey          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimFlowType PRIMARY KEY,
    CategoryCode         SMALLINT       NOT NULL,
    CategoryName         NVARCHAR(200)  NOT NULL,
    FlowCode             SMALLINT       NOT NULL,
    FlowName             NVARCHAR(60)   NOT NULL,
    FinanceTypeCode      SMALLINT       NOT NULL,
    FinanceTypeName      NVARCHAR(200)  NOT NULL,
    AidTypeCode          NVARCHAR(10)   NOT NULL,
    AidTypeName          NVARCHAR(200)  NOT NULL,
    FinancingInstrument  NVARCHAR(30)   NOT NULL,  -- Grant / Loan / Equity & other
    CONSTRAINT UQ_DimFlowType_Natural UNIQUE (CategoryCode, FlowCode, FinanceTypeCode, AidTypeCode)
);
GO

/* ---------------------------------------------------------------------
   DimChannel: one row per channel of delivery.
   Hierarchy: Channel Category > Channel.
   --------------------------------------------------------------------- */
DROP TABLE IF EXISTS dw.DimChannel;
CREATE TABLE dw.DimChannel (
    ChannelKey           INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_DimChannel PRIMARY KEY,
    ChannelCode          INT            NOT NULL CONSTRAINT UQ_DimChannel_Code UNIQUE,
    ChannelName          NVARCHAR(300)  NOT NULL,
    ParentChannelCode    INT            NULL,
    ChannelCategoryName  NVARCHAR(100)  NOT NULL
);
GO

/* ---------------------------------------------------------------------
   Unknown members (key -1)
   --------------------------------------------------------------------- */
INSERT INTO dw.DimDate (DateKey, PeriodPhase) VALUES (-1, N'Unknown');

SET IDENTITY_INSERT dw.DimDonor ON;
INSERT INTO dw.DimDonor (DonorKey, DonorCode, AgencyCode, DonorISOCode, DonorName, AgencyName, DonorGroup, DonorType)
VALUES (-1, -1, -1, NULL, N'Unknown donor', N'Unknown agency', N'Unknown', N'Unknown');
SET IDENTITY_INSERT dw.DimDonor OFF;

SET IDENTITY_INSERT dw.DimRecipient ON;
INSERT INTO dw.DimRecipient (RecipientKey, RecipientCode, RecipientISOCode, RecipientName, MapCountryName, RegionCode,
                             RegionName, SubRegion, IncomeGroupName, IsRegionalBucket, IsTunisia)
VALUES (-1, -1, NULL, N'Unknown recipient', NULL, NULL, N'Unknown', N'Unknown', N'Unknown', 0, 0);
SET IDENTITY_INSERT dw.DimRecipient OFF;

SET IDENTITY_INSERT dw.DimSector ON;
INSERT INTO dw.DimSector (SectorKey, PurposeCode, PurposeName, SectorCode, SectorName, SectorGroupCode, SectorPillar)
VALUES (-1, -1, N'Unknown purpose', NULL, N'Unknown sector', NULL, N'Unknown');
SET IDENTITY_INSERT dw.DimSector OFF;

SET IDENTITY_INSERT dw.DimFlowType ON;
INSERT INTO dw.DimFlowType (FlowTypeKey, CategoryCode, CategoryName, FlowCode, FlowName, FinanceTypeCode,
                            FinanceTypeName, AidTypeCode, AidTypeName, FinancingInstrument)
VALUES (-1, -1, N'Unknown', -1, N'Unknown', -1, N'Unknown', N'UNK', N'Unknown', N'Unknown');
SET IDENTITY_INSERT dw.DimFlowType OFF;

SET IDENTITY_INSERT dw.DimChannel ON;
INSERT INTO dw.DimChannel (ChannelKey, ChannelCode, ChannelName, ParentChannelCode, ChannelCategoryName)
VALUES (-1, -1, N'Unknown channel', NULL, N'Unknown');
SET IDENTITY_INSERT dw.DimChannel OFF;
GO
GO

-- =============================================================== 04_create_fact.sql
/* =====================================================================
   Following the Aid: data warehouse
   04. Fact table
   ---------------------------------------------------------------------
   dw.FactAidFlow
   GRAIN: one row per CRS activity record reported for one reporting
          year, for a recipient in the MENA region (Middle East + North
          of Sahara), after cleaning and de-duplication.
   Measures are in USD MILLIONS (as published by the OECD):
     *_Defl = constant prices (deflated), others = current prices.
   Role-playing date:
     ReportingDateKey  -> DimDate (Jan 1st of the reporting year),
                          the active relationship in Power BI
     CommitmentDateKey -> DimDate (actual commitment date, -1 if blank),
                          an inactive relationship (USERELATIONSHIP)
   ===================================================================== */
USE AidDW;
GO

DROP TABLE IF EXISTS dw.FactAidFlow;
CREATE TABLE dw.FactAidFlow (
    AidFlowKey               BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_FactAidFlow PRIMARY KEY,
    -- foreign keys
    ReportingDateKey         INT            NOT NULL,
    CommitmentDateKey        INT            NOT NULL,
    DonorKey                 INT            NOT NULL,
    RecipientKey             INT            NOT NULL,
    SectorKey                INT            NOT NULL,
    FlowTypeKey              INT            NOT NULL,
    ChannelKey               INT            NOT NULL,
    -- degenerate dimensions
    ReportingYear            SMALLINT       NOT NULL,
    CrsID                    NVARCHAR(30)   NULL,
    ProjectNumber            NVARCHAR(60)   NULL,
    ProjectTitle             NVARCHAR(400)  NOT NULL,
    -- measures (USD millions)
    CommitmentUSDm           DECIMAL(19,6)  NOT NULL,
    DisbursementUSDm         DECIMAL(19,6)  NOT NULL,
    ReceivedUSDm             DECIMAL(19,6)  NOT NULL,
    CommitmentConstUSDm      DECIMAL(19,6)  NOT NULL,
    DisbursementConstUSDm    DECIMAL(19,6)  NOT NULL,
    GrantEquivalentUSDm      DECIMAL(19,6)  NOT NULL,
    -- data-quality flags
    IsCommitmentBlank        BIT            NOT NULL,
    IsDisbursementBlank      BIT            NOT NULL,
    -- policy markers: 0 not targeted, 1 significant, 2 principal, NULL not screened
    GenderMarker             TINYINT        NULL,
    EnvironmentMarker        TINYINT        NULL,
    ClimateMitigationMarker  TINYINT        NULL,
    ClimateAdaptationMarker  TINYINT        NULL,
    BiodiversityMarker       TINYINT        NULL,
    DesertificationMarker    TINYINT        NULL,
    NutritionMarker          TINYINT        NULL,
    DisabilityMarker         TINYINT        NULL,
    -- lineage
    SourceCleanRowID         INT            NULL,
    ETLLoadDateTime          DATETIME2(0)   NOT NULL CONSTRAINT DF_FactAidFlow_Load DEFAULT SYSDATETIME(),

    CONSTRAINT FK_Fact_ReportingDate  FOREIGN KEY (ReportingDateKey)  REFERENCES dw.DimDate (DateKey),
    CONSTRAINT FK_Fact_CommitmentDate FOREIGN KEY (CommitmentDateKey) REFERENCES dw.DimDate (DateKey),
    CONSTRAINT FK_Fact_Donor          FOREIGN KEY (DonorKey)          REFERENCES dw.DimDonor (DonorKey),
    CONSTRAINT FK_Fact_Recipient      FOREIGN KEY (RecipientKey)      REFERENCES dw.DimRecipient (RecipientKey),
    CONSTRAINT FK_Fact_Sector         FOREIGN KEY (SectorKey)         REFERENCES dw.DimSector (SectorKey),
    CONSTRAINT FK_Fact_FlowType       FOREIGN KEY (FlowTypeKey)       REFERENCES dw.DimFlowType (FlowTypeKey),
    CONSTRAINT FK_Fact_Channel        FOREIGN KEY (ChannelKey)        REFERENCES dw.DimChannel (ChannelKey),
    CONSTRAINT CK_Fact_Markers CHECK (
        ISNULL(GenderMarker, 0) <= 2 AND ISNULL(EnvironmentMarker, 0) <= 2 AND
        ISNULL(ClimateMitigationMarker, 0) <= 2 AND ISNULL(ClimateAdaptationMarker, 0) <= 2 AND
        ISNULL(BiodiversityMarker, 0) <= 2 AND ISNULL(DesertificationMarker, 0) <= 2 AND
        ISNULL(NutritionMarker, 0) <= 2 AND ISNULL(DisabilityMarker, 0) <= 2)
);
GO

CREATE INDEX IX_Fact_ReportingDate  ON dw.FactAidFlow (ReportingDateKey);
CREATE INDEX IX_Fact_CommitmentDate ON dw.FactAidFlow (CommitmentDateKey);
CREATE INDEX IX_Fact_Donor          ON dw.FactAidFlow (DonorKey);
CREATE INDEX IX_Fact_Recipient      ON dw.FactAidFlow (RecipientKey);
CREATE INDEX IX_Fact_Sector         ON dw.FactAidFlow (SectorKey);
CREATE INDEX IX_Fact_FlowType       ON dw.FactAidFlow (FlowTypeKey);
CREATE INDEX IX_Fact_Channel        ON dw.FactAidFlow (ChannelKey);
GO
GO

-- =============================================================== 05_populate_dimdate.sql
/* 05 - Populate DimDate
   The date dimension is generated rather than loaded from the source.
   We cover 1970-2035 because commitment dates in the CRS files go back to 1973.
   Safe to re-run: everything except the -1 row is deleted and regenerated. */
USE AidDW;
GO

SET DATEFIRST 1;          -- weeks start on Monday
SET LANGUAGE us_english;  -- English month/day names (the server default is French)

DELETE FROM dw.DimDate WHERE DateKey <> -1;

;WITH n AS (
    SELECT TOP (DATEDIFF(DAY, '1970-01-01', '2035-12-31') + 1)
           ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS i
    FROM sys.all_objects a CROSS JOIN sys.all_objects b
), d AS (
    SELECT DATEADD(DAY, i, CAST('1970-01-01' AS DATE)) AS dt FROM n
)
INSERT INTO dw.DimDate (DateKey, FullDate, [Year], QuarterNumber, QuarterName, YearQuarter, MonthNumber,
                        MonthName, MonthShortName, YearMonth, YearMonthName, DayOfMonth, DayOfWeekNumber,
                        DayName, IsWeekend, PeriodPhase)
SELECT
    YEAR(dt) * 10000 + MONTH(dt) * 100 + DAY(dt),
    dt,
    YEAR(dt),
    DATEPART(QUARTER, dt),
    CONCAT(N'Q', DATEPART(QUARTER, dt)),
    CONCAT(YEAR(dt), N'-Q', DATEPART(QUARTER, dt)),
    MONTH(dt),
    DATENAME(MONTH, dt),
    LEFT(DATENAME(MONTH, dt), 3),
    YEAR(dt) * 100 + MONTH(dt),
    CONCAT(YEAR(dt), N'-', RIGHT(CONCAT(N'0', MONTH(dt)), 2)),
    DAY(dt),
    DATEPART(WEEKDAY, dt),
    DATENAME(WEEKDAY, dt),
    CASE WHEN DATEPART(WEEKDAY, dt) IN (6, 7) THEN 1 ELSE 0 END,
    -- our own grouping for the COVID question (Q4 in the proposal)
    CASE WHEN YEAR(dt) < 2020 THEN N'Pre-COVID'
         WHEN YEAR(dt) IN (2020, 2021) THEN N'COVID'
         ELSE N'Recovery' END
FROM d;
GO

SELECT COUNT(*) AS DimDateRows, MIN(FullDate) AS FirstDate, MAX(FullDate) AS LastDate
FROM dw.DimDate WHERE DateKey <> -1;
GO

-- =============================================================== 06_create_etl_audit.sql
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
GO
