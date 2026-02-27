"""
Auth: パスワードのハッシュ化と検証を行うユーティリティ。

【なぜパスワードをハッシュ化するのか？】
もしDBにパスワードを平文で保存していたら、DBが漏洩した時点で全ユーザーの
パスワードがバレる。ハッシュ化しておけば、元のパスワードは分からない。

【なぜソルトが必要か？】
ソルトなしだと、同じパスワード「password123」は常に同じハッシュになる。
攻撃者はよく使われるパスワードのハッシュ一覧（レインボーテーブル）を事前に
作っておけば、ハッシュから逆引きできてしまう。
ソルト（ランダムな文字列）を混ぜれば、毎回違うハッシュになるので安全。

【本番ではbcryptを使うべき理由】
SHA-256は高速なハッシュ関数。高速 = 総当たり攻撃で大量のパスワードを
短時間で試せてしまう。bcryptはわざと遅く設計されているので、
総当たり攻撃のコストが劇的に上がる。学習用にはSHA-256で十分だが、
本番アプリでは必ずbcryptやArgon2を使うこと。
"""

import hashlib
import secrets


def hash_password(password: str) -> str:
    """パスワードをソルト付きSHA-256でハッシュ化する。

    返り値の形式: "ソルト$ハッシュ値"
    例: "a1b2c3d4...$(SHA-256ハッシュ)"
    """
    salt = secrets.token_hex(16)  # 32文字のランダムソルト
    hash_value = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}${hash_value}"


def verify_password(password: str, stored_hash: str) -> bool:
    """パスワードが保存済みハッシュと一致するか検証する。

    stored_hash は "ソルト$ハッシュ値" の形式。
    同じソルトを使って再ハッシュし、結果が一致すればOK。
    """
    salt, hash_value = stored_hash.split("$", 1)
    return hashlib.sha256((salt + password).encode()).hexdigest() == hash_value
