/* Data profiling of the raw CRS data, run in SSMS after 01_Load_Staging.
   stg.CRS_Raw holds every line of the six files as text, so these queries show the
   data exactly as the OECD published it (before any cleaning). */
USE AidDW;
GO

-- 1. Volume per file, and how many lines the flat-file parser rejected
SELECT r.SourceFile, COUNT(*) AS RowsLoaded,
       (SELECT COUNT(*) FROM stg.CRS_Reject j WHERE j.SourceFile = r.SourceFile) AS RowsRejected
FROM stg.CRS_Raw r
GROUP BY r.SourceFile
ORDER BY r.SourceFile;

-- 2. Rows in our scope (MENA = Middle East + North of Sahara) per year
SELECT [Year], RegionName, COUNT(*) AS Rows_
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara')
GROUP BY [Year], RegionName
ORDER BY [Year], RegionName;

-- 3. Missing values (blank or NULL) in the columns we use, MENA rows only
SELECT COUNT(*) AS TotalRows,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(USD_Commitment)), '')   IS NULL THEN 1 ELSE 0 END) AS BlankCommitment,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(USD_Disbursement)), '') IS NULL THEN 1 ELSE 0 END) AS BlankDisbursement,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(CommitmentDate)), '')   IS NULL THEN 1 ELSE 0 END) AS BlankCommitmentDate,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(ProjectTitle)), '')     IS NULL THEN 1 ELSE 0 END) AS BlankTitle,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(ChannelCode)), '')      IS NULL THEN 1 ELSE 0 END) AS BlankChannel,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(Aid_T)), '')            IS NULL THEN 1 ELSE 0 END) AS BlankAidType,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(AgencyName)), '')       IS NULL THEN 1 ELSE 0 END) AS BlankAgency,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(Gender)), '')           IS NULL THEN 1 ELSE 0 END) AS GenderNotScreened,
       SUM(CASE WHEN NULLIF(LTRIM(RTRIM(ClimateMitigation)), '') IS NULL THEN 1 ELSE 0 END) AS ClimateNotScreened
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara');

-- 4. Exact duplicate lines (same values in every loaded column)
SELECT SUM(n - 1) AS DuplicateRows
FROM (
    SELECT COUNT(*) AS n
    FROM stg.CRS_Raw
    WHERE RegionName IN (N'Middle East', N'North of Sahara')
    GROUP BY SourceFile, [Year], DonorCode, DEDonorcode, DonorName, AgencyCode, AgencyName, CrsID, ProjectNumber,
             InitialReport, RecipientCode, DERecipientcode, RecipientName, RegionCode, RegionName, IncomegroupCode,
             IncomegroupName, FlowCode, FlowName, Bi_Multi, Category, Finance_T, Aid_T, USD_Commitment,
             USD_Disbursement, USD_Received, USD_Commitment_Defl, USD_Disbursement_Defl, USD_GrantEquiv,
             ShortDescription, ProjectTitle, PurposeCode, PurposeName, SectorCode, SectorName, ChannelCode,
             ChannelName, ParentChannelCode, ExpectedStartDate, CompletionDate, CommitmentDate, Gender, Environment,
             ClimateMitigation, ClimateAdaptation, Biodiversity, Desertification, Nutrition, Disability
    HAVING COUNT(*) > 1
) d;

-- 5. CrsID is not a key: the same id appears on several lines
SELECT TOP (10) CrsID, COUNT(*) AS Lines_
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara') AND CrsID <> ''
GROUP BY CrsID
ORDER BY COUNT(*) DESC;

-- 6. Outliers and sign problems in the amounts (USD millions)
SELECT COUNT(*) AS NumericRows,
       MIN(TRY_CAST(USD_Disbursement AS DECIMAL(19,6))) AS MinDisbursement,
       MAX(TRY_CAST(USD_Disbursement AS DECIMAL(19,6))) AS MaxDisbursement,
       AVG(TRY_CAST(USD_Disbursement AS DECIMAL(19,6))) AS AvgDisbursement,
       SUM(CASE WHEN TRY_CAST(USD_Disbursement AS DECIMAL(19,6)) < 0 THEN 1 ELSE 0 END) AS NegativeDisbursements,
       SUM(CASE WHEN TRY_CAST(USD_Commitment AS DECIMAL(19,6)) < 0 THEN 1 ELSE 0 END)   AS NegativeCommitments,
       SUM(CASE WHEN USD_Disbursement <> '' AND TRY_CAST(USD_Disbursement AS DECIMAL(19,6)) IS NULL THEN 1 ELSE 0 END) AS NotNumeric
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara');

-- the 10 largest single disbursements, to check they are plausible
SELECT TOP (10) [Year], DonorName, RecipientName, ProjectTitle,
       TRY_CAST(USD_Disbursement AS DECIMAL(19,6)) AS DisbursementUSDm
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara')
ORDER BY TRY_CAST(USD_Disbursement AS DECIMAL(19,6)) DESC;

-- 7. Date formats and ranges
SELECT MIN(TRY_CAST(CommitmentDate AS DATE)) AS FirstCommitment,
       MAX(TRY_CAST(CommitmentDate AS DATE)) AS LastCommitment,
       SUM(CASE WHEN CommitmentDate <> '' AND TRY_CAST(CommitmentDate AS DATE) IS NULL THEN 1 ELSE 0 END) AS BadDates
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara');

-- 8. Text quality: leading/trailing spaces, sector names with a numbering prefix
SELECT SUM(CASE WHEN AgencyName <> LTRIM(RTRIM(AgencyName)) THEN 1 ELSE 0 END)     AS AgencyNameSpaces,
       SUM(CASE WHEN ProjectTitle <> LTRIM(RTRIM(ProjectTitle)) THEN 1 ELSE 0 END) AS TitleSpaces,
       SUM(CASE WHEN CrsID <> LTRIM(RTRIM(CrsID)) THEN 1 ELSE 0 END)               AS CrsIDSpaces
FROM stg.CRS_Raw;

SELECT DISTINCT TOP (15) SectorName
FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara')
ORDER BY SectorName;

-- 9. Codes that need a lookup table to be readable
SELECT 'Aid_T' AS CodeColumn, Aid_T AS Code, COUNT(*) AS Rows_ FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara') GROUP BY Aid_T
UNION ALL
SELECT 'Finance_T', Finance_T, COUNT(*) FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara') GROUP BY Finance_T
UNION ALL
SELECT 'Bi_Multi', Bi_Multi, COUNT(*) FROM stg.CRS_Raw
WHERE RegionName IN (N'Middle East', N'North of Sahara') GROUP BY Bi_Multi
ORDER BY CodeColumn, Rows_ DESC;
