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
