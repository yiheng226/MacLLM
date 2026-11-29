"""在這台 Mac 上重設某個帳號的密碼（給管理員忘記密碼時用）。由「Reset Password.command」呼叫。
只改那個人的密碼、把他其他地方的登入登出；其他帳號、文件、對話都不動。網頁上沒有這個功能。
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import auth, db  # noqa: E402


def main():
    admins = [u["username"] for u in db.q("SELECT username FROM users WHERE role = 'admin' ORDER BY username")]
    if not db.one("SELECT 1 FROM users LIMIT 1"):
        print("\n  There are no accounts yet. Open the assistant in the browser to create the first administrator.")
        return 1
    for _ in range(3):
        un = input("\n  Username to reset: ").strip()
        u = db.one("SELECT * FROM users WHERE username = ?", (un,))
        if u:
            break
        print(f"  There is no account called \"{un}\".")
        print("  Administrator accounts: " + (", ".join(admins) if admins else "(none)"))
    else:
        print("\n  Nothing was changed.")
        return 1
    for _ in range(3):
        pw = getpass.getpass(f"  New password for {un} (at least {auth.MIN_PW} characters, not shown while typing): ")
        if len(pw) < auth.MIN_PW:
            print(f"  Too short. Use at least {auth.MIN_PW} characters."); continue
        if getpass.getpass("  Type the new password again: ") != pw:
            print("  The two passwords are different. Try again."); continue
        db.ex("UPDATE users SET pw = ? WHERE id = ?", (auth.hash_pw(pw), u["id"]))
        auth.end_all_sessions(u["id"])
        print(f"\n  Done. {un} can now sign in with the new password.")
        print("  Anyone signed in as this account elsewhere has been signed out.")
        if not u["active"]:
            print("  Note: this account is disabled. Another administrator can enable it on the Users page.")
        return 0
    print("\n  Nothing was changed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
