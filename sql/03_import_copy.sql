-- Run after generating CSV files:
-- python scripts/generate_data.py --output data --total 100000
-- psql -h localhost -U postgres -d genealogy_db -f sql/03_import_copy.sql

\copy app_user(id, username, password_hash, created_at) FROM 'data/users.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy genealogy(id, title, surname, revision_time, owner_user_id, created_at, updated_at) FROM 'data/genealogies.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy genealogy_collaborator(genealogy_id, user_id, role, invited_at) FROM 'data/genealogy_collaborators.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy member(id, genealogy_id, name, gender, birth_year, death_year, generation, biography, created_at, updated_at) FROM 'data/members.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy marriage(id, genealogy_id, husband_id, wife_id, marriage_year, divorce_year, created_at) FROM 'data/marriages.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy parent_child(id, genealogy_id, parent_id, child_id, relation_type, created_at) FROM 'data/parent_child.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

SELECT setval(pg_get_serial_sequence('app_user', 'id'), COALESCE((SELECT max(id) FROM app_user), 1), true);
SELECT setval(pg_get_serial_sequence('genealogy', 'id'), COALESCE((SELECT max(id) FROM genealogy), 1), true);
SELECT setval(pg_get_serial_sequence('member', 'id'), COALESCE((SELECT max(id) FROM member), 1), true);
SELECT setval(pg_get_serial_sequence('marriage', 'id'), COALESCE((SELECT max(id) FROM marriage), 1), true);
SELECT setval(pg_get_serial_sequence('parent_child', 'id'), COALESCE((SELECT max(id) FROM parent_child), 1), true);
