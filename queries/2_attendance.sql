-- One student's attendance in each course, lowest first.
-- JOIN brings in the course title. 100.0 keeps the decimals; 100 would drop them.
SELECT
    courses.title,
    attendance.classes_attended,
    attendance.classes_held,
    ROUND(100.0 * attendance.classes_attended / attendance.classes_held, 1) AS percent
FROM attendance
JOIN courses ON courses.course_code = attendance.course_code
WHERE attendance.roll_no = :roll_no
ORDER BY percent, courses.title;
