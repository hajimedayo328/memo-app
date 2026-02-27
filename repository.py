"""
Repository: データの保存・取得を抽象化する。
「どこに保存するか」の詳細を隠す。SQLiteでもPostgreSQLでもファイルでも差し替え可能。

【ステップ5で学ぶDB設計のポイント】
- 正規化: タグを別テーブルに分離（多対多リレーション）
- インデックス: 検索を速くするための仕組み
- JOIN: 複数テーブルを結合してデータを取得

【ステップ6で学ぶ認証のポイント】
- usersテーブル: ユーザー情報とパスワードハッシュを保存
- sessionsテーブル: ログインセッションの管理
- user_id: メモの所有者を記録して、認可（アクセス制御）に使う
- スキーマバージョン管理: 既存データを壊さずにテーブル構造を変更する方法
"""

import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime

from entity import Memo, Tag, User

# --- 抽象リポジトリ（インターフェース） ---


class MemoRepository(ABC):
    """メモの保存・取得を行うインターフェース"""

    @abstractmethod
    def save(self, memo: Memo) -> Memo:
        """メモを保存して、IDが付いたMemoを返す"""
        pass

    @abstractmethod
    def find_all(self, user_id: int | None = None) -> list[Memo]:
        """メモを取得（user_id指定時はそのユーザーのメモだけ）"""
        pass

    @abstractmethod
    def find_by_id(self, memo_id: int) -> Memo | None:
        """IDでメモを取得。なければNone"""
        pass

    @abstractmethod
    def find_by_tag(self, tag_name: str, user_id: int | None = None) -> list[Memo]:
        """タグ名でメモを検索（user_id指定時はそのユーザーのメモだけ）"""
        pass

    @abstractmethod
    def update(self, memo: Memo) -> bool:
        """メモを更新。成功したらTrue"""
        pass

    @abstractmethod
    def delete(self, memo_id: int) -> bool:
        """メモを削除。成功したらTrue"""
        pass

    @abstractmethod
    def add_tag(self, memo_id: int, tag_id: int) -> bool:
        """メモにタグを紐付ける"""
        pass

    @abstractmethod
    def remove_tag(self, memo_id: int, tag_id: int) -> bool:
        """メモからタグを外す"""
        pass


class TagRepository(ABC):
    """タグの保存・取得を行うインターフェース"""

    @abstractmethod
    def save(self, tag: Tag) -> Tag:
        """タグを保存して、IDが付いたTagを返す"""
        pass

    @abstractmethod
    def find_by_name(self, name: str) -> Tag | None:
        """名前でタグを取得。なければNone"""
        pass

    @abstractmethod
    def find_all(self) -> list[Tag]:
        """全タグを取得"""
        pass

    @abstractmethod
    def find_or_create(self, name: str) -> Tag:
        """名前でタグを探し、なければ作って返す"""
        pass


class UserRepository(ABC):
    """ユーザーの保存・取得を行うインターフェース

    【教育ポイント: なぜ find_by_username と find_by_id の両方が必要か？】
    - find_by_username: ログイン時に使う（ユーザーが入力するのはユーザー名）
    - find_by_id: セッションからユーザーを復元する時に使う（DBに保存するのはID）
    """

    @abstractmethod
    def save(self, user: User) -> User:
        """ユーザーを保存して、IDが付いたUserを返す。
        ユーザー名が重複している場合はValueErrorを投げる。
        """
        pass

    @abstractmethod
    def find_by_username(self, username: str) -> User | None:
        """ユーザー名でユーザーを取得。なければNone"""
        pass

    @abstractmethod
    def find_by_id(self, user_id: int) -> User | None:
        """IDでユーザーを取得。なければNone"""
        pass


class SessionRepository(ABC):
    """セッション（ログイン状態）の管理を行うインターフェース

    【教育ポイント: セッションとは？】
    Webアプリでは Cookie + サーバー側セッションストア（Redis等）で管理するのが一般的。
    CLIアプリでは:
    1. ログイン成功 → ランダムトークンを生成
    2. トークンをローカルファイルに保存（= ブラウザのCookie に相当）
    3. 以降のコマンドではファイルからトークンを読み取り、DBで検証（= サーバー側の検証に相当）
    """

    @abstractmethod
    def save(self, token: str, user_id: int, expires_at: datetime) -> None:
        """セッショントークンを保存する"""
        pass

    @abstractmethod
    def find_by_token(self, token: str) -> tuple[int, datetime] | None:
        """トークンから (user_id, expires_at) を返す。なければNone"""
        pass

    @abstractmethod
    def delete_by_token(self, token: str) -> bool:
        """トークンでセッションを削除。成功したらTrue"""
        pass


