"""
View: 表示だけを担当する。SQLもDBも知らない。
Memo/Tagエンティティを受け取ってprintするだけ。
"""

from entity import Memo, Tag


def show_added(content: str) -> None:
    """追加完了を表示"""
    print(f"追加しました: {content}")


def _format_tags(tags: tuple[Tag, ...]) -> str:
    """タグ一覧をフォーマット"""
    if len(tags) == 0:
        return ""
    tag_names = ", ".join(f"#{t.name}" for t in tags)
    return f" [{tag_names}]"


def show_memos(memos: list[Memo]) -> None:
    """メモ一覧を表示（タグ付き）"""
    if len(memos) == 0:
        print("メモはありません。")
        return

    for memo in memos:
        date = memo.created_at.strftime("%Y-%m-%d")
        tags = _format_tags(memo.tags)
        print(f"  [{memo.id}] {memo.content}{tags}  ({date})")


def show_edited(memo_id: int, new_content: str) -> None:
    """編集完了を表示"""
    print(f"更新しました: [{memo_id}] {new_content}")


def show_deleted(memo_id: int) -> None:
    """削除完了を表示"""
    print(f"削除しました: ID {memo_id}")


def show_not_found(memo_id: int) -> None:
    """メモが見つからないことを表示"""
    print(f"ID {memo_id} のメモは見つかりません。")


def show_tag_added(memo_id: int, tag_name: str) -> None:
    """タグ追加完了を表示"""
    print(f"タグを付けました: ID {memo_id} に #{tag_name}")


def show_tag_removed(memo_id: int, tag_name: str) -> None:
    """タグ削除完了を表示"""
    print(f"タグを外しました: ID {memo_id} から #{tag_name}")


def show_tag_not_found(tag_name: str) -> None:
    """タグが見つからないことを表示"""
    print(f"タグ「{tag_name}」は見つかりません。")


def show_tags(tags: list[Tag]) -> None:
    """全タグ一覧を表示"""
    if len(tags) == 0:
        print("タグはありません。")
        return

    print("タグ一覧:")
    for tag in tags:
        print(f"  #{tag.name}")


def show_search_results(tag_name: str, memos: list[Memo]) -> None:
    """タグ検索結果を表示"""
    if len(memos) == 0:
        print(f"#{tag_name} のメモはありません。")
        return

    print(f"#{tag_name} のメモ ({len(memos)}件):")
    for memo in memos:
        date = memo.created_at.strftime("%Y-%m-%d")
        tags = _format_tags(memo.tags)
        print(f"  [{memo.id}] {memo.content}{tags}  ({date})")


def show_help() -> None:
    """使い方を表示"""
    print("""
使い方:
  --- 認証 ---
  python app.py register ユーザー名    - ユーザー登録
  python app.py login ユーザー名       - ログイン
  python app.py logout                 - ログアウト
  python app.py whoami                 - ログイン中のユーザーを表示

  --- メモ操作（要ログイン） ---
  python app.py add "メモの内容"       - メモを追加
  python app.py list                   - メモを一覧表示
  python app.py edit ID "新しい内容"    - メモを編集
  python app.py delete ID              - メモを削除
  python app.py tag ID "タグ名"        - メモにタグを付ける
  python app.py untag ID "タグ名"      - メモからタグを外す
  python app.py search "タグ名"        - タグでメモを検索
  python app.py tags                   - 全タグ一覧
""")


def show_unknown_command(command: str) -> None:
    """不明なコマンドを表示"""
    print(f"不明なコマンド: {command}")
    show_help()


def show_error(message: str) -> None:
    """エラーメッセージを表示"""
    print(message)


# === 認証関連の表示 ===


def show_registered(username: str) -> None:
    """ユーザー登録完了を表示"""
    print(f"ユーザー登録しました: {username}")


def show_logged_in(username: str) -> None:
    """ログイン完了を表示"""
    print(f"ログインしました: {username}")


def show_logged_out() -> None:
    """ログアウト完了を表示"""
    print("ログアウトしました。")


def show_current_user(username: str) -> None:
    """現在のログインユーザーを表示"""
    print(f"ログイン中: {username}")


def show_login_required() -> None:
    """ログインが必要なことを表示"""
    print("ログインしてください: python app.py login ユーザー名")
