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
