"""
UseCase のテスト。
ビジネスロジックが正しく動くかを確認する。
Repository はモック（偽物）を使う → DBなしでテストできる！
"""

from datetime import datetime, timedelta

import pytest

from auth import hash_password
from entity import Memo, Tag, User
from repository import MemoRepository, SessionRepository, TagRepository, UserRepository
from usecase import (
    AddMemoUseCase,
    AddTagToMemoUseCase,
    DeleteMemoUseCase,
    EditMemoUseCase,
    ListMemosUseCase,
    ListTagsUseCase,
    LoginUserUseCase,
    LogoutUserUseCase,
    RegisterUserUseCase,
    RemoveTagFromMemoUseCase,
    SearchByTagUseCase,
)


class FakeMemoRepository(MemoRepository):
    """テスト用の偽リポジトリ。本物のDBは使わず、メモリ上のリストで動く。"""

    def __init__(self):
        self.memos: list[Memo] = []
        self.memo_tags: dict[int, list[int]] = {}  # memo_id -> [tag_id, ...]
        self.next_id = 1

    def save(self, memo: Memo) -> Memo:
        saved = Memo(
            id=self.next_id,
            content=memo.content,
            created_at=memo.created_at,
            updated_at=memo.updated_at,
            user_id=memo.user_id,
        )
        self.memos.append(saved)
        self.next_id += 1
        return saved

    def find_all(self, user_id: int | None = None) -> list[Memo]:
        if user_id is not None:
            return [m for m in self.memos if m.user_id == user_id]
        return list(self.memos)

    def find_by_id(self, memo_id: int) -> Memo | None:
        for memo in self.memos:
            if memo.id == memo_id:
                return memo
        return None

    def find_by_tag(self, tag_name: str, user_id: int | None = None) -> list[Memo]:
        return []

    def update(self, memo: Memo) -> bool:
        for i, m in enumerate(self.memos):
            if m.id == memo.id:
                self.memos[i] = memo
                return True
        return False

    def delete(self, memo_id: int) -> bool:
        for i, memo in enumerate(self.memos):
            if memo.id == memo_id:
                self.memos.pop(i)
                self.memo_tags.pop(memo_id, None)
                return True
        return False

    def add_tag(self, memo_id: int, tag_id: int) -> bool:
        if memo_id not in self.memo_tags:
            self.memo_tags[memo_id] = []
        if tag_id in self.memo_tags[memo_id]:
            return False
        self.memo_tags[memo_id].append(tag_id)
        return True

    def remove_tag(self, memo_id: int, tag_id: int) -> bool:
        if memo_id in self.memo_tags and tag_id in self.memo_tags[memo_id]:
            self.memo_tags[memo_id].remove(tag_id)
            return True
        return False


class FakeTagRepository(TagRepository):
    """テスト用の偽タグリポジトリ"""

    def __init__(self):
        self.tags: list[Tag] = []
        self.next_id = 1

    def save(self, tag: Tag) -> Tag:
        saved = Tag(id=self.next_id, name=tag.name, created_at=tag.created_at)
        self.tags.append(saved)
        self.next_id += 1
        return saved

    def find_by_name(self, name: str) -> Tag | None:
        for tag in self.tags:
            if tag.name == name:
                return tag
        return None

    def find_all(self) -> list[Tag]:
        return list(self.tags)

    def find_or_create(self, name: str) -> Tag:
        existing = self.find_by_name(name)
        if existing is not None:
            return existing
        return self.save(Tag.create(name))


class FakeUserRepository(UserRepository):
    """テスト用の偽ユーザーリポジトリ"""

    def __init__(self):
        self.users: list[User] = []
        self.next_id = 1

    def save(self, user: User) -> User:
        # ユーザー名の重複チェック
        if any(u.username == user.username for u in self.users):
            raise ValueError(f"ユーザー名 '{user.username}' は既に使われています")
        saved = User(
            id=self.next_id,
            username=user.username,
            password_hash=user.password_hash,
            created_at=user.created_at,
        )
        self.users.append(saved)
        self.next_id += 1
        return saved

    def find_by_username(self, username: str) -> User | None:
        for user in self.users:
            if user.username == username:
                return user
        return None

    def find_by_id(self, user_id: int) -> User | None:
        for user in self.users:
            if user.id == user_id:
                return user
        return None


