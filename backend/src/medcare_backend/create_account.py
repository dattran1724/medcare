"""Provision the first administrator without exposing passwords in shell history."""
import argparse
from getpass import getpass

from fastapi import HTTPException
from pydantic import ValidationError

from medcare_backend.auth import Register, create_account
from medcare_backend.storage import StorageError, create_store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=["ADMIN", "DOCTOR", "PATIENT"], default="ADMIN")
    args = parser.parse_args()
    password = getpass("Mật khẩu (ít nhất 10 ký tự): ")
    if password != getpass("Nhập lại mật khẩu: "):
        parser.exit(1, "Mật khẩu nhập lại chưa khớp.\n")
    try:
        body = Register(email=args.email, name=args.name, password=password)
    except ValidationError:
        parser.exit(1, "Kiểm tra email, họ tên và mật khẩu (10–128 ký tự).\n")
    store = create_store()
    try:
        with store.transaction():
            account = create_account(store, body, args.role)
        print(f"Đã tạo tài khoản {account.role}: {account.email}")
    except (StorageError, HTTPException) as error:
        parser.exit(1, f"{error.detail if isinstance(error, HTTPException) else error}\n")
    finally:
        store.close()


if __name__ == "__main__":
    main()
