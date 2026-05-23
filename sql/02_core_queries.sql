-- 1. Given a member id, query spouse(s) and all children.
-- Replace :member_id with a concrete value in psql, for example:
-- \set member_id 100
SELECT 'spouse' AS relation, m.id, m.name, m.gender, m.birth_year, m.death_year
FROM marriage ma
JOIN member m ON m.id = CASE
    WHEN ma.husband_id = :member_id THEN ma.wife_id
    ELSE ma.husband_id
END
WHERE ma.husband_id = :member_id OR ma.wife_id = :member_id
UNION ALL
SELECT 'child' AS relation, c.id, c.name, c.gender, c.birth_year, c.death_year
FROM parent_child pc
JOIN member c ON c.id = pc.child_id
WHERE pc.parent_id = :member_id
ORDER BY relation, birth_year NULLS LAST, id;

-- 2. Recursive CTE: trace all ancestors of member A.
WITH RECURSIVE ancestors(ancestor_id, distance) AS (
    SELECT pc.parent_id, 1 AS distance
    FROM parent_child pc
    WHERE pc.child_id = :member_id

    UNION

    SELECT pc.parent_id, a.distance + 1
    FROM ancestors a
    JOIN parent_child pc ON pc.child_id = a.ancestor_id
    WHERE a.distance < 30
)
SELECT
    MIN(a.distance) AS nearest_distance,
    m.id,
    m.name,
    m.gender,
    m.birth_year,
    m.death_year,
    m.generation
FROM ancestors a
JOIN member m ON m.id = a.ancestor_id
GROUP BY m.id, m.name, m.gender, m.birth_year, m.death_year, m.generation
ORDER BY nearest_distance, m.birth_year NULLS LAST, m.id;

-- 3. Find the generation with the longest average lifespan in a family.
SELECT
    generation,
    ROUND(AVG(death_year - birth_year), 2) AS avg_lifespan,
    COUNT(*) AS sample_size
FROM member
WHERE genealogy_id = :genealogy_id
  AND birth_year IS NOT NULL
  AND death_year IS NOT NULL
GROUP BY generation
HAVING COUNT(*) >= 2
ORDER BY avg_lifespan DESC, sample_size DESC
LIMIT 1;

-- 4. Men older than 50 with no spouse.
SELECT m.id, m.name, m.birth_year, EXTRACT(YEAR FROM CURRENT_DATE)::INTEGER - m.birth_year AS age
FROM member m
WHERE m.genealogy_id = :genealogy_id
  AND m.gender = 'M'
  AND m.birth_year IS NOT NULL
  AND EXTRACT(YEAR FROM CURRENT_DATE)::INTEGER - m.birth_year > 50
  AND NOT EXISTS (
      SELECT 1
      FROM marriage ma
      WHERE ma.husband_id = m.id OR ma.wife_id = m.id
  )
ORDER BY age DESC, m.id;

-- 5. Members born earlier than the average birth year of their generation.
WITH generation_avg AS (
    SELECT genealogy_id, generation, AVG(birth_year) AS avg_birth_year
    FROM member
    WHERE genealogy_id = :genealogy_id
      AND birth_year IS NOT NULL
    GROUP BY genealogy_id, generation
)
SELECT m.id, m.name, m.generation, m.birth_year, ROUND(g.avg_birth_year, 2) AS generation_avg_birth_year
FROM member m
JOIN generation_avg g
  ON g.genealogy_id = m.genealogy_id
 AND g.generation = m.generation
WHERE m.birth_year < g.avg_birth_year
ORDER BY m.generation, m.birth_year, m.id;

-- Kinship path between two members as an undirected graph path.
WITH RECURSIVE edges AS (
    SELECT genealogy_id, parent_id AS src, child_id AS dst FROM parent_child WHERE genealogy_id = :genealogy_id
    UNION ALL
    SELECT genealogy_id, child_id AS src, parent_id AS dst FROM parent_child WHERE genealogy_id = :genealogy_id
),
search(member_id, path, depth) AS (
    SELECT :member_a_id::BIGINT, ARRAY[:member_a_id::BIGINT], 0
    UNION ALL
    SELECT e.dst, s.path || e.dst, s.depth + 1
    FROM search s
    JOIN edges e ON e.src = s.member_id
    WHERE NOT e.dst = ANY(s.path)
      AND s.depth < 8
)
SELECT path, depth
FROM search
WHERE member_id = :member_b_id
ORDER BY depth
LIMIT 1;