# --- SQLite実装 ---


class SqliteMemoRepository(MemoRepository):
    """SQLiteを使ったメモリポジトリの実装"""

    def __init__(self, db_path: str = "memo.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """スキーマバージョン管理によるマイグレーション

        【教育ポイント: なぜバージョン管理が必要か？】
        CREATE TABLE IF NOT EXISTS は新規テーブル作成にしか使えない。
        カラム追加（ALTER TABLE）には使えない。
        本番ではAlembicやPrismaなどのマイグレーションツールを使うが、
        学習プロジェクトではこの手動バージョン管理で原理を理解する。
        """
        conn = sqlite3.connect(self.db_path)

        # スキーマバージョンを管理するテーブル
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER PRIMARY KEY
            )
        """)

        current_version = conn.execute(
            "SELECT MAX(version) FROM schema_version"
        ).fetchone()[0] or 0

        # v0 → v1: 初期テーブル（ステップ5までの構造）
        if current_version < 1:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tags (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memo_tags (
                    memo_id INTEGER NOT NULL REFERENCES memos(id) ON DELETE CASCADE,
                    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                    PRIMARY KEY (memo_id, tag_id)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_memo_tags_tag_id
                ON memo_tags(tag_id)
            """)
            conn.execute("INSERT INTO schema_version VALUES (1)")

        # v1 → v2: ユーザー認証機能追加（ステップ6）
        if current_version < 2:
            # ユーザーテーブル
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            # セッションテーブル
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
            """)
            # 既存の memos テーブルに user_id カラムを追加
            # ALTER TABLE は IF NOT EXISTS がないので try-except で対処
            try:
                conn.execute(
                    "ALTER TABLE memos ADD COLUMN user_id INTEGER REFERENCES users(id)"
                )
            except sqlite3.OperationalError:
                pass  # 既に追加済み
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_memos_user_id ON memos(user_id)
            """)
            conn.execute("INSERT INTO schema_version VALUES (2)")

        conn.execute("PRAGMA foreign_keys = ON")
        conn.commit()
        conn.close()

    def _get_conn(self) -> sqlite3.Connection:
        """接続を取得（外部キー制約ONで）"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _get_tags_for_memo(self, conn: sqlite3.Connection, memo_id: int) -> tuple[Tag, ...]:
        """メモに紐付くタグを取得"""
        rows = conn.execute("""
            SELECT t.id, t.name, t.created_at
            FROM tags t
            JOIN memo_tags mt ON t.id = mt.tag_id
            WHERE mt.memo_id = ?
            ORDER BY t.name
        """, (memo_id,)).fetchall()
        return tuple(
            Tag(id=row[0], name=row[1], created_at=datetime.fromisoformat(row[2]))
            for row in rows
        )

    def _row_to_memo(self, row: tuple, tags: tuple[Tag, ...] = ()) -> Memo:
        """DBの行をMemoエンティティに変換"""
        memo_id, content, created_at, updated_at, user_id = row
        return Memo(
            id=memo_id,
            content=content,
            created_at=datetime.fromisoformat(created_at),
            updated_at=datetime.fromisoformat(updated_at),
            user_id=user_id,
            tags=tags,
        )

    def save(self, memo: Memo) -> Memo:
        conn = self._get_conn()
        cursor = conn.execute(
            "INSERT INTO memos (content, created_at, updated_at, user_id) VALUES (?, ?, ?, ?)",
            (memo.content, memo.created_at.isoformat(), memo.updated_at.isoformat(), memo.user_id),
        )
        conn.commit()
        new_id = cursor.lastrowid
        conn.close()
        return Memo(
            id=new_id,
            content=memo.content,
            created_at=memo.created_at,
            updated_at=memo.updated_at,
            user_id=memo.user_id,
        )

    def find_all(self, user_id: int | None = None) -> list[Memo]:
        """メモを取得（タグ情報も含む）

        【N+1問題を避ける設計】
        ダメな方法: メモ一覧取得 → 各メモごとにタグを個別取得（N+1回のクエリ）
        良い方法: メモ一覧取得 → 全タグ紐付けを1回で取得 → Pythonで組み立て

        【認可: user_id によるフィルタリング】
        user_id を指定すると、そのユーザーのメモだけを返す。
        他のユーザーのメモは見えない = 最小権限の原則。
        """
        conn = self._get_conn()

        if user_id is not None:
            memo_rows = conn.execute(
                "SELECT id, content, created_at, updated_at, user_id FROM memos WHERE user_id = ? ORDER BY id",
                (user_id,),
            ).fetchall()
        else:
            memo_rows = conn.execute(
                "SELECT id, content, created_at, updated_at, user_id FROM memos ORDER BY id"
            ).fetchall()

        # 取得したメモIDリストに対応するタグを一括取得
        if memo_rows:
            memo_ids = [row[0] for row in memo_rows]
            placeholders = ",".join("?" * len(memo_ids))
            tag_rows = conn.execute(f"""
                SELECT mt.memo_id, t.id, t.name, t.created_at
                FROM memo_tags mt
                JOIN tags t ON mt.tag_id = t.id
                WHERE mt.memo_id IN ({placeholders})
                ORDER BY t.name
            """, memo_ids).fetchall()
        else:
            tag_rows = []
        conn.close()

        # メモIDごとにタグをグルーピング
        tags_by_memo: dict[int, list[Tag]] = {}
        for memo_id_val, tag_id, tag_name, tag_created in tag_rows:
            tag = Tag(id=tag_id, name=tag_name, created_at=datetime.fromisoformat(tag_created))
            tags_by_memo.setdefault(memo_id_val, []).append(tag)

        return [
            self._row_to_memo(row, tuple(tags_by_memo.get(row[0], [])))
            for row in memo_rows
        ]

    def find_by_id(self, memo_id: int) -> Memo | None:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT id, content, created_at, updated_at, user_id FROM memos WHERE id = ?",
            (memo_id,),
        ).fetchone()
        if row is None:
            conn.close()
            return None
        tags = self._get_tags_for_memo(conn, memo_id)
        conn.close()
        return self._row_to_memo(row, tags)

    def find_by_tag(self, tag_name: str, user_id: int | None = None) -> list[Memo]:
        """タグ名でメモを検索

        【JOINクエリの実践】
        3つのテーブルを結合して、指定タグが付いたメモを取得する。
        memo_tags の tag_id にインデックスがあるので高速。
        """
        conn = self._get_conn()

        if user_id is not None:
            memo_rows = conn.execute("""
                SELECT DISTINCT m.id, m.content, m.created_at, m.updated_at, m.user_id
                FROM memos m
                JOIN memo_tags mt ON m.id = mt.memo_id
                JOIN tags t ON mt.tag_id = t.id
                WHERE t.name = ? AND m.user_id = ?
                ORDER BY m.id
            """, (tag_name, user_id)).fetchall()
        else:
            memo_rows = conn.execute("""
                SELECT DISTINCT m.id, m.content, m.created_at, m.updated_at, m.user_id
                FROM memos m
                JOIN memo_tags mt ON m.id = mt.memo_id
                JOIN tags t ON mt.tag_id = t.id
                WHERE t.name = ?
                ORDER BY m.id
            """, (tag_name,)).fetchall()

        memos = []
        for row in memo_rows:
            tags = self._get_tags_for_memo(conn, row[0])
            memos.append(self._row_to_memo(row, tags))
        conn.close()
        return memos

    def update(self, memo: Memo) -> bool:
        if memo.id is None:
            return False
        conn = self._get_conn()
        cursor = conn.execute(
            "UPDATE memos SET content = ?, updated_at = ? WHERE id = ?",
            (memo.content, memo.updated_at.isoformat(), memo.id),
        )
        conn.commit()
        conn.close()
        return cursor.rowcount > 0

    def delete(self, memo_id: int) -> bool:
        conn = self._get_conn()
        cursor = conn.execute("DELETE FROM memos WHERE id = ?", (memo_id,))
        conn.commit()
        conn.close()
        return cursor.rowcount > 0

    def add_tag(self, memo_id: int, tag_id: int) -> bool:
        """メモにタグを紐付ける（中間テーブルにINSERT）"""
        conn = self._get_conn()
        try:
            conn.execute(
                "INSERT INTO memo_tags (memo_id, tag_id) VALUES (?, ?)",
                (memo_id, tag_id),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            # 既に紐付け済み or 存在しないID
            return False
        finally:
            conn.close()

    def remove_tag(self, memo_id: int, tag_id: int) -> bool:
        """メモからタグを外す（中間テーブルからDELETE）"""
        conn = self._get_conn()
        cursor = conn.execute(
            "DELETE FROM memo_tags WHERE memo_id = ? AND tag_id = ?",
            (memo_id, tag_id),
        )
        conn.commit()
        conn.close()
        return cursor.rowcount > 0


class SqliteTagRepository(TagRepository):
    """SQLiteを使ったタグリポジトリの実装"""

    def __init__(self, db_path: str = "memo.db"):
        self.db_path = db_path

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _row_to_tag(self, row: tuple) -> Tag:
        tag_id, name, created_at = row
        return Tag(id=tag_id, name=name, created_at=datetime.fromisoformat(created_at))

    def save(self, tag: Tag) -> Tag:
        conn = self._get_conn()
        cursor = conn.execute(
            "INSERT INTO tags (name, created_at) VALUES (?, ?)",
            (tag.name, tag.created_at.isoformat()),
        )
        conn.commit()
        new_id = cursor.lastrowid
        conn.close()
        return Tag(id=new_id, name=tag.name, created_at=tag.created_at)

    def find_by_name(self, name: str) -> Tag | None:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT id, name, created_at FROM tags WHERE name = ?",
            (name,),
        ).fetchone()
        conn.close()
        if row is None:
            return None
        return self._row_to_tag(row)

    def find_all(self) -> list[Tag]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT id, name, created_at FROM tags ORDER BY name"
        ).fetchall()
        conn.close()
        return [self._row_to_tag(row) for row in rows]

    def find_or_create(self, name: str) -> Tag:
        """タグを探し、なければ作る"""
        existing = self.find_by_name(name)
        if existing is not None:
            return existing
        return self.save(Tag.create(name))


