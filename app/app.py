import os
from functools import wraps

import psycopg2
import psycopg2.extras
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "genealogy-dev-secret")
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://postgres@127.0.0.1:5432/genealogy_db",
).strip()


def get_conn():
    return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)


def fetch_all(sql, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def fetch_one(sql, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def execute(sql, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description:
                return cur.fetchall()
            return None


def current_user():
    if "user_id" not in session:
        return None
    return fetch_one("SELECT id, username FROM app_user WHERE id = %s", (session["user_id"],))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("请先登录。")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def can_access_genealogy(genealogy_id, user_id):
    row = fetch_one(
        """
        SELECT g.id, g.title, g.surname, g.owner_user_id,
               (g.owner_user_id = %s) AS is_owner
        FROM genealogy g
        LEFT JOIN genealogy_collaborator gc
          ON gc.genealogy_id = g.id AND gc.user_id = %s
        WHERE g.id = %s
          AND (g.owner_user_id = %s OR gc.user_id IS NOT NULL)
        """,
        (user_id, user_id, genealogy_id, user_id),
    )
    return row


def find_kinship_path(genealogy_id, start_id, target_id, max_depth=12):
    if start_id == target_id:
        return [start_id]

    visited = {start_id}
    predecessor = {}
    frontier = [start_id]

    for _ in range(max_depth):
        rows = fetch_all(
            """
            SELECT parent_id AS src, child_id AS dst
            FROM parent_child
            WHERE genealogy_id = %s AND parent_id = ANY(%s)
            UNION
            SELECT child_id AS src, parent_id AS dst
            FROM parent_child
            WHERE genealogy_id = %s AND child_id = ANY(%s)
            """,
            (genealogy_id, frontier, genealogy_id, frontier),
        )
        next_frontier = []
        for row in rows:
            dst = row["dst"]
            if dst in visited:
                continue
            visited.add(dst)
            predecessor[dst] = row["src"]
            if dst == target_id:
                path = [target_id]
                while path[-1] != start_id:
                    path.append(predecessor[path[-1]])
                path.reverse()
                return path
            next_frontier.append(dst)
        if not next_frontier:
            return []
        frontier = next_frontier
    return []


@app.context_processor
def inject_user():
    return {"me": current_user()}


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("genealogies"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        if not username or not password:
            flash("用户名和密码不能为空。")
            return redirect(url_for("register"))
        try:
            execute(
                "INSERT INTO app_user(username, password_hash) VALUES (%s, %s)",
                (username, generate_password_hash(password)),
            )
        except psycopg2.errors.UniqueViolation:
            flash("用户名已存在。")
            return redirect(url_for("register"))
        flash("注册成功，请登录。")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        user = fetch_one("SELECT * FROM app_user WHERE username = %s", (username,))
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash("登录成功。")
            return redirect(url_for("genealogies"))
        flash("用户名或密码错误。")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("已退出登录。")
    return redirect(url_for("login"))


@app.route("/genealogies", methods=["GET", "POST"])
@login_required
def genealogies():
    user_id = session["user_id"]
    if request.method == "POST":
        execute(
            """
            INSERT INTO genealogy(title, surname, revision_time, owner_user_id)
            VALUES (%s, %s, NULLIF(%s, '')::DATE, %s)
            """,
            (
                request.form["title"].strip(),
                request.form["surname"].strip(),
                request.form.get("revision_time", ""),
                user_id,
            ),
        )
        flash("族谱已创建。")
        return redirect(url_for("genealogies"))

    rows = fetch_all(
        """
        SELECT g.*,
               u.username AS owner_name,
               COUNT(m.id) AS member_count,
               BOOL_OR(g.owner_user_id = %s) AS is_owner
        FROM genealogy g
        JOIN app_user u ON u.id = g.owner_user_id
        LEFT JOIN genealogy_collaborator gc ON gc.genealogy_id = g.id
        LEFT JOIN member m ON m.genealogy_id = g.id
        WHERE g.owner_user_id = %s OR gc.user_id = %s
        GROUP BY g.id, u.username
        ORDER BY g.updated_at DESC, g.id DESC
        """,
        (user_id, user_id, user_id),
    )
    return render_template("genealogies.html", genealogies=rows)


@app.route("/genealogies/<int:genealogy_id>")
@login_required
def dashboard(genealogy_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g:
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))
    stats = fetch_one(
        """
        SELECT
            COUNT(*) AS total_members,
            COUNT(*) FILTER (WHERE gender = 'M') AS male_count,
            COUNT(*) FILTER (WHERE gender = 'F') AS female_count,
            COUNT(DISTINCT generation) AS generation_count
        FROM member
        WHERE genealogy_id = %s
        """,
        (genealogy_id,),
    )
    recent = fetch_all(
        """
        SELECT id, name, gender, birth_year, death_year, generation
        FROM member
        WHERE genealogy_id = %s
        ORDER BY id DESC
        LIMIT 8
        """,
        (genealogy_id,),
    )
    return render_template("dashboard.html", g=g, stats=stats, recent=recent)


@app.route("/genealogies/<int:genealogy_id>/invite", methods=["POST"])
@login_required
def invite(genealogy_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g or not g["is_owner"]:
        flash("只有创建者可以邀请协作者。")
        return redirect(url_for("dashboard", genealogy_id=genealogy_id))
    username = request.form["username"].strip()
    user = fetch_one("SELECT id FROM app_user WHERE username = %s", (username,))
    if not user:
        flash("未找到该用户。")
        return redirect(url_for("dashboard", genealogy_id=genealogy_id))
    execute(
        """
        INSERT INTO genealogy_collaborator(genealogy_id, user_id, role)
        VALUES (%s, %s, 'editor')
        ON CONFLICT (genealogy_id, user_id) DO UPDATE SET role = EXCLUDED.role
        """,
        (genealogy_id, user["id"]),
    )
    flash("协作者已邀请。")
    return redirect(url_for("dashboard", genealogy_id=genealogy_id))


@app.route("/genealogies/<int:genealogy_id>/members", methods=["GET", "POST"])
@login_required
def members(genealogy_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g:
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))

    if request.method == "POST":
        member_id = fetch_one(
            """
            INSERT INTO member(genealogy_id, name, gender, birth_year, death_year, generation, biography)
            VALUES (%s, %s, %s, NULLIF(%s, '')::INTEGER, NULLIF(%s, '')::INTEGER, %s, %s)
            RETURNING id
            """,
            (
                genealogy_id,
                request.form["name"].strip(),
                request.form["gender"],
                request.form.get("birth_year", ""),
                request.form.get("death_year", ""),
                int(request.form["generation"]),
                request.form.get("biography", "").strip(),
            ),
        )["id"]

        for field, relation_type in (("father_id", "father"), ("mother_id", "mother")):
            value = request.form.get(field, "").strip()
            if value:
                execute(
                    """
                    INSERT INTO parent_child(genealogy_id, parent_id, child_id, relation_type)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (parent_id, child_id) DO NOTHING
                    """,
                    (genealogy_id, int(value), member_id, relation_type),
                )
        flash("成员已新增。")
        return redirect(url_for("members", genealogy_id=genealogy_id))

    q = request.args.get("q", "").strip()
    if q:
        rows = fetch_all(
            """
            SELECT id, name, gender, birth_year, death_year, generation
            FROM member
            WHERE genealogy_id = %s AND name ILIKE %s
            ORDER BY similarity(name, %s) DESC, generation, id
            LIMIT 200
            """,
            (genealogy_id, f"%{q}%", q),
        )
    else:
        rows = fetch_all(
            """
            SELECT id, name, gender, birth_year, death_year, generation
            FROM member
            WHERE genealogy_id = %s
            ORDER BY generation, birth_year NULLS LAST, id
            LIMIT 200
            """,
            (genealogy_id,),
        )
    return render_template("members.html", g=g, members=rows, q=q)


@app.route("/genealogies/<int:genealogy_id>/members/<int:member_id>/edit", methods=["GET", "POST"])
@login_required
def edit_member(genealogy_id, member_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g:
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))
    m = fetch_one("SELECT * FROM member WHERE genealogy_id = %s AND id = %s", (genealogy_id, member_id))
    if not m:
        flash("成员不存在。")
        return redirect(url_for("members", genealogy_id=genealogy_id))
    if request.method == "POST":
        execute(
            """
            UPDATE member
            SET name = %s, gender = %s, birth_year = NULLIF(%s, '')::INTEGER,
                death_year = NULLIF(%s, '')::INTEGER, generation = %s, biography = %s
            WHERE genealogy_id = %s AND id = %s
            """,
            (
                request.form["name"].strip(),
                request.form["gender"],
                request.form.get("birth_year", ""),
                request.form.get("death_year", ""),
                int(request.form["generation"]),
                request.form.get("biography", "").strip(),
                genealogy_id,
                member_id,
            ),
        )
        flash("成员已更新。")
        return redirect(url_for("members", genealogy_id=genealogy_id))
    return render_template("edit_member.html", g=g, m=m)


@app.route("/genealogies/<int:genealogy_id>/members/<int:member_id>/delete", methods=["POST"])
@login_required
def delete_member(genealogy_id, member_id):
    if not can_access_genealogy(genealogy_id, session["user_id"]):
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))
    execute("DELETE FROM member WHERE genealogy_id = %s AND id = %s", (genealogy_id, member_id))
    flash("成员已删除。")
    return redirect(url_for("members", genealogy_id=genealogy_id))


