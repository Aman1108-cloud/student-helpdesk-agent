-- Every student with overdue fees, largest amount first.
-- Step 1: the balance of each instalment. Step 2: add up the overdue ones.
WITH balances AS (
    SELECT
        fees.roll_no,
        fees.due_date,
        fees.amount_due - COALESCE(SUM(payments.amount), 0) AS balance
    FROM fees
    LEFT JOIN payments
        ON payments.roll_no = fees.roll_no
        AND payments.instalment = fees.instalment
    GROUP BY fees.roll_no, fees.instalment, fees.due_date, fees.amount_due
)
SELECT
    students.roll_no,
    students.name,
    SUM(balances.balance) AS overdue
FROM balances
JOIN students ON students.roll_no = balances.roll_no
WHERE balances.balance > 0
  AND balances.due_date < :today
GROUP BY students.roll_no, students.name
ORDER BY overdue DESC, students.roll_no;
