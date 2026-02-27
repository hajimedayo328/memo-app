"""
Controller: コマンドを解析して、UseCaseとViewをつなぐ。
UseCaseを呼び出し、結果をViewに渡す。

【ステップ6の認証フロー】
コマンドを2種類に分ける:
- PUBLIC_COMMANDS: 認証不要（register, login）
- AUTH_COMMANDS: 認証必須（add, list, edit, delete, tag, untag, search, tags, logout, whoami）

認証が必要なコマンドでは:
1. セッションファイルからトークンを読み取る
2. DBでトークンを照合し、有効期限をチェック
3. OKならuser_idを取得してコマンドを実行

【教育ポイント: getpass でパスワード入力】
sys.argvにパスワードを渡すと、psコマンドで丸見えになるので危険。
getpassは標準ライブラリで、入力をエコーバックしない（画面に表示されない）。
"""

import getpass
import sys
from datetime import datetime

import view
from repository import (
    SqliteMemoRepository,
    SqliteSessionRepository,
    SqliteTagRepository,
    SqliteUserRepository,
)
from session import clear_session, load_session, save_session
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

# リポジトリを作って、全UseCaseで共有
memo_repository = SqliteMemoRepository()
tag_repository = SqliteTagRepository(db_path=memo_repository.db_path)
user_repository = SqliteUserRepository(db_path=memo_repository.db_path)
session_repository = SqliteSessionRepository(db_path=memo_repository.db_path)


# --- 認証ヘルパー ---


def get_current_user_id() -> int | None:
    """セッションファイルとDBを照合して、ログイン中のユーザーIDを返す。
    ログインしていない or セッション期限切れならNone。
    """
    session_info = load_session()
    if session_info is None:
        return None

    user_id, token = session_info

    # DB側でトークンを検証
    result = session_repository.find_by_token(token)
    if result is None:
        clear_session()  # ファイル側も掃除
        return None

    _, expires_at = result
    if expires_at < datetime.now():
        # 期限切れ
        session_repository.delete_by_token(token)
        clear_session()
        return None

    return user_id


# --- 公開コマンド（認証不要） ---


def handle_register(args: list[str]) -> None:
    """registerコマンド: ユーザー登録"""
    if len(args) < 1:
        view.show_error("ユーザー名を指定してください: python app.py register ユーザー名")
        return
    username = args[0]
    password = getpass.getpass("パスワード: ")
    password_confirm = getpass.getpass("パスワード（確認）: ")
    if password != password_confirm:
        view.show_error("パスワードが一致しません。")
        return
    usecase = RegisterUserUseCase(user_repository)
    try:
        user = usecase.execute(username, password)
        view.show_registered(user.username)
    except ValueError as e:
        view.show_error(str(e))


def handle_login(args: list[str]) -> None:
    """loginコマンド: ログイン"""
    if len(args) < 1:
        view.show_error("ユーザー名を指定してください: python app.py login ユーザー名")
        return
    username = args[0]
    password = getpass.getpass("パスワード: ")
    usecase = LoginUserUseCase(user_repository, session_repository)
    try:
        user, token = usecase.execute(username, password)
        save_session(user.id, token)
        view.show_logged_in(user.username)
    except ValueError as e:
        view.show_error(str(e))


# --- 認証必須コマンド ---


def handle_add(args: list[str], user_id: int) -> None:
    """addコマンドの処理"""
    if len(args) < 1:
        view.show_error('内容を指定してください: python app.py add "メモの内容"')
        return
    usecase = AddMemoUseCase(memo_repository)
    memo = usecase.execute(args[0], user_id=user_id)
    view.show_added(memo.content)


def handle_list(user_id: int) -> None:
    """listコマンドの処理"""
    usecase = ListMemosUseCase(memo_repository)
    memos = usecase.execute(user_id=user_id)
    view.show_memos(memos)


def handle_edit(args: list[str], user_id: int) -> None:
    """editコマンドの処理"""
    if len(args) < 2:
        view.show_error('IDと内容を指定してください: python app.py edit 1 "新しい内容"')
        return
    memo_id = int(args[0])
    new_content = args[1]
    usecase = EditMemoUseCase(memo_repository)
    memo = usecase.execute(memo_id, new_content, user_id=user_id)
    if memo is None:
        view.show_not_found(memo_id)
    else:
        view.show_edited(memo.id, memo.content)


