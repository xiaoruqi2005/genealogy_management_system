-- Usage:
-- psql -h 127.0.0.1 -U postgres -d genealogy_db -w -v genealogy_id=1 -v root_id=1 -f sql/04_export_branch_backup.sql

\pset format csv
\pset tuples_only off
\o data/branch_backup.csv
WITH RECURSIVE branch AS (
    SELECT m.*
    FROM member m
    WHERE m.genealogy_id = :genealogy_id AND m.id = :root_id

    UNION

    SELECT c.*
    FROM branch b
    JOIN parent_child pc ON pc.parent_id = b.id
    JOIN member c ON c.id = pc.child_id
    WHERE c.genealogy_id = :genealogy_id
)
SELECT id, genealogy_id, name, gender, birth_year, death_year, generation, biography
FROM branch
ORDER BY generation, birth_year NULLS LAST, id;
\o
\pset format aligned