@app.route("/genealogies/<int:genealogy_id>/tree")
@login_required
def tree(genealogy_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g:
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))
    root_id = request.args.get("root_id", "").strip()
    if not root_id:
        root = fetch_one(
            """
            SELECT id FROM member
            WHERE genealogy_id = %s
            ORDER BY generation, birth_year NULLS LAST, id
            LIMIT 1
            """,
            (genealogy_id,),
        )
        root_id = str(root["id"]) if root else ""
    rows = []
    if root_id:
        rows = fetch_all(
            """
            WITH RECURSIVE branch AS (
                SELECT m.id, m.name, m.gender, m.birth_year, m.generation, 0 AS depth, ARRAY[m.id] AS path
                FROM member m
                WHERE m.genealogy_id = %s AND m.id = %s
                UNION ALL
                SELECT c.id, c.name, c.gender, c.birth_year, c.generation, b.depth + 1, b.path || c.id
                FROM branch b
                JOIN parent_child pc ON pc.parent_id = b.id
                JOIN member c ON c.id = pc.child_id
                WHERE c.genealogy_id = %s AND NOT c.id = ANY(b.path) AND b.depth < 12
            )
            SELECT * FROM branch ORDER BY path LIMIT 500
            """,
            (genealogy_id, int(root_id), genealogy_id),
        )
    return render_template("tree.html", g=g, rows=rows, root_id=root_id)


