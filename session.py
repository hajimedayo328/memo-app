"""
Session: CLIアプリでの認証状態を管理する。

【教育ポイント: セッション管理の仕組み】
Webアプリでは Cookie にトークンを保存し、リクエストごとにサーバーに送る。
CLIアプリではCookieが使えないので、ファイルにトークンを保存する。

  Webアプリ           CLIアプリ
  ----------          ----------
  Cookie     ←→    ~/.memo_session（トークンファイル）
  Redis/DB   ←→    SQLite sessions テーブル

ログインの流れ:
1. ユーザーがID/パスワードを入力
2. サーバー（UseCase）がパスワードを検証
3. OKならランダムトークンを生成
4. トークンをDB（sessions）とファイル（~/.memo_session）の両方に保存
5. 次回コマンド実行時、ファイルからトークンを読み取り、DBで照合

ログアウトの流れ:
1. ファイルからトークンを読み取る
2. DBからセッションを削除
3. ファイルを削除
"""

from pathlib import Path

# セッションファイルの保存場所（ホームディレクトリ直下）
SESSION_FILE = Path.home() / ".memo_session"


def save_session(user_id: int, token: str) -> None:
    """セッション情報をファイルに保存する"""
    SESSION_FILE.write_text(f"{user_id}:{token}", encoding="utf-8")


def load_session() -> tuple[int, str] | None:
    """ファイルからセッション情報を読み取る。ログインしていなければNone"""
    if not SESSION_FILE.exists():
        return None
    try:
        content = SESSION_FILE.read_text(encoding="utf-8").strip()
        user_id_str, token = content.split(":", 1)
        return (int(user_id_str), token)
    except (ValueError, FileNotFoundError):
        return None


def clear_session() -> None:
    """セッションファイルを削除する（ログアウト）"""
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()