class FakeSessionRepository(SessionRepository):
    """テスト用の偽セッションリポジトリ"""

    def __init__(self):
        self.sessions: dict[str, tuple[int, datetime]] = {}  # token -> (user_id, expires_at)

    def save(self, token: str, user_id: int, expires_at: datetime) -> None:
        self.sessions[token] = (user_id, expires_at)

    def find_by_token(self, token: str) -> tuple[int, datetime] | None:
        return self.sessions.get(token)

    def delete_by_token(self, token: str) -> bool:
        if token in self.sessions:
            del self.sessions[token]
            return True
        return False


# === メモの既存テスト ===


def test_add_memo():
    """メモを追加できる"""
    repository = FakeMemoRepository()
    usecase = AddMemoUseCase(repository)

    memo = usecase.execute("新しいメモ")

    assert memo.id == 1
    assert memo.content == "新しいメモ"
    assert len(repository.find_all()) == 1


def test_list_memos():
    """メモを一覧できる"""
    repository = FakeMemoRepository()

    # 事前にメモを追加
    add_usecase = AddMemoUseCase(repository)
    add_usecase.execute("メモ1")
    add_usecase.execute("メモ2")

    list_usecase = ListMemosUseCase(repository)
    memos = list_usecase.execute()

    assert len(memos) == 2
    assert memos[0].content == "メモ1"
    assert memos[1].content == "メモ2"


def test_edit_memo():
    """メモを編集できる"""
    repository = FakeMemoRepository()
    add_usecase = AddMemoUseCase(repository)
    memo = add_usecase.execute("元の内容")

    edit_usecase = EditMemoUseCase(repository)
    updated = edit_usecase.execute(memo.id, "新しい内容")

    assert updated is not None
    assert updated.content == "新しい内容"


def test_edit_memo_not_found():
    """存在しないメモの編集はNoneが返る"""
    repository = FakeMemoRepository()
    edit_usecase = EditMemoUseCase(repository)

    result = edit_usecase.execute(9999, "内容")

    assert result is None


def test_delete_memo():
    """メモを削除できる"""
    repository = FakeMemoRepository()
    add_usecase = AddMemoUseCase(repository)
    memo = add_usecase.execute("削除対象")

    delete_usecase = DeleteMemoUseCase(repository)
    result = delete_usecase.execute(memo.id)

    assert result is True
    assert len(repository.find_all()) == 0


def test_delete_memo_not_found():
    """存在しないメモの削除はFalseが返る"""
    repository = FakeMemoRepository()
    delete_usecase = DeleteMemoUseCase(repository)

    result = delete_usecase.execute(9999)

    assert result is False


# === タグ関連ユースケーステスト ===


def test_add_tag_to_memo():
    """メモにタグを付けられる"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()

    memo = memo_repo.save(Memo.create("買い物"))
    usecase = AddTagToMemoUseCase(memo_repo, tag_repo)
    result = usecase.execute(memo.id, "重要")

    assert result is not None
    # タグがDBに作られたか
    tag = tag_repo.find_by_name("重要")
    assert tag is not None
    # メモとタグが紐付いたか
    assert tag.id in memo_repo.memo_tags.get(memo.id, [])


def test_add_tag_to_nonexistent_memo():
    """存在しないメモへのタグ付けはNone"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()

    usecase = AddTagToMemoUseCase(memo_repo, tag_repo)
    result = usecase.execute(9999, "重要")

    assert result is None


def test_remove_tag_from_memo():
    """メモからタグを外せる"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()

    memo = memo_repo.save(Memo.create("メモ"))
    tag = tag_repo.save(Tag.create("重要"))
    memo_repo.add_tag(memo.id, tag.id)

    usecase = RemoveTagFromMemoUseCase(memo_repo, tag_repo)
    result = usecase.execute(memo.id, "重要")

    assert result is not None
    assert tag.id not in memo_repo.memo_tags.get(memo.id, [])


def test_remove_tag_nonexistent_memo():
    """存在しないメモからのタグ外しはNone"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()

    usecase = RemoveTagFromMemoUseCase(memo_repo, tag_repo)
    result = usecase.execute(9999, "重要")

    assert result is None


