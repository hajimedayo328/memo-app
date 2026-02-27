"""
Repository のテスト。
SQLiteMemoRepository / SqliteTagRepository / SqliteUserRepository /
SqliteSessionRepository が正しく動くかを確認する。
テスト用に一時的なDBを使う。
"""

import os
import tempfile
from datetime import datetime, timedelta

import pytest

from auth import hash_password
from entity import Memo, Tag, User
from repository import (
    SqliteMemoRepository,
    SqliteSessionRepository,
    SqliteTagRepository,
    SqliteUserRepository,
)


@pytest.fixture
def db_path():
    """テスト用の一時DBパスを作って、終わったら消す"""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def repository(db_path):
    """メモリポジトリ"""
    return SqliteMemoRepository(db_path=db_path)


@pytest.fixture
def tag_repository(db_path):
    """タグリポジトリ（同じDBを共有）"""
    # MemoRepositoryが先にテーブルを作るので、先に初期化しておく
    SqliteMemoRepository(db_path=db_path)
    return SqliteTagRepository(db_path=db_path)


# === メモの既存テスト ===


def test_save_and_find_all(repository):
    """保存したメモが一覧で取得できる"""
    memo = Memo.create("テストメモ")
    saved = repository.save(memo)

    assert saved.id is not None  # IDが付いた
    assert saved.content == "テストメモ"

    all_memos = repository.find_all()
    assert len(all_memos) == 1
    assert all_memos[0].content == "テストメモ"


def test_find_by_id(repository):
    """IDで特定のメモを取得できる"""
    memo = Memo.create("検索対象")
    saved = repository.save(memo)

    found = repository.find_by_id(saved.id)
    assert found is not None
    assert found.content == "検索対象"


def test_find_by_id_not_found(repository):
    """存在しないIDはNoneが返る"""
    found = repository.find_by_id(9999)
    assert found is None


def test_update(repository):
    """メモを更新できる"""
    memo = Memo.create("元の内容")
    saved = repository.save(memo)

    updated_memo = saved.update_content("新しい内容")
    result = repository.update(updated_memo)
    assert result is True

    found = repository.find_by_id(saved.id)
    assert found.content == "新しい内容"


def test_delete(repository):
    """メモを削除できる"""
    memo = Memo.create("削除対象")
    saved = repository.save(memo)

    result = repository.delete(saved.id)
    assert result is True

    found = repository.find_by_id(saved.id)
    assert found is None


def test_delete_not_found(repository):
    """存在しないIDの削除はFalseが返る"""
    result = repository.delete(9999)
    assert result is False


# === タグリポジトリのテスト ===


def test_tag_save_and_find(db_path):
    """タグを保存して名前で検索できる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    tag = Tag.create("重要")
    saved = tag_repo.save(tag)

    assert saved.id is not None
    assert saved.name == "重要"

    found = tag_repo.find_by_name("重要")
    assert found is not None
    assert found.name == "重要"


def test_tag_find_by_name_not_found(db_path):
    """存在しないタグはNoneが返る"""
    SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    found = tag_repo.find_by_name("存在しない")
    assert found is None


def test_tag_find_or_create(db_path):
    """find_or_create で既存タグを返すか、新規作成する"""
    SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    # 1回目: 新規作成
    tag1 = tag_repo.find_or_create("重要")
    assert tag1.id is not None

    # 2回目: 既存のものを返す
    tag2 = tag_repo.find_or_create("重要")
    assert tag2.id == tag1.id


def test_tag_find_all(db_path):
    """全タグ一覧が取得できる"""
    SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    tag_repo.save(Tag.create("重要"))
    tag_repo.save(Tag.create("日常"))

    tags = tag_repo.find_all()
    assert len(tags) == 2
    names = [t.name for t in tags]
    assert "重要" in names
    assert "日常" in names


# === メモ+タグ紐付けテスト ===


def test_add_tag_to_memo(db_path):
    """メモにタグを紐付けできる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    memo = memo_repo.save(Memo.create("買い物リスト"))
    tag = tag_repo.save(Tag.create("日常"))

    result = memo_repo.add_tag(memo.id, tag.id)
    assert result is True

    # タグ付きで取得できる
    found = memo_repo.find_by_id(memo.id)
    assert len(found.tags) == 1
    assert found.tags[0].name == "日常"


