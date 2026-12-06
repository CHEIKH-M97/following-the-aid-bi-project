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
