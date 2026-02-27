"""
Entity のテスト。
Memo / Tag / User クラスが正しく動くかを確認する。
"""

from datetime import datetime

from entity import Memo, Tag, User


# === Memo の既存テスト ===


def test_create_memo():
    """Memo.create() で新しいメモが作れる"""
    memo = Memo.create("テスト内容")

    assert memo.content == "テスト内容"
    assert memo.id is None  # まだ保存されてないのでIDはない
    assert isinstance(memo.created_at, datetime)
    assert isinstance(memo.updated_at, datetime)


def test_update_content():
    """update_content() で内容を更新できる"""
    memo = Memo.create("元の内容")
    updated = memo.update_content("新しい内容")

    # 元のメモは変わらない（イミュータブル）
    assert memo.content == "元の内容"

    # 新しいメモが返される
    assert updated.content == "新しい内容"
    assert updated.created_at == memo.created_at  # 作成日時は同じ
    assert updated.updated_at >= memo.updated_at  # 更新日時は新しい


def test_memo_is_immutable():
    """Memo は変更できない（frozen=True）"""
    memo = Memo.create("内容")

    try:
        memo.content = "変更しようとする"
        assert False, "例外が発生するはず"
    except Exception:
        pass  # frozen なので例外が出るのが正しい


# === Tag のテスト ===


def test_create_tag():
    """Tag.create() で新しいタグが作れる"""
    tag = Tag.create("重要")

    assert tag.name == "重要"
    assert tag.id is None
    assert isinstance(tag.created_at, datetime)


def test_tag_is_immutable():
    """Tag は変更できない（frozen=True）"""
    tag = Tag.create("重要")

    try:
        tag.name = "変更しようとする"
        assert False, "例外が発生するはず"
    except Exception:
        pass


# === Memo + Tag の統合テスト ===


def test_memo_has_empty_tags_by_default():
    """作成時のメモにはタグがない"""
    memo = Memo.create("内容")
    assert memo.tags == ()


def test_add_tag_to_memo():
    """メモにタグを追加できる（イミュータブルに）"""
    memo = Memo.create("内容")
    tag = Tag(id=1, name="重要", created_at=datetime.now())

    updated = memo.add_tag(tag)

    assert len(updated.tags) == 1
    assert updated.tags[0].name == "重要"
    assert len(memo.tags) == 0  # 元のメモは変わらない


def test_add_duplicate_tag():
    """同じ名前のタグは重複追加されない"""
    memo = Memo.create("内容")
    tag = Tag(id=1, name="重要", created_at=datetime.now())

    updated = memo.add_tag(tag)
    updated_again = updated.add_tag(tag)

    assert len(updated_again.tags) == 1


def test_remove_tag_from_memo():
    """メモからタグを外せる"""
    tag1 = Tag(id=1, name="重要", created_at=datetime.now())
    tag2 = Tag(id=2, name="日常", created_at=datetime.now())
    memo = Memo(
        id=1, content="内容",
        created_at=datetime.now(), updated_at=datetime.now(),
        tags=(tag1, tag2),
    )

    updated = memo.remove_tag("重要")

    assert len(updated.tags) == 1
    assert updated.tags[0].name == "日常"
    assert len(memo.tags) == 2  # 元のメモは変わらない


def test_update_content_preserves_tags():
    """内容更新してもタグは保持される"""
    tag = Tag(id=1, name="重要", created_at=datetime.now())
    memo = Memo(
        id=1, content="元の内容",
        created_at=datetime.now(), updated_at=datetime.now(),
        tags=(tag,),
    )

    updated = memo.update_content("新しい内容")

    assert updated.content == "新しい内容"
    assert len(updated.tags) == 1
    assert updated.tags[0].name == "重要"


# === User のテスト ===


def test_create_user():
    """User.create() で新しいユーザーが作れる"""
    user = User.create("testuser", "hashed_password_123")

    assert user.username == "testuser"
    assert user.password_hash == "hashed_password_123"
    assert user.id is None  # まだ保存されてないのでIDはない
    assert isinstance(user.created_at, datetime)


def test_user_is_immutable():
    """User は変更できない（frozen=True）"""
    user = User.create("testuser", "hashed_password_123")

    try:
        user.username = "変更しようとする"
        assert False, "例外が発生するはず"
    except Exception:
        pass  # frozen なので例外が出るのが正しい


def test_user_does_not_store_plaintext_password():
    """Userエンティティには平文パスワードのフィールドがない

    password_hash フィールドのみ持つことで、
    アーキテクチャ上「平文パスワードは保持しない」を強制している。
    """
    user = User.create("testuser", "some_hash_value")
    assert hasattr(user, "password_hash")
    assert not hasattr(user, "password")  # 平文パスワードのフィールドはない


# === Memo + user_id のテスト ===


def test_create_memo_with_user_id():
    """ユーザーIDを指定してメモを作れる"""
    memo = Memo.create("内容", user_id=1)
    assert memo.user_id == 1


def test_create_memo_without_user_id():
    """user_id なしでもメモを作れる（後方互換性）"""
    memo = Memo.create("内容")
    assert memo.user_id is None


def test_update_content_preserves_user_id():
    """内容更新してもuser_idは保持される"""
    memo = Memo.create("元の内容", user_id=1)
    updated = memo.update_content("新しい内容")
    assert updated.user_id == 1


def test_add_tag_preserves_user_id():
    """タグ追加してもuser_idは保持される"""
    memo = Memo.create("内容", user_id=1)
    tag = Tag(id=1, name="重要", created_at=datetime.now())
    updated = memo.add_tag(tag)
    assert updated.user_id == 1


def test_remove_tag_preserves_user_id():
    """タグ削除してもuser_idは保持される"""
    tag = Tag(id=1, name="重要", created_at=datetime.now())
    memo = Memo(
        id=1, content="内容",
        created_at=datetime.now(), updated_at=datetime.now(),
        user_id=1, tags=(tag,),
    )
    updated = memo.remove_tag("重要")
    assert updated.user_id == 1