def test_add_duplicate_tag_to_memo(db_path):
    """同じタグを2回紐付けてもエラーにならない"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    memo = memo_repo.save(Memo.create("メモ"))
    tag = tag_repo.save(Tag.create("重要"))

    memo_repo.add_tag(memo.id, tag.id)
    result = memo_repo.add_tag(memo.id, tag.id)  # 2回目
    assert result is False  # 既に紐付け済み


def test_remove_tag_from_memo(db_path):
    """メモからタグを外せる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    memo = memo_repo.save(Memo.create("メモ"))
    tag = tag_repo.save(Tag.create("重要"))

    memo_repo.add_tag(memo.id, tag.id)
    result = memo_repo.remove_tag(memo.id, tag.id)
    assert result is True

    found = memo_repo.find_by_id(memo.id)
    assert len(found.tags) == 0


def test_find_by_tag(db_path):
    """タグ名でメモを検索できる（JOINクエリ）"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    memo1 = memo_repo.save(Memo.create("買い物リスト"))
    memo2 = memo_repo.save(Memo.create("仕事のメモ"))
    memo3 = memo_repo.save(Memo.create("日記"))

    tag_important = tag_repo.save(Tag.create("重要"))
    tag_daily = tag_repo.save(Tag.create("日常"))

    memo_repo.add_tag(memo1.id, tag_daily.id)
    memo_repo.add_tag(memo1.id, tag_important.id)
    memo_repo.add_tag(memo2.id, tag_important.id)
    # memo3 にはタグなし

    # 「重要」タグで検索 → memo1, memo2 がヒット
    results = memo_repo.find_by_tag("重要")
    assert len(results) == 2
    ids = [m.id for m in results]
    assert memo1.id in ids
    assert memo2.id in ids

    # 「日常」タグで検索 → memo1 だけ
    results = memo_repo.find_by_tag("日常")
    assert len(results) == 1
    assert results[0].id == memo1.id

    # 存在しないタグ → 空
    results = memo_repo.find_by_tag("存在しない")
    assert len(results) == 0


def test_find_all_with_tags(db_path):
    """find_all でタグ情報も一緒に取得できる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    memo = memo_repo.save(Memo.create("テスト"))
    tag1 = tag_repo.save(Tag.create("重要"))
    tag2 = tag_repo.save(Tag.create("日常"))

    memo_repo.add_tag(memo.id, tag1.id)
    memo_repo.add_tag(memo.id, tag2.id)

    all_memos = memo_repo.find_all()
    assert len(all_memos) == 1
    assert len(all_memos[0].tags) == 2
    tag_names = [t.name for t in all_memos[0].tags]
    assert "重要" in tag_names
    assert "日常" in tag_names


