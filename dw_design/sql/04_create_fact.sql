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
