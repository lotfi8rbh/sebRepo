-- Step 3b - Star schema.
--
--   dim_machine ----+
--   dim_component --+-- fact_service_ticket
--   dim_date -------+
--   dim_machine and dim_date also describe fact_telemetry_daily.

-- One row per machine, already joined with its end-of-line test result.
CREATE TABLE dim_machine (
    serial          VARCHAR(20) PRIMARY KEY,
    model           VARCHAR(20),
    plant           VARCHAR(20),
    country         VARCHAR(2),
    production_date DATE,
    install_date    DATE,
    test_result     VARCHAR(10),
    pressure_bar    DECIMAL(10,2),
    temp_c          DECIMAL(10,2)
);

INSERT INTO dim_machine
SELECT m.serial, m.model, m.plant, m.country, m.production_date, m.install_date,
       p.test_result, p.pressure_bar, p.temp_c
FROM stg_machines m
LEFT JOIN stg_production_tests p ON p.serial = m.serial
WHERE m.is_valid = 1;

CREATE TABLE dim_component (
    component_id INTEGER PRIMARY KEY,
    component    VARCHAR(50)
);

INSERT INTO dim_component
SELECT ROW_NUMBER() OVER (ORDER BY component), component
FROM (SELECT DISTINCT component FROM stg_service_tickets) c;

CREATE TABLE dim_date (
    calendar_date DATE PRIMARY KEY,
    month_start   DATE,
    year_no       INTEGER,
    month_no      INTEGER
);

INSERT INTO dim_date
SELECT calendar_date, month_start, year_no, month_no
FROM raw_calendar;

-- One row per GOOD ticket. The foreign keys make orphan serials impossible.
CREATE TABLE fact_service_ticket (
    ticket_id       VARCHAR(20) PRIMARY KEY,
    serial          VARCHAR(20) REFERENCES dim_machine (serial),
    component_id    INTEGER     REFERENCES dim_component (component_id),
    open_date       DATE        REFERENCES dim_date (calendar_date),
    symptom_text    VARCHAR(200),
    repair_cost_eur DECIMAL(10,2),
    warranty_flag   INTEGER
);

INSERT INTO fact_service_ticket
SELECT t.ticket_id, t.serial, c.component_id, t.open_date,
       t.symptom_text, t.repair_cost_eur, t.warranty_flag
FROM stg_service_tickets t
JOIN dim_component c ON c.component = t.component
WHERE t.reject_reason IS NULL;

-- Bad tickets are not deleted silently: they wait here to be corrected.
CREATE TABLE rejected_service_ticket (
    ticket_id       VARCHAR(20) PRIMARY KEY,
    serial          VARCHAR(20),
    component       VARCHAR(50),
    repair_cost_eur DECIMAL(10,2),
    warranty_flag   INTEGER,
    reject_reason   VARCHAR(50)
);

INSERT INTO rejected_service_ticket
SELECT ticket_id, serial, component, repair_cost_eur, warranty_flag, reject_reason
FROM stg_service_tickets
WHERE reject_reason IS NOT NULL;

CREATE TABLE fact_telemetry_daily (
    serial         VARCHAR(20) REFERENCES dim_machine (serial),
    telemetry_date DATE        REFERENCES dim_date (calendar_date),
    cups           INTEGER,
    error_codes    VARCHAR(50),
    PRIMARY KEY (serial, telemetry_date)
);

INSERT INTO fact_telemetry_daily
SELECT t.serial, t.telemetry_date, t.cups, t.error_codes
FROM stg_telemetry t
JOIN dim_machine m ON m.serial = t.serial;

-- Flat view for analysis: each ticket with its component name, month and machine data.
CREATE VIEW v_ticket_detail AS
SELECT f.ticket_id, f.serial, f.open_date, d.month_start, c.component, f.symptom_text,
       f.repair_cost_eur, f.warranty_flag,
       m.model, m.plant, m.production_date, m.install_date, m.pressure_bar
FROM fact_service_ticket f
JOIN dim_component c ON c.component_id = f.component_id
JOIN dim_date d      ON d.calendar_date = f.open_date
JOIN dim_machine m   ON m.serial = f.serial;
