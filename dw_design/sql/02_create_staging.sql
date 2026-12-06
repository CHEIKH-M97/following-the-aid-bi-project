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
