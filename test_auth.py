"""
auth モジュールのテスト。
パスワードハッシュの生成と検証が正しく動くかを確認する。
"""

from auth import hash_password, verify_password


def test_hash_password_contains_salt_and_hash():
    """ハッシュ結果に「ソルト$ハッシュ」の形式が含まれる"""
    result = hash_password("password123")
    assert "$" in result
    salt, hash_value = result.split("$")
    assert len(salt) == 32   # 16バイト = 32文字のhex
    assert len(hash_value) == 64  # SHA-256 = 64文字のhex


def test_verify_password_correct():
    """正しいパスワードで検証が通る"""
    hashed = hash_password("password123")
    assert verify_password("password123", hashed) is True


def test_verify_password_wrong():
    """間違ったパスワードで検証が通らない"""
    hashed = hash_password("password123")
    assert verify_password("wrongpassword", hashed) is False


def test_same_password_different_hashes():
    """同じパスワードでも毎回異なるハッシュになる（ソルトの効果）

    【教育ポイント: ソルトとは？】
    もしソルトがなかったら、同じパスワードは常に同じハッシュになる。
    攻撃者は「よく使われるパスワード一覧 → ハッシュ一覧」の対応表（レインボーテーブル）を
    事前に作っておけば、ハッシュからパスワードを逆引きできてしまう。

    ソルト（ランダムな文字列）をパスワードに混ぜてからハッシュすることで、
    同じパスワードでも毎回異なるハッシュになり、レインボーテーブル攻撃を防げる。
    """
    hash1 = hash_password("password123")
    hash2 = hash_password("password123")
    assert hash1 != hash2  # ソルトが違うので結果も違う

    # でもどちらも正しいパスワードで検証できる
    assert verify_password("password123", hash1) is True
    assert verify_password("password123", hash2) is True


def test_empty_password():
    """空文字のパスワードでもハッシュ化・検証は動作する
    （バリデーションはUseCase層の責務なので、auth層ではブロックしない）
    """
    hashed = hash_password("")
    assert verify_password("", hashed) is True
    assert verify_password("something", hashed) is False
