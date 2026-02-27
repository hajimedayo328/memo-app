"""
UseCase: ビジネスロジック。「メモアプリとして何ができるか」を定義。
DBのことは知らない（Repositoryに任せる）。UIのことも知らない。

【ステップ6で追加した認証・認可のポイント】
- RegisterUserUseCase: ユーザー登録（バリデーション + ハッシュ化）
- LoginUserUseCase: ログイン（パスワード検証 + セッション発行）
- LogoutUserUseCase: ログアウト（セッション破棄）
- 既存UseCaseにuser_idを追加: 自分のメモだけ操作できるようにする（認可）
"""

import secrets
from datetime import datetime, timedelta

from auth import hash_password, verify_password
from entity import Memo, Tag, User
from repository import MemoRepository, SessionRepository, TagRepository, UserRepository


# === 認証 UseCase ===


class RegisterUserUseCase:
    """ユーザー登録

    【教育ポイント: バリデーションの場所】
    入力バリデーションはUseCase層で行う。
    - エンティティ層: 純粋なデータ構造（バリデーション責務なし）
    - リポジトリ層: データの永続化のみ（ビジネスルールは知らない）
    - UseCase層: ビジネスルールをチェックする場所 ← ここ
    """

    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    def execute(self, username: str, password: str) -> User:
        if len(username) < 3:
            raise ValueError("ユーザー名は3文字以上にしてください")
        if len(password) < 8:
            raise ValueError("パスワードは8文字以上にしてください")

        password_hashed = hash_password(password)
        user = User.create(username, password_hashed)
        return self.user_repo.save(user)


class LoginUserUseCase:
    """ログイン

    【教育ポイント: エラーメッセージを曖昧にする理由】
    「ユーザーが存在しません」と表示すると、攻撃者にユーザー名の存在を
    教えてしまう（ユーザー列挙攻撃）。
    「ユーザー名またはパスワードが間違っています」と曖昧に表示するのが
    セキュリティのベストプラクティス。
    """

    def __init__(self, user_repo: UserRepository, session_repo: SessionRepository):
        self.user_repo = user_repo
        self.session_repo = session_repo

    def execute(self, username: str, password: str) -> tuple[User, str]:
        """ログイン成功したら (User, token) を返す。失敗したらValueError"""
        user = self.user_repo.find_by_username(username)
        if user is None:
            raise ValueError("ユーザー名またはパスワードが間違っています")

        if not verify_password(password, user.password_hash):
            raise ValueError("ユーザー名またはパスワードが間違っています")

        # セッショントークンを生成してDBに保存
        token = secrets.token_hex(32)
        expires_at = datetime.now() + timedelta(days=7)
        self.session_repo.save(token, user.id, expires_at)

        return (user, token)


class LogoutUserUseCase:
    """ログアウト（セッション破棄）"""

    def __init__(self, session_repo: SessionRepository):
        self.session_repo = session_repo

    def execute(self, token: str) -> bool:
        return self.session_repo.delete_by_token(token)


# === メモ UseCase（user_id対応） ===


class AddMemoUseCase:
    """メモを追加する"""

    def __init__(self, repository: MemoRepository):
        self.repository = repository

    def execute(self, content: str, user_id: int | None = None) -> Memo:
        memo = Memo.create(content, user_id=user_id)
        return self.repository.save(memo)


class ListMemosUseCase:
    """メモを一覧取得する"""

    def __init__(self, repository: MemoRepository):
        self.repository = repository

    def execute(self, user_id: int | None = None) -> list[Memo]:
        return self.repository.find_all(user_id=user_id)


class EditMemoUseCase:
    """メモを編集する

    【教育ポイント: 認可（Authorization）】
    認証（Authentication）= 誰なのか確認する（ログイン）
    認可（Authorization）= その人に権限があるか確認する（メモの所有者か？）
    この2つは別物。ログインしていても、他人のメモは編集できない。
    """

    def __init__(self, repository: MemoRepository):
        self.repository = repository

    def execute(self, memo_id: int, new_content: str, user_id: int | None = None) -> Memo | None:
        """編集成功したら更新後のMemo、見つからなければNone"""
        memo = self.repository.find_by_id(memo_id)
        if memo is None:
            return None
        # 認可チェック: 自分のメモでなければ編集不可
        if user_id is not None and memo.user_id != user_id:
            return None
        updated_memo = memo.update_content(new_content)
        self.repository.update(updated_memo)
        return updated_memo


class DeleteMemoUseCase:
    """メモを削除する"""

    def __init__(self, repository: MemoRepository):
        self.repository = repository

    def execute(self, memo_id: int, user_id: int | None = None) -> bool:
        """削除成功したらTrue、見つからなければFalse"""
        # 認可チェック
        if user_id is not None:
            memo = self.repository.find_by_id(memo_id)
            if memo is None or memo.user_id != user_id:
                return False
        return self.repository.delete(memo_id)


class AddTagToMemoUseCase:
    """メモにタグを付ける"""

    def __init__(self, memo_repo: MemoRepository, tag_repo: TagRepository):
        self.memo_repo = memo_repo
        self.tag_repo = tag_repo

    def execute(self, memo_id: int, tag_name: str, user_id: int | None = None) -> Memo | None:
        """タグ付け成功したら更新後のMemo、メモが見つからなければNone"""
        memo = self.memo_repo.find_by_id(memo_id)
        if memo is None:
            return None
        # 認可チェック
        if user_id is not None and memo.user_id != user_id:
            return None
        tag = self.tag_repo.find_or_create(tag_name)
        self.memo_repo.add_tag(memo_id, tag.id)
        return self.memo_repo.find_by_id(memo_id)


class RemoveTagFromMemoUseCase:
    """メモからタグを外す"""

    def __init__(self, memo_repo: MemoRepository, tag_repo: TagRepository):
        self.memo_repo = memo_repo
        self.tag_repo = tag_repo

    def execute(self, memo_id: int, tag_name: str, user_id: int | None = None) -> Memo | None:
        """タグ外し成功したら更新後のMemo、メモまたはタグが見つからなければNone"""
        memo = self.memo_repo.find_by_id(memo_id)
        if memo is None:
            return None
        # 認可チェック
        if user_id is not None and memo.user_id != user_id:
            return None
        tag = self.tag_repo.find_by_name(tag_name)
        if tag is None:
            return None
        self.memo_repo.remove_tag(memo_id, tag.id)
        return self.memo_repo.find_by_id(memo_id)


class SearchByTagUseCase:
    """タグでメモを検索する"""

    def __init__(self, repository: MemoRepository):
        self.repository = repository

    def execute(self, tag_name: str, user_id: int | None = None) -> list[Memo]:
        return self.repository.find_by_tag(tag_name, user_id=user_id)


class ListTagsUseCase:
    """全タグを一覧取得する（タグはグローバル共有なのでuser_id不要）"""

    def __init__(self, repository: TagRepository):
        self.repository = repository

    def execute(self) -> list[Tag]:
        return self.repository.find_all()