class SqliteUserRepository(UserRepository):
    """SQLiteを使ったユーザーリポジトリの実装"""

    def __init__(self, db_path: str = "memo.db"):
        self.db_path = db_path

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _row_to_user(self, row: tuple) -> User:
        user_id, username, password_hash, created_at = row
        return User(
            id=user_id,
            username=username,
            password_hash=password_hash,
            created_at=datetime.fromisoformat(created_at),
        )

    def save(self, user: User) -> User:
        conn = self._get_conn()
        try:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (user.username, user.password_hash, user.created_at.isoformat()),
            )
            conn.commit()
            return User(
                id=cursor.lastrowid,
                username=user.username,
                password_hash=user.password_hash,
                created_at=user.created_at,
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"ユーザー名 '{user.username}' は既に使われています")
        finally:
            conn.close()

    def find_by_username(self, username: str) -> User | None:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT id, username, password_hash, created_at FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        conn.close()
        if row is None:
            return None
        return self._row_to_user(row)

    def find_by_id(self, user_id: int) -> User | None:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT id, username, password_hash, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        conn.close()
        if row is None:
            return None
        return self._row_to_user(row)


class SqliteSessionRepository(SessionRepository):
    """SQLiteを使ったセッションリポジトリの実装

    【教育ポイント: なぜDBでもセッションを管理するのか？】
    ファイルにトークンを保存するだけだと、トークンを偽造されたら検知できない。
    DB側でもトークンを保持し、照合することで：
    - ログアウト時にサーバー側でもセッションを無効化できる
    - 有効期限をチェックできる
    - 不審なセッションを管理者が削除できる
    これはWebアプリの「Cookie + サーバーサイドセッション」と同じ原理。
    """

    def __init__(self, db_path: str = "memo.db"):
        self.db_path = db_path

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def save(self, token: str, user_id: int, expires_at: datetime) -> None:
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token, user_id, datetime.now().isoformat(), expires_at.isoformat()),
        )
        conn.commit()
        conn.close()

    def find_by_token(self, token: str) -> tuple[int, datetime] | None:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT user_id, expires_at FROM sessions WHERE token = ?",
            (token,),
        ).fetchone()
        conn.close()
        if row is None:
            return None
        return (row[0], datetime.fromisoformat(row[1]))

    def delete_by_token(self, token: str) -> bool:
        conn = self._get_conn()
        cursor = conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
        conn.close()
        return cursor.rowcount > 0
