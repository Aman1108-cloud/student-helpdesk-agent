-- One student's basic details.
SELECT roll_no, name, programme, semester
FROM students
WHERE roll_no = :roll_no;
