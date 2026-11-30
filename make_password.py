"""Make a login entry for .streamlit/secrets.toml (or Streamlit Cloud → Settings → Secrets).

Usage:  python make_password.py
The password is read without echo and never written anywhere; only its salted hash is printed.
"""
import getpass
import sys

from auth import ROLES, USERNAME_RE, secrets_snippet


def main() -> None:
    username = input("ชื่อผู้ใช้ (a-z 0-9 _ . - อย่างน้อย 3 ตัว): ").strip().lower()
    if not USERNAME_RE.match(username):
        sys.exit("ชื่อผู้ใช้ไม่ถูกรูปแบบ")
    name = input("ชื่อที่แสดง: ").strip() or username
    role = (input("สิทธิ์ admin (บันทึก/ลบผลได้) หรือ viewer (ดูอย่างเดียว) [admin]: ").strip().lower() or "admin")
    if role not in ROLES:
        sys.exit("สิทธิ์ต้องเป็น admin หรือ viewer")
    pw = getpass.getpass("รหัสผ่าน (อย่างน้อย 8 ตัว): ")
    if len(pw) < 8 or pw != getpass.getpass("ยืนยันรหัสผ่าน: "):
        sys.exit("รหัสผ่านสั้นเกินไปหรือไม่ตรงกัน")
    print("\nคัดลอกส่วนนี้ไปวางใน Secrets:\n")
    print(secrets_snippet(username, name.replace('"', "'"), role, pw))


if __name__ == "__main__":
    main()
