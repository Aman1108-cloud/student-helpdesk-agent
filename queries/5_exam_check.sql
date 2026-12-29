-- The facts needed to answer "Can this student sit the exam?"
-- Rule R 7.10 needs 75% in EACH course, so this uses the lowest course, not
-- the average. Attendance and fees are summed in separate CTEs: joining them
-- directly would repeat rows and make the money too big.
WITH lowest_attendance AS (
    SELECT
        roll_no,
        ROUND(MIN(100.0 * classes_attended / classes_held), 1) AS lowest_percent
    FROM attendance
    WHERE roll_no = :roll_no
    GROUP BY roll_no
),
balances AS (
    SELECT
        fees.due_date,
        fees.amount_due - COALESCE(SUM(payments.amount), 0) AS balance
    FROM fees
    LEFT JOIN payments
        ON payments.roll_no = fees.roll_no
        AND payments.instalment = fees.instalment
    WHERE fees.roll_no = :roll_no
    GROUP BY fees.instalment, fees.due_date, fees.amount_due
),
overdue_total AS (
    SELECT COALESCE(SUM(balance), 0) AS overdue
    FROM balances
    WHERE balance > 0
      AND due_date < :today
)
SELECT
    lowest_attendance.roll_no,
    lowest_attendance.lowest_percent,
    overdue_total.overdue
FROM lowest_attendance
CROSS JOIN overdue_total;  -- both sides have exactly one row