@app.route("/genealogies/<int:genealogy_id>/ancestors")
@login_required
def ancestors(genealogy_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g:
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))
    member_id = request.args.get("member_id", "").strip()
    rows = []
    target = None
    if member_id:
        target = fetch_one("SELECT id, name FROM member WHERE genealogy_id = %s AND id = %s", (genealogy_id, int(member_id)))
        rows = fetch_all(
            """
            WITH RECURSIVE ancestors(ancestor_id, distance) AS (
                SELECT pc.parent_id, 1 AS distance
                FROM parent_child pc
                WHERE pc.genealogy_id = %s AND pc.child_id = %s
                UNION
                SELECT pc.parent_id, a.distance + 1
                FROM ancestors a
                JOIN parent_child pc ON pc.child_id = a.ancestor_id
                WHERE pc.genealogy_id = %s AND a.distance < 30
            )
            SELECT MIN(a.distance) AS distance, m.id, m.name, m.gender, m.birth_year, m.generation
            FROM ancestors a
            JOIN member m ON m.id = a.ancestor_id
            GROUP BY m.id, m.name, m.gender, m.birth_year, m.generation
            ORDER BY distance, m.id
            """,
            (genealogy_id, int(member_id), genealogy_id),
        )
    return render_template("ancestors.html", g=g, rows=rows, member_id=member_id, target=target)


@app.route("/genealogies/<int:genealogy_id>/kinship")
@login_required
def kinship(genealogy_id):
    g = can_access_genealogy(genealogy_id, session["user_id"])
    if not g:
        flash("你没有权限访问该族谱。")
        return redirect(url_for("genealogies"))
    a = request.args.get("a", "").strip()
    b = request.args.get("b", "").strip()
    path_members = []
    if a and b:
        path = find_kinship_path(genealogy_id, int(a), int(b))
        if path:
            path_members = fetch_all(
                """
                SELECT id, name, gender, birth_year, generation
                FROM member
                WHERE id = ANY(%s)
                ORDER BY array_position(%s, id)
                """,
                (path, path),
            )
    return render_template("kinship.html", g=g, a=a, b=b, path_members=path_members)


if __name__ == "__main__":
    app.run(debug=True)