def handle_delete(args: list[str], user_id: int) -> None:
    """deleteコマンドの処理"""
    if len(args) < 1:
        view.show_error("IDを指定してください: python app.py delete 1")
        return
    memo_id = int(args[0])
    usecase = DeleteMemoUseCase(memo_repository)
    success = usecase.execute(memo_id, user_id=user_id)
    if success:
        view.show_deleted(memo_id)
    else:
        view.show_not_found(memo_id)


def handle_tag(args: list[str], user_id: int) -> None:
    """tagコマンドの処理: メモにタグを付ける"""
    if len(args) < 2:
        view.show_error('IDとタグ名を指定してください: python app.py tag 1 "重要"')
        return
    memo_id = int(args[0])
    tag_name = args[1]
    usecase = AddTagToMemoUseCase(memo_repository, tag_repository)
    memo = usecase.execute(memo_id, tag_name, user_id=user_id)
    if memo is None:
        view.show_not_found(memo_id)
    else:
        view.show_tag_added(memo_id, tag_name)


def handle_untag(args: list[str], user_id: int) -> None:
    """untagコマンドの処理: メモからタグを外す"""
    if len(args) < 2:
        view.show_error('IDとタグ名を指定してください: python app.py untag 1 "重要"')
        return
    memo_id = int(args[0])
    tag_name = args[1]
    usecase = RemoveTagFromMemoUseCase(memo_repository, tag_repository)
    memo = usecase.execute(memo_id, tag_name, user_id=user_id)
    if memo is None:
        view.show_not_found(memo_id)
    else:
        view.show_tag_removed(memo_id, tag_name)


def handle_search(args: list[str], user_id: int) -> None:
    """searchコマンドの処理: タグでメモを検索"""
    if len(args) < 1:
        view.show_error('タグ名を指定してください: python app.py search "重要"')
        return
    tag_name = args[0]
    usecase = SearchByTagUseCase(memo_repository)
    memos = usecase.execute(tag_name, user_id=user_id)
    view.show_search_results(tag_name, memos)


def handle_tags(user_id: int) -> None:
    """tagsコマンドの処理: 全タグ一覧"""
    usecase = ListTagsUseCase(tag_repository)
    tags = usecase.execute()
    view.show_tags(tags)


def handle_logout(args: list[str], user_id: int) -> None:
    """logoutコマンド: ログアウト"""
    session_info = load_session()
    if session_info is not None:
        _, token = session_info
        LogoutUserUseCase(session_repository).execute(token)
    clear_session()
    view.show_logged_out()


def handle_whoami(args: list[str], user_id: int) -> None:
    """whoamiコマンド: ログイン中のユーザーを表示"""
    user = user_repository.find_by_id(user_id)
    if user is not None:
        view.show_current_user(user.username)


# --- コマンドルーティング ---


PUBLIC_COMMANDS = {
    "register": handle_register,
    "login": handle_login,
}

AUTH_COMMANDS = {
    "add": handle_add,
    "list": lambda args, uid: handle_list(uid),
    "edit": handle_edit,
    "delete": handle_delete,
    "tag": handle_tag,
    "untag": handle_untag,
    "search": handle_search,
    "tags": lambda args, uid: handle_tags(uid),
    "logout": handle_logout,
    "whoami": handle_whoami,
}


def main() -> None:
    """コマンドライン引数を解析して適切なハンドラに振り分ける"""
    if len(sys.argv) < 2:
        view.show_help()
        return

    command = sys.argv[1]
    args = sys.argv[2:]

    # 公開コマンド（認証不要）
    if command in PUBLIC_COMMANDS:
        PUBLIC_COMMANDS[command](args)
        return

    # 認証が必要なコマンド
    if command in AUTH_COMMANDS:
        user_id = get_current_user_id()
        if user_id is None:
            view.show_login_required()
            return
        AUTH_COMMANDS[command](args, user_id)
        return

    view.show_unknown_command(command)
