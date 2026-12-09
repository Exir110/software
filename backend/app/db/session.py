from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ..core.config import BASE_DIR, settings

if settings.database_url.startswith("sqlite"):
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine_kwargs = {"connect_args": connect_args}
if settings.database_url in {"sqlite://", "sqlite:///:memory:"}:
    engine_kwargs["poolclass"] = StaticPool
engine = create_engine(settings.database_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema() -> None:
    """Small forward-compatible migration for SQLite dev databases."""
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        rows = conn.exec_driver_sql("PRAGMA table_info(study_records)").fetchall()
        columns = {row[1] for row in rows}
        if "mastery_delta" not in columns:
            conn.exec_driver_sql("ALTER TABLE study_records ADD COLUMN mastery_delta FLOAT")
        if "source" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE study_records ADD COLUMN source VARCHAR(16) DEFAULT 'manual'"
            )

        rows = conn.exec_driver_sql("PRAGMA table_info(study_tasks)").fetchall()
        task_columns = {row[1] for row in rows}
        if "started_at" not in task_columns:
            conn.exec_driver_sql("ALTER TABLE study_tasks ADD COLUMN started_at DATETIME")
        if "accumulated_minutes" not in task_columns:
            conn.exec_driver_sql("ALTER TABLE study_tasks ADD COLUMN accumulated_minutes INTEGER DEFAULT 0")

        _migrate_private_knowledge_points(conn)


def _migrate_private_knowledge_points(conn) -> None:
    """给知识点加 owner_id，并移除旧的全局 (subject_id, name) 唯一约束。"""
    rows = conn.exec_driver_sql("PRAGMA table_info(knowledge_points)").fetchall()
    columns = {row[1] for row in rows}
    if "owner_id" not in columns:
        conn.exec_driver_sql("ALTER TABLE knowledge_points ADD COLUMN owner_id INTEGER")

    legacy = False
    for index in conn.exec_driver_sql("PRAGMA index_list('knowledge_points')").fetchall():
        _seq, name, unique, origin, _partial = index
        if not unique or origin != "u":
            continue
        info = conn.exec_driver_sql(f"PRAGMA index_info('{name}')").fetchall()
        if [row[2] for row in info] == ["subject_id", "name"]:
            legacy = True
            break
    if not legacy:
        return

    conn.exec_driver_sql(
        """
        CREATE TABLE knowledge_points_new (
            id INTEGER NOT NULL PRIMARY KEY,
            owner_id INTEGER,
            subject_id INTEGER NOT NULL,
            name VARCHAR(64) NOT NULL,
            chapter VARCHAR(64) NOT NULL,
            importance INTEGER NOT NULL,
            difficulty INTEGER NOT NULL,
            created_at DATETIME NOT NULL,
            FOREIGN KEY(owner_id) REFERENCES users (id),
            FOREIGN KEY(subject_id) REFERENCES subjects (id)
        )
        """
    )
    conn.exec_driver_sql(
        """
        INSERT INTO knowledge_points_new
            (id, owner_id, subject_id, name, chapter, importance, difficulty, created_at)
        SELECT id, owner_id, subject_id, name, chapter, importance, difficulty, created_at
        FROM knowledge_points
        """
    )
    conn.exec_driver_sql("DROP TABLE knowledge_points")
    conn.exec_driver_sql("ALTER TABLE knowledge_points_new RENAME TO knowledge_points")
    conn.exec_driver_sql("CREATE INDEX ix_knowledge_points_owner_id ON knowledge_points(owner_id)")
    conn.exec_driver_sql("CREATE INDEX ix_knowledge_points_subject_id ON knowledge_points(subject_id)")
    conn.exec_driver_sql(
        "CREATE UNIQUE INDEX uq_kp_global_subject_name ON knowledge_points(subject_id, name) WHERE owner_id IS NULL"
    )
    conn.exec_driver_sql(
        "CREATE UNIQUE INDEX uq_kp_owner_subject_name ON knowledge_points(owner_id, subject_id, name) WHERE owner_id IS NOT NULL"
    )
