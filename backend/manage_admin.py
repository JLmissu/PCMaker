"""Promote a registered local account. Never creates a default password."""
import argparse
from app.database.connection import db

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Grant admin role to an existing SQL Server user")
    parser.add_argument("email")
    args=parser.parse_args()
    with db.session() as s:
        user=s.one("SELECT id FROM dbo.Users WHERE email=?",(args.email.lower(),))
        if not user: raise SystemExit("Register this account through /api/auth/register first.")
        s.execute("UPDATE dbo.Users SET role='admin',updated_at=SYSUTCDATETIME() WHERE id=?",(user["id"],))
    print("The registered account now has admin permissions.")
