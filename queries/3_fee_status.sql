-- What one student owes and has paid, for each instalment.
-- LEFT JOIN keeps an instalment even when it has no payments.
-- COALESCE turns the missing total into 0.
SELECT
    fees.instalment,
    fees.due_date,
    fees.amount_due,
    COALESCE(SUM(payments.amount), 0) AS amount_paid,
    fees.amount_due - COALESCE(SUM(payments.amount), 0) AS balance
FROM fees
LEFT JOIN payments
    ON payments.roll_no = fees.roll_no
    AND payments.instalment = fees.instalment
WHERE fees.roll_no = :roll_no
GROUP BY fees.instalment, fees.due_date, fees.amount_due
ORDER BY fees.instalment;