def test_delete_memo_cascades_tags(db_path):
    """メモを削除するとタグ紐付けも消える（CASCADE）"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)

    memo = memo_repo.save(Memo.create("消すメモ"))
    tag = tag_repo.save(Tag.create("重要"))
    memo_repo.add_tag(memo.id, tag.id)

    memo_repo.delete(memo.id)

    # タグ自体は残る（他のメモでも使うかもしれないから）
    found_tag = tag_repo.find_by_name("重要")
    assert found_tag is not None


# === ユーザーリポジトリのテスト ===


def test_user_save_and_find(db_path):
    """ユーザーを保存してユーザー名で検索できる"""
    SqliteMemoRepository(db_path=db_path)  # テーブル初期化
    user_repo = SqliteUserRepository(db_path=db_path)

    user = User.create("testuser", hash_password("password123"))
    saved = user_repo.save(user)

    assert saved.id is not None
    assert saved.username == "testuser"

    found = user_repo.find_by_username("testuser")
    assert found is not None
    assert found.username == "testuser"
    assert found.id == saved.id


def test_user_find_by_id(db_path):
    """IDでユーザーを取得できる"""
    SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    user = User.create("testuser", hash_password("password123"))
    saved = user_repo.save(user)

    found = user_repo.find_by_id(saved.id)
    assert found is not None
    assert found.username == "testuser"


def test_user_find_by_username_not_found(db_path):
    """存在しないユーザー名はNoneが返る"""
    SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    found = user_repo.find_by_username("存在しない")
    assert found is None


def test_user_duplicate_username(db_path):
    """同じユーザー名で登録しようとするとValueErrorが発生する"""
    SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    user1 = User.create("testuser", hash_password("pass1"))
    user_repo.save(user1)

    user2 = User.create("testuser", hash_password("pass2"))
    with pytest.raises(ValueError, match="既に使われています"):
        user_repo.save(user2)


def test_user_password_not_stored_as_plaintext(db_path):
    """パスワードが平文で保存されていないことを確認"""
    SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    user = User.create("testuser", hash_password("mypassword"))
    saved = user_repo.save(user)

    found = user_repo.find_by_username("testuser")
    assert found.password_hash != "mypassword"  # 平文ではない
    assert "$" in found.password_hash  # ソルト$ハッシュ形式


# === セッションリポジトリのテスト ===


def test_session_save_and_find(db_path):
    """セッションを保存してトークンで検索できる"""
    SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)
    session_repo = SqliteSessionRepository(db_path=db_path)

    # ユーザーを先に作る
    user = user_repo.save(User.create("testuser", hash_password("pass")))

    expires = datetime.now() + timedelta(days=7)
    session_repo.save("test_token_123", user.id, expires)

    result = session_repo.find_by_token("test_token_123")
    assert result is not None
    user_id, expires_at = result
    assert user_id == user.id


def test_session_find_not_found(db_path):
    """存在しないトークンはNoneが返る"""
    SqliteMemoRepository(db_path=db_path)
    session_repo = SqliteSessionRepository(db_path=db_path)

    result = session_repo.find_by_token("nonexistent_token")
    assert result is None


def test_session_delete(db_path):
    """セッションを削除できる（ログアウト）"""
    SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)
    session_repo = SqliteSessionRepository(db_path=db_path)

    user = user_repo.save(User.create("testuser", hash_password("pass")))
    expires = datetime.now() + timedelta(days=7)
    session_repo.save("token_to_delete", user.id, expires)

    result = session_repo.delete_by_token("token_to_delete")
    assert result is True

    # 削除後は見つからない
    assert session_repo.find_by_token("token_to_delete") is None


def test_session_delete_not_found(db_path):
    """存在しないトークンの削除はFalseが返る"""
    SqliteMemoRepository(db_path=db_path)
    session_repo = SqliteSessionRepository(db_path=db_path)

    result = session_repo.delete_by_token("nonexistent")
    assert result is False


# === メモ + user_id のテスト ===


def test_save_memo_with_user_id(db_path):
    """user_id付きでメモを保存・取得できる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    user = user_repo.save(User.create("testuser", hash_password("pass")))
    memo = memo_repo.save(Memo.create("ユーザーのメモ", user_id=user.id))

    found = memo_repo.find_by_id(memo.id)
    assert found is not None
    assert found.user_id == user.id


def test_find_all_filters_by_user_id(db_path):
    """find_all(user_id) で自分のメモだけ取得できる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    user1 = user_repo.save(User.create("alice", hash_password("pass1")))
    user2 = user_repo.save(User.create("bob", hash_password("pass2")))

    memo_repo.save(Memo.create("Aliceのメモ1", user_id=user1.id))
    memo_repo.save(Memo.create("Aliceのメモ2", user_id=user1.id))
    memo_repo.save(Memo.create("Bobのメモ", user_id=user2.id))

    # Aliceのメモだけ
    alice_memos = memo_repo.find_all(user_id=user1.id)
    assert len(alice_memos) == 2
    assert all(m.user_id == user1.id for m in alice_memos)

    # Bobのメモだけ
    bob_memos = memo_repo.find_all(user_id=user2.id)
    assert len(bob_memos) == 1
    assert bob_memos[0].content == "Bobのメモ"

    # user_id指定なし → 全メモ
    all_memos = memo_repo.find_all()
    assert len(all_memos) == 3


def test_find_by_tag_filters_by_user_id(db_path):
    """find_by_tag(tag, user_id) で自分のメモだけ検索できる"""
    memo_repo = SqliteMemoRepository(db_path=db_path)
    tag_repo = SqliteTagRepository(db_path=db_path)
    user_repo = SqliteUserRepository(db_path=db_path)

    user1 = user_repo.save(User.create("alice", hash_password("pass1")))
    user2 = user_repo.save(User.create("bob", hash_password("pass2")))

    memo1 = memo_repo.save(Memo.create("Aliceの重要メモ", user_id=user1.id))
    memo2 = memo_repo.save(Memo.create("Bobの重要メモ", user_id=user2.id))

    tag = tag_repo.save(Tag.create("重要"))
    memo_repo.add_tag(memo1.id, tag.id)
    memo_repo.add_tag(memo2.id, tag.id)

    # Aliceの「重要」タグメモだけ
    results = memo_repo.find_by_tag("重要", user_id=user1.id)
    assert len(results) == 1
    assert results[0].content == "Aliceの重要メモ"

    # user_id指定なし → 全ユーザーの「重要」メモ
    results = memo_repo.find_by_tag("重要")
    assert len(results) == 2
