/* Numbers behind the insights report (one block per analytical question of the proposal).
   Same logic as the Power BI measures; amounts in USD million. */
USE AidDW;

-- Q1 Tunisia per year: committed vs disbursed, disbursement rate, constant prices
SELECT f.ReportingYear, SUM(f.DisbursementUSDm) AS Disb, SUM(f.CommitmentUSDm) AS Committed,
       SUM(f.DisbursementUSDm) / NULLIF(SUM(f.CommitmentUSDm), 0) AS Rate, SUM(f.DisbursementConstUSDm) AS DisbConst
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey
WHERE r.IsTunisia = 1 GROUP BY f.ReportingYear ORDER BY 1;

-- Q2 top donors to Tunisia (2019-2024) and their share
SELECT TOP 8 d.DonorName, d.DonorGroup, SUM(f.DisbursementUSDm) AS Disb,
       SUM(f.DisbursementUSDm) / SUM(SUM(f.DisbursementUSDm)) OVER () AS Share
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimDonor d ON d.DonorKey = f.DonorKey
WHERE r.IsTunisia = 1 GROUP BY d.DonorName, d.DonorGroup ORDER BY Disb DESC;

-- Q3 sector pillars for Tunisia: 2019 vs 2024 share
SELECT s.SectorPillar,
       SUM(CASE WHEN f.ReportingYear = 2019 THEN f.DisbursementUSDm END) / SUM(SUM(CASE WHEN f.ReportingYear = 2019 THEN f.DisbursementUSDm END)) OVER () AS Share2019,
       SUM(CASE WHEN f.ReportingYear = 2024 THEN f.DisbursementUSDm END) / SUM(SUM(CASE WHEN f.ReportingYear = 2024 THEN f.DisbursementUSDm END)) OVER () AS Share2024,
       SUM(f.DisbursementUSDm) AS Disb6y
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimSector s ON s.SectorKey = f.SectorKey
WHERE r.IsTunisia = 1 GROUP BY s.SectorPillar ORDER BY Disb6y DESC;

-- Q4 COVID: Tunisia health + humanitarian + budget support by phase
SELECT dd.PeriodPhase, s.SectorPillar, SUM(f.DisbursementUSDm) / COUNT(DISTINCT f.ReportingYear) AS DisbPerYear
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimSector s ON s.SectorKey = f.SectorKey
JOIN dw.DimDate dd ON dd.DateKey = f.ReportingDateKey
WHERE r.IsTunisia = 1 GROUP BY dd.PeriodPhase, s.SectorPillar ORDER BY dd.PeriodPhase, DisbPerYear DESC;
SELECT f.ReportingYear, SUM(CASE WHEN s.PurposeName LIKE '%COVID%' OR s.SectorName LIKE '%Health%' THEN f.DisbursementUSDm END) AS HealthCovid
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimSector s ON s.SectorKey = f.SectorKey
WHERE r.IsTunisia = 1 GROUP BY f.ReportingYear ORDER BY 1;

-- Q5 instruments for Tunisia per year
SELECT f.ReportingYear, ft.FinancingInstrument, SUM(f.DisbursementUSDm) / SUM(SUM(f.DisbursementUSDm)) OVER (PARTITION BY f.ReportingYear) AS Share
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimFlowType ft ON ft.FlowTypeKey = f.FlowTypeKey
WHERE r.IsTunisia = 1 GROUP BY f.ReportingYear, ft.FinancingInstrument ORDER BY 1, 3 DESC;
SELECT ft.FlowName, SUM(f.DisbursementUSDm) AS Disb
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimFlowType ft ON ft.FlowTypeKey = f.FlowTypeKey
WHERE r.IsTunisia = 1 GROUP BY ft.FlowName ORDER BY 2 DESC;

-- Q6 disbursement rate of Tunisia's 10 biggest donors
SELECT TOP 10 d.DonorName, SUM(f.CommitmentUSDm) AS Committed, SUM(f.DisbursementUSDm) AS Disb,
       SUM(f.DisbursementUSDm) / NULLIF(SUM(f.CommitmentUSDm), 0) AS Rate
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimDonor d ON d.DonorKey = f.DonorKey
WHERE r.IsTunisia = 1 GROUP BY d.DonorName ORDER BY Committed DESC;

-- Q7 + Q8 + Q11 recipients compared
SELECT r.RecipientName, SUM(f.DisbursementUSDm) AS Disb,
       SUM(f.DisbursementUSDm) / SUM(SUM(f.DisbursementUSDm)) OVER () AS ShareMENA,
       SUM(CASE WHEN ft.FinancingInstrument = 'Grant' THEN f.DisbursementUSDm END) / SUM(f.DisbursementUSDm) AS GrantShare,
       SUM(CASE WHEN f.ClimateMitigationMarker IN (1,2) OR f.ClimateAdaptationMarker IN (1,2) THEN f.DisbursementUSDm END) / SUM(f.DisbursementUSDm) AS ClimateShare,
       SUM(CASE WHEN f.GenderMarker IN (1,2) THEN f.DisbursementUSDm END) / NULLIF(SUM(CASE WHEN f.GenderMarker IS NOT NULL THEN f.DisbursementUSDm END), 0) AS GenderShare,
       COUNT(*) AS Activities, COUNT(DISTINCT d.DonorCode) AS Donors, SUM(f.DisbursementUSDm) / COUNT(*) AS AvgSize
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimFlowType ft ON ft.FlowTypeKey = f.FlowTypeKey
JOIN dw.DimDonor d ON d.DonorKey = f.DonorKey
GROUP BY r.RecipientName ORDER BY Disb DESC;

-- Q9 channels for Tunisia
SELECT c.ChannelCategoryName, SUM(f.DisbursementUSDm) / SUM(SUM(f.DisbursementUSDm)) OVER () AS Share
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimChannel c ON c.ChannelKey = f.ChannelKey
WHERE r.IsTunisia = 1 GROUP BY c.ChannelCategoryName ORDER BY 2 DESC;

-- Q10 donor groups / types for Tunisia
SELECT d.DonorGroup, d.DonorType, SUM(f.DisbursementUSDm) / SUM(SUM(f.DisbursementUSDm)) OVER () AS Share
FROM dw.FactAidFlow f JOIN dw.DimRecipient r ON r.RecipientKey = f.RecipientKey JOIN dw.DimDonor d ON d.DonorKey = f.DonorKey
WHERE r.IsTunisia = 1 GROUP BY d.DonorGroup, d.DonorType ORDER BY 3 DESC;

-- Q12 seasonality of new commitments (MENA, commitment date in 2019-2024)
SELECT dd.MonthNumber, SUM(f.CommitmentUSDm) AS Committed, SUM(f.CommitmentUSDm) / SUM(SUM(f.CommitmentUSDm)) OVER () AS Share
FROM dw.FactAidFlow f JOIN dw.DimDate dd ON dd.DateKey = f.CommitmentDateKey
WHERE dd.[Year] BETWEEN 2019 AND 2024 GROUP BY dd.MonthNumber ORDER BY 1;
SELECT COUNT(*) AS Rows_, SUM(CASE WHEN dd.MonthNumber = 12 AND dd.DayOfMonth = 31 THEN 1 ELSE 0 END) AS OnDec31
FROM dw.FactAidFlow f JOIN dw.DimDate dd ON dd.DateKey = f.CommitmentDateKey WHERE dd.[Year] BETWEEN 2019 AND 2024;

-- MENA totals per year (context)
SELECT f.ReportingYear, SUM(f.DisbursementUSDm) AS Disb FROM dw.FactAidFlow f GROUP BY f.ReportingYear ORDER BY 1;
