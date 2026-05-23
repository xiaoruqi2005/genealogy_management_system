CREATE EXTENSION IF NOT EXISTS pg_trgm;

DROP TABLE IF EXISTS parent_child CASCADE;
DROP TABLE IF EXISTS marriage CASCADE;
DROP TABLE IF EXISTS member CASCADE;
DROP TABLE IF EXISTS genealogy_collaborator CASCADE;
DROP TABLE IF EXISTS genealogy CASCADE;
DROP TABLE IF EXISTS app_user CASCADE;

CREATE TABLE app_user (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE genealogy (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(120) NOT NULL,
    surname VARCHAR(32) NOT NULL,
    revision_time DATE,
    owner_user_id BIGINT NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT genealogy_title_not_blank CHECK (length(trim(title)) > 0),
    CONSTRAINT genealogy_surname_not_blank CHECK (length(trim(surname)) > 0)
);

CREATE TABLE genealogy_collaborator (
    genealogy_id BIGINT NOT NULL REFERENCES genealogy(id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    role VARCHAR(16) NOT NULL DEFAULT 'editor',
    invited_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (genealogy_id, user_id),
    CONSTRAINT collaborator_role_check CHECK (role IN ('editor', 'viewer'))
);

CREATE TABLE member (
    id BIGSERIAL PRIMARY KEY,
    genealogy_id BIGINT NOT NULL REFERENCES genealogy(id) ON DELETE CASCADE,
    name VARCHAR(80) NOT NULL,
    gender CHAR(1) NOT NULL,
    birth_year INTEGER,
    death_year INTEGER,
    generation INTEGER NOT NULL,
    biography TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT member_gender_check CHECK (gender IN ('M', 'F', 'O')),
    CONSTRAINT member_year_check CHECK (
        birth_year IS NULL OR (
            birth_year BETWEEN 1 AND EXTRACT(YEAR FROM CURRENT_DATE)::INTEGER
            AND (death_year IS NULL OR death_year >= birth_year)
        )
    ),
    CONSTRAINT member_generation_check CHECK (generation > 0),
    CONSTRAINT member_name_not_blank CHECK (length(trim(name)) > 0)
);

CREATE TABLE parent_child (
    id BIGSERIAL PRIMARY KEY,
    genealogy_id BIGINT NOT NULL REFERENCES genealogy(id) ON DELETE CASCADE,
    parent_id BIGINT NOT NULL REFERENCES member(id) ON DELETE CASCADE,
    child_id BIGINT NOT NULL REFERENCES member(id) ON DELETE CASCADE,
    relation_type VARCHAR(8) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (parent_id, child_id),
    CONSTRAINT parent_child_not_self CHECK (parent_id <> child_id),
    CONSTRAINT parent_child_relation_check CHECK (relation_type IN ('father', 'mother', 'parent'))
);

CREATE TABLE marriage (
    id BIGSERIAL PRIMARY KEY,
    genealogy_id BIGINT NOT NULL REFERENCES genealogy(id) ON DELETE CASCADE,
    husband_id BIGINT NOT NULL REFERENCES member(id) ON DELETE CASCADE,
    wife_id BIGINT NOT NULL REFERENCES member(id) ON DELETE CASCADE,
    marriage_year INTEGER,
    divorce_year INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (husband_id, wife_id),
    CONSTRAINT marriage_not_self CHECK (husband_id <> wife_id),
    CONSTRAINT marriage_year_check CHECK (
        marriage_year IS NULL OR divorce_year IS NULL OR divorce_year >= marriage_year
    )
);

CREATE OR REPLACE FUNCTION validate_parent_child()
RETURNS TRIGGER AS $$
DECLARE
    parent_row member%ROWTYPE;
    child_row member%ROWTYPE;
BEGIN
    SELECT * INTO parent_row FROM member WHERE id = NEW.parent_id;
    SELECT * INTO child_row FROM member WHERE id = NEW.child_id;

    IF parent_row.genealogy_id <> NEW.genealogy_id OR child_row.genealogy_id <> NEW.genealogy_id THEN
        RAISE EXCEPTION 'parent and child must belong to the same genealogy';
    END IF;

    IF parent_row.genealogy_id <> child_row.genealogy_id THEN
        RAISE EXCEPTION 'parent and child genealogy mismatch';
    END IF;

    IF parent_row.birth_year IS NOT NULL AND child_row.birth_year IS NOT NULL
       AND parent_row.birth_year >= child_row.birth_year THEN
        RAISE EXCEPTION 'parent birth year must be earlier than child birth year';
    END IF;

    IF NEW.relation_type = 'father' AND parent_row.gender <> 'M' THEN
        RAISE EXCEPTION 'father relation requires male parent';
    END IF;

    IF NEW.relation_type = 'mother' AND parent_row.gender <> 'F' THEN
        RAISE EXCEPTION 'mother relation requires female parent';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_parent_child
BEFORE INSERT OR UPDATE ON parent_child
FOR EACH ROW EXECUTE FUNCTION validate_parent_child();

CREATE OR REPLACE FUNCTION validate_marriage()
RETURNS TRIGGER AS $$
DECLARE
    husband_row member%ROWTYPE;
    wife_row member%ROWTYPE;
BEGIN
    SELECT * INTO husband_row FROM member WHERE id = NEW.husband_id;
    SELECT * INTO wife_row FROM member WHERE id = NEW.wife_id;

    IF husband_row.genealogy_id <> NEW.genealogy_id OR wife_row.genealogy_id <> NEW.genealogy_id THEN
        RAISE EXCEPTION 'spouses must belong to the same genealogy';
    END IF;

    IF husband_row.gender <> 'M' OR wife_row.gender <> 'F' THEN
        RAISE EXCEPTION 'marriage table expects husband M and wife F';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_marriage
BEFORE INSERT OR UPDATE ON marriage
FOR EACH ROW EXECUTE FUNCTION validate_marriage();

CREATE OR REPLACE FUNCTION touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_genealogy_updated_at
BEFORE UPDATE ON genealogy
FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TRIGGER trg_member_updated_at
BEFORE UPDATE ON member
FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE INDEX idx_member_genealogy_generation ON member(genealogy_id, generation);
CREATE INDEX idx_member_name_trgm ON member USING GIN (name gin_trgm_ops);
CREATE INDEX idx_parent_child_parent ON parent_child(parent_id);
CREATE INDEX idx_parent_child_child ON parent_child(child_id);
CREATE INDEX idx_parent_child_genealogy_parent ON parent_child(genealogy_id, parent_id);
CREATE INDEX idx_parent_child_genealogy_child ON parent_child(genealogy_id, child_id);
CREATE INDEX idx_marriage_husband ON marriage(husband_id);
CREATE INDEX idx_marriage_wife ON marriage(wife_id);
