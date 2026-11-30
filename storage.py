"""Where the results you enter are kept.

GitHubStore keeps them as a CSV file on a branch of your own GitHub repo: it survives restarts on
Streamlit Cloud, and every save is a commit you can look back on. LocalStore writes a file next to the
app, which is right on your own computer; on Streamlit Cloud that file is lost whenever the app restarts.
"""
from __future__ import annotations

import base64
import csv
import io
from datetime import datetime, timezone
from pathlib import Path

import requests

FIELDS = ["date", "first", "last2", "saved_at", "saved_by"]


class StoreError(Exception):
    """A problem with the store, worded for the person using the app."""


def rows_from_csv(text: str) -> list[dict]:
    return [{k: (r.get(k) or "").strip() for k in FIELDS} for r in csv.DictReader(io.StringIO(text))]


def csv_from_rows(rows: list[dict]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in sorted(rows, key=lambda r: r["date"]):
        w.writerow(r)
    return out.getvalue()


def stamp(rec: dict, user: str) -> dict:
    return {"date": rec["date"], "first": rec["first"], "last2": rec["last2"],
            "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "saved_by": user}


class LocalStore:
    kind = "local"

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.label = "ไฟล์ในเครื่อง (บน Streamlit Cloud จะหายเมื่อแอปรีสตาร์ท)"
        self.key = f"local:{self.path}"

    def load(self) -> list[dict]:
        return rows_from_csv(self.path.read_text(encoding="utf-8")) if self.path.exists() else []

    def _save(self, rows: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(csv_from_rows(rows), encoding="utf-8")
        tmp.replace(self.path)

    def upsert(self, rec: dict, user: str) -> None:
        self._save([r for r in self.load() if r["date"] != rec["date"]] + [stamp(rec, user)])

    def delete(self, date_str: str) -> None:
        self._save([r for r in self.load() if r["date"] != date_str])


class GitHubStore:
    kind = "github"
    API = "https://api.github.com"

    def __init__(self, repo: str, token: str, branch: str = "lotto-data", path: str = "entries.csv",
                 session: requests.Session | None = None):
        self.repo, self.branch, self.path = repo.strip(), branch.strip(), path.strip().lstrip("/")
        self.http = session or requests.Session()
        self.http.headers.update({"Authorization": f"Bearer {token.strip()}",
                                  "Accept": "application/vnd.github+json",
                                  "X-GitHub-Api-Version": "2022-11-28"})
        self.label = f"GitHub: {self.repo} (สาขา {self.branch})"
        self.key = f"github:{self.repo}:{self.branch}:{self.path}"
        self._branch_ready = False

    # -- http
    def _call(self, method: str, url: str, ok=(200, 201), **kw) -> requests.Response:
        try:
            r = self.http.request(method, f"{self.API}{url}", timeout=15, **kw)
        except requests.RequestException as e:
            raise StoreError("เชื่อมต่อ GitHub ไม่ได้ ลองใหม่อีกครั้ง") from e
        if r.status_code in ok:
            return r
        if r.status_code == 401:
            raise StoreError("โทเคน GitHub ไม่ถูกต้องหรือหมดอายุ — สร้างใหม่แล้วแก้ใน Secrets")
        if r.status_code == 403 and r.headers.get("X-RateLimit-Remaining") == "0":
            raise StoreError("เรียก GitHub ถี่เกินไป รอสักครู่แล้วลองใหม่")
        if r.status_code == 403:
            raise StoreError("โทเคน GitHub ไม่มีสิทธิ์เขียน repo นี้ (ต้องตั้ง Contents: Read and write)")
        raise StoreError(f"GitHub ตอบกลับผิดปกติ ({r.status_code})")

    def check(self) -> None:
        """Fail early, with a clear message, when the repo can't be reached with this token."""
        r = self._call("GET", f"/repos/{self.repo}", ok=(200, 404))
        if r.status_code == 404:
            raise StoreError(f"ไม่พบ repo {self.repo} หรือโทเคนเข้าไม่ถึง repo นี้")

    def _read(self) -> tuple[list[dict], str | None]:
        r = self._call("GET", f"/repos/{self.repo}/contents/{self.path}", ok=(200, 404), params={"ref": self.branch})
        if r.status_code == 404:          # no data branch or file yet: nothing saved so far
            return [], None
        body = r.json()
        return rows_from_csv(base64.b64decode(body["content"]).decode("utf-8")), body["sha"]

    def load(self) -> list[dict]:
        return self._read()[0]

    def _ensure_branch(self) -> None:
        if self._branch_ready:
            return
        r = self._call("GET", f"/repos/{self.repo}/branches/{self.branch}", ok=(200, 404))
        if r.status_code == 404:
            base = self._call("GET", f"/repos/{self.repo}").json()["default_branch"]
            sha = self._call("GET", f"/repos/{self.repo}/git/ref/heads/{base}").json()["object"]["sha"]
            self._call("POST", f"/repos/{self.repo}/git/refs", ok=(201, 422),
                       json={"ref": f"refs/heads/{self.branch}", "sha": sha})   # 422: someone else just made it
        self._branch_ready = True

    def _commit(self, change, message: str) -> None:
        """Apply change(rows) -> rows and commit; if someone saved in between, redo it on their version once."""
        self._ensure_branch()
        for attempt in range(2):
            rows, sha = self._read()
            body = {"message": message, "branch": self.branch,
                    "content": base64.b64encode(csv_from_rows(change(rows)).encode("utf-8")).decode("ascii")}
            if sha:
                body["sha"] = sha
            r = self._call("PUT", f"/repos/{self.repo}/contents/{self.path}", ok=(200, 201, 409, 422), json=body)
            if r.status_code in (200, 201):
                return
        raise StoreError("มีคนบันทึกพร้อมกัน ลองกดบันทึกอีกครั้ง")

    def upsert(self, rec: dict, user: str) -> None:
        new = stamp(rec, user)
        self._commit(lambda rows: [r for r in rows if r["date"] != rec["date"]] + [new],
                     f"บันทึกผลงวด {rec['date']}: {rec['first']} / {rec['last2']} ({user})")

    def delete(self, date_str: str) -> None:
        self._commit(lambda rows: [r for r in rows if r["date"] != date_str], f"ลบผลงวด {date_str}")


def make_store(secrets: dict, base_dir: Path):
    gh = dict(secrets.get("github") or {})
    if gh.get("token") and gh.get("repo"):
        return GitHubStore(gh["repo"], gh["token"], gh.get("branch") or "lotto-data", gh.get("path") or "entries.csv")
    return LocalStore(base_dir / "data" / "entries.csv")
