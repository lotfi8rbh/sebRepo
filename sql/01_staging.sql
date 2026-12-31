-- Step 3a - Staging: one clean view per source.
-- Input : raw_* tables, loaded by src/build_model.py with every column as text.
-- Output: stg_* views with correct data types, no duplicates, and a flag for bad rows.
-- TRY_CAST returns NULL when the value cannot be converted (e.g. 2025-02-30).
-- It exists in both DuckDB and SQL Server.

-- Machines: keep one row per serial, flag impossible install dates.
CREATE VIEW stg_machines AS
SELECT
    serial,
    model,
    plant,
    country,
    TRY_CAST(production_date AS DATE) AS production_date,
    TRY_CAST(install_date AS DATE)    AS install_date,
    CASE WHEN TRY_CAST(install_date AS DATE) >= TRY_CAST(production_date AS DATE)
         THEN 1 ELSE 0 END            AS is_valid
FROM (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY serial ORDER BY install_date) AS row_no
    FROM raw_machines r
) numbered
WHERE row_no = 1;

-- Production tests: keep one row per serial. A pressure outside 0-20 bar is a
-- sensor error, so the value becomes NULL (unknown) instead of a wrong number.
CREATE VIEW stg_production_tests AS
SELECT
    serial,
    TRY_CAST(test_date AS DATE)      AS test_date,
    test_result,
    CASE WHEN TRY_CAST(pressure_bar AS DECIMAL(10,2)) BETWEEN 0 AND 20
         THEN TRY_CAST(pressure_bar AS DECIMAL(10,2)) END AS pressure_bar,
    TRY_CAST(temp_c AS DECIMAL(10,2)) AS temp_c
FROM (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY serial ORDER BY test_date) AS row_no
    FROM raw_production_tests r
) numbered
WHERE row_no = 1;

-- Service tickets: keep one row per ticket and give each bad ticket ONE reject reason.
-- reject_reason IS NULL means the ticket is good.
CREATE VIEW stg_service_tickets AS
SELECT
    t.ticket_id,
    t.serial,
    TRY_CAST(t.open_date AS DATE)                AS open_date,
    t.component,
    t.symptom_text,
    TRY_CAST(t.repair_cost_eur AS DECIMAL(10,2)) AS repair_cost_eur,
    TRY_CAST(t.warranty_flag AS INTEGER)         AS warranty_flag,
    CASE
        WHEN t.serial IS NULL                      THEN 'missing_serial'
        WHEN m.serial IS NULL                      THEN 'unknown_serial'
        WHEN TRY_CAST(t.open_date AS DATE) IS NULL THEN 'impossible_date'
        WHEN TRY_CAST(t.open_date AS DATE) > (SELECT MAX(calendar_date) FROM raw_calendar)
                                                   THEN 'date_in_future'
        WHEN m.is_valid = 0                        THEN 'machine_has_invalid_install_date'
        WHEN TRY_CAST(t.open_date AS DATE) < m.install_date
                                                   THEN 'ticket_before_install'
    END AS reject_reason
FROM (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY ticket_id ORDER BY open_date) AS row_no
    FROM raw_service_tickets r
) t
LEFT JOIN stg_machines m ON m.serial = t.serial
WHERE t.row_no = 1;

-- Telemetry: one row per machine and day. Negative cups become NULL.
CREATE VIEW stg_telemetry AS
SELECT
    serial,
    TRY_CAST(date AS DATE) AS telemetry_date,
    CASE WHEN TRY_CAST(cups AS INTEGER) >= 0 THEN TRY_CAST(cups AS INTEGER) END AS cups,
    error_codes
FROM (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY serial, date ORDER BY cups) AS row_no
    FROM raw_telemetry r
) numbered
WHERE row_no = 1;