def test_remove_nonexistent_tag():
    """存在しないタグの外しはNone"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()

    memo = memo_repo.save(Memo.create("メモ"))
    usecase = RemoveTagFromMemoUseCase(memo_repo, tag_repo)
    result = usecase.execute(memo.id, "存在しない")

    assert result is None


def test_list_tags():
    """全タグ一覧を取得できる"""
    tag_repo = FakeTagRepository()
    tag_repo.save(Tag.create("重要"))
    tag_repo.save(Tag.create("日常"))

    usecase = ListTagsUseCase(tag_repo)
    tags = usecase.execute()

    assert len(tags) == 2
    names = [t.name for t in tags]
    assert "重要" in names
    assert "日常" in names


# === 認証UseCase テスト ===


def test_register_user():
    """ユーザー登録できる"""
    user_repo = FakeUserRepository()
    usecase = RegisterUserUseCase(user_repo)

    user = usecase.execute("testuser", "password123")

    assert user.id is not None
    assert user.username == "testuser"
    assert user.password_hash != "password123"  # 平文ではない


def test_register_user_short_username():
    """短すぎるユーザー名はエラー"""
    user_repo = FakeUserRepository()
    usecase = RegisterUserUseCase(user_repo)

    with pytest.raises(ValueError, match="3文字以上"):
        usecase.execute("ab", "password123")


def test_register_user_short_password():
    """短すぎるパスワードはエラー"""
    user_repo = FakeUserRepository()
    usecase = RegisterUserUseCase(user_repo)

    with pytest.raises(ValueError, match="8文字以上"):
        usecase.execute("testuser", "short")


def test_register_user_duplicate():
    """同じユーザー名で2回登録するとエラー"""
    user_repo = FakeUserRepository()
    usecase = RegisterUserUseCase(user_repo)

    usecase.execute("testuser", "password123")
    with pytest.raises(ValueError, match="既に使われています"):
        usecase.execute("testuser", "password456")


def test_login_success():
    """正しい認証情報でログインできる"""
    user_repo = FakeUserRepository()
    session_repo = FakeSessionRepository()

    # 先にユーザーを登録
    register = RegisterUserUseCase(user_repo)
    register.execute("testuser", "password123")

    # ログイン
    login = LoginUserUseCase(user_repo, session_repo)
    user, token = login.execute("testuser", "password123")

    assert user.username == "testuser"
    assert len(token) == 64  # hex(32バイト) = 64文字
    assert len(session_repo.sessions) == 1


def test_login_wrong_username():
    """存在しないユーザー名でログインするとエラー"""
    user_repo = FakeUserRepository()
    session_repo = FakeSessionRepository()

    login = LoginUserUseCase(user_repo, session_repo)
    with pytest.raises(ValueError, match="ユーザー名またはパスワードが間違っています"):
        login.execute("nonexistent", "password123")


def test_login_wrong_password():
    """間違ったパスワードでログインするとエラー"""
    user_repo = FakeUserRepository()
    session_repo = FakeSessionRepository()

    register = RegisterUserUseCase(user_repo)
    register.execute("testuser", "password123")

    login = LoginUserUseCase(user_repo, session_repo)
    with pytest.raises(ValueError, match="ユーザー名またはパスワードが間違っています"):
        login.execute("testuser", "wrongpassword")


def test_login_error_message_is_ambiguous():
    """ログインエラーのメッセージが曖昧であること（ユーザー列挙攻撃防止）

    存在しないユーザーと、パスワード間違いで同じエラーメッセージが出ることを確認。
    """
    user_repo = FakeUserRepository()
    session_repo = FakeSessionRepository()

    register = RegisterUserUseCase(user_repo)
    register.execute("testuser", "password123")

    login = LoginUserUseCase(user_repo, session_repo)

    # ユーザー名間違い
    with pytest.raises(ValueError) as e1:
        login.execute("wronguser", "password123")

    # パスワード間違い
    with pytest.raises(ValueError) as e2:
        login.execute("testuser", "wrongpassword")

    # 同じメッセージであること
    assert str(e1.value) == str(e2.value)


def test_logout():
    """ログアウトでセッションが破棄される"""
    user_repo = FakeUserRepository()
    session_repo = FakeSessionRepository()

    register = RegisterUserUseCase(user_repo)
    register.execute("testuser", "password123")

    login = LoginUserUseCase(user_repo, session_repo)
    _, token = login.execute("testuser", "password123")

    logout = LogoutUserUseCase(session_repo)
    result = logout.execute(token)

    assert result is True
    assert len(session_repo.sessions) == 0


# === 認可テスト（メモの所有権チェック） ===


def test_list_memos_only_shows_own():
    """自分のメモだけ一覧に表示される"""
    repository = FakeMemoRepository()
    add_usecase = AddMemoUseCase(repository)

    add_usecase.execute("Aliceのメモ", user_id=1)
    add_usecase.execute("Bobのメモ", user_id=2)
    add_usecase.execute("Aliceの2つ目", user_id=1)

    list_usecase = ListMemosUseCase(repository)

    alice_memos = list_usecase.execute(user_id=1)
    assert len(alice_memos) == 2

    bob_memos = list_usecase.execute(user_id=2)
    assert len(bob_memos) == 1


def test_edit_memo_by_other_user():
    """他のユーザーのメモは編集できない"""
    repository = FakeMemoRepository()
    add_usecase = AddMemoUseCase(repository)
    memo = add_usecase.execute("Aliceのメモ", user_id=1)

    edit_usecase = EditMemoUseCase(repository)
    # BobがAliceのメモを編集しようとする
    result = edit_usecase.execute(memo.id, "書き換え", user_id=2)

    assert result is None  # 編集できない
    # 元のメモは変わっていない
    assert repository.find_by_id(memo.id).content == "Aliceのメモ"


def test_edit_memo_by_owner():
    """所有者はメモを編集できる"""
    repository = FakeMemoRepository()
    add_usecase = AddMemoUseCase(repository)
    memo = add_usecase.execute("Aliceのメモ", user_id=1)

    edit_usecase = EditMemoUseCase(repository)
    result = edit_usecase.execute(memo.id, "更新後", user_id=1)

    assert result is not None
    assert result.content == "更新後"


def test_delete_memo_by_other_user():
    """他のユーザーのメモは削除できない"""
    repository = FakeMemoRepository()
    add_usecase = AddMemoUseCase(repository)
    memo = add_usecase.execute("Aliceのメモ", user_id=1)

    delete_usecase = DeleteMemoUseCase(repository)
    # BobがAliceのメモを削除しようとする
    result = delete_usecase.execute(memo.id, user_id=2)

    assert result is False
    assert repository.find_by_id(memo.id) is not None  # まだ存在する


def test_add_tag_by_other_user():
    """他のユーザーのメモにタグを付けられない"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()
    add_usecase = AddMemoUseCase(memo_repo)
    memo = add_usecase.execute("Aliceのメモ", user_id=1)

    tag_usecase = AddTagToMemoUseCase(memo_repo, tag_repo)
    result = tag_usecase.execute(memo.id, "重要", user_id=2)

    assert result is None


def test_remove_tag_by_other_user():
    """他のユーザーのメモからタグを外せない"""
    memo_repo = FakeMemoRepository()
    tag_repo = FakeTagRepository()
    memo = memo_repo.save(Memo.create("Aliceのメモ", user_id=1))
    tag = tag_repo.save(Tag.create("重要"))
    memo_repo.add_tag(memo.id, tag.id)

    remove_usecase = RemoveTagFromMemoUseCase(memo_repo, tag_repo)
    result = remove_usecase.execute(memo.id, "重要", user_id=2)

    assert result is None
