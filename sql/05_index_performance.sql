-- Query one great-grandfather's great-grandchildren by four-generation traversal.
-- Run EXPLAIN before and after creating indexes to compare execution plans.
-- Drop indexes for a no-index baseline:
-- DROP INDEX IF EXISTS idx_parent_child_genealogy_parent;
-- DROP INDEX IF EXISTS idx_parent_child_parent;

EXPLAIN (ANALYZE, BUFFERS)
SELECT ggchild.*
FROM parent_child pc1
JOIN parent_child pc2 ON pc2.parent_id = pc1.child_id
JOIN parent_child pc3 ON pc3.parent_id = pc2.child_id
JOIN parent_child pc4 ON pc4.parent_id = pc3.child_id
JOIN member ggchild ON ggchild.id = pc4.child_id
WHERE pc1.parent_id = :ancestor_id
  AND pc1.genealogy_id = :genealogy_id
  AND pc2.genealogy_id = :genealogy_id
  AND pc3.genealogy_id = :genealogy_id
  AND pc4.genealogy_id = :genealogy_id;

-- Restore the key index:
CREATE INDEX IF NOT EXISTS idx_parent_child_parent ON parent_child(parent_id);
CREATE INDEX IF NOT EXISTS idx_parent_child_genealogy_parent ON parent_child(genealogy_id, parent_id);
