"""
Entity: メモ・タグ・ユーザーが何かを定義する。
DBのことは知らない。UIのことも知らない。純粋なデータ構造。
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Tag:
    """タグを表すデータ構造"""
    id: int | None  # 新規作成時はNone
    name: str
    created_at: datetime

    @staticmethod
    def create(name: str) -> "Tag":
        """新しいタグを作る"""
        return Tag(id=None, name=name, created_at=datetime.now())


@dataclass(frozen=True)
class User:
    """ユーザーを表すデータ構造

    【教育ポイント: なぜ password ではなく password_hash を持つのか？】
    エンティティに平文パスワードを持たせると、うっかりログに出力したり
    DBにそのまま保存してしまうリスクがある。
    アーキテクチャの段階で「平文パスワードは保持しない」制約を強制する。
    ハッシュ化はエンティティの外（auth.py）で行う。
    """
    id: int | None  # 新規作成時はNone
    username: str
    password_hash: str
    created_at: datetime

    @staticmethod
    def create(username: str, password_hash: str) -> "User":
        """新しいユーザーを作る"""
        return User(
            id=None,
            username=username,
            password_hash=password_hash,
            created_at=datetime.now(),
        )


@dataclass(frozen=True)
class Memo:
    """メモを表すデータ構造"""
    id: int | None  # 新規作成時はNone、保存後にIDがつく
    content: str
    created_at: datetime
    updated_at: datetime
    user_id: int | None = None  # どのユーザーのメモか（認証機能で使う）
    tags: tuple[Tag, ...] = ()  # タグ一覧（イミュータブルなのでtupleを使う）

    @staticmethod
    def create(content: str, user_id: int | None = None) -> "Memo":
        """新しいメモを作る（まだDBに保存されてない状態）"""
        now = datetime.now()
        return Memo(id=None, content=content, created_at=now, updated_at=now, user_id=user_id)

    def update_content(self, new_content: str) -> "Memo":
        """内容を更新した新しいMemoを返す（元のMemoは変えない）"""
        return Memo(
            id=self.id,
            content=new_content,
            created_at=self.created_at,
            updated_at=datetime.now(),
            user_id=self.user_id,
            tags=self.tags,
        )

    def add_tag(self, tag: Tag) -> "Memo":
        """タグを追加した新しいMemoを返す（元のMemoは変えない）"""
        if any(t.name == tag.name for t in self.tags):
            return self  # 既に同じタグがあればそのまま返す
        return Memo(
            id=self.id,
            content=self.content,
            created_at=self.created_at,
            updated_at=self.updated_at,
            user_id=self.user_id,
            tags=self.tags + (tag,),
        )

    def remove_tag(self, tag_name: str) -> "Memo":
        """タグを外した新しいMemoを返す（元のMemoは変えない）"""
        return Memo(
            id=self.id,
            content=self.content,
            created_at=self.created_at,
            updated_at=self.updated_at,
            user_id=self.user_id,
            tags=tuple(t for t in self.tags if t.name != tag_name),
        )
