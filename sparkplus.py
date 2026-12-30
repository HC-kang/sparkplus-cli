#!/usr/bin/env python3
"""스파크플러스 회의실 CLI (비공식 API).

설정: 환경변수 SPARKPLUS_ID / SPARKPLUS_PASSWORD / SPARKPLUS_BRANCH(지점 번호),
없으면 ~/.config/sparkplus/env (KEY=VALUE, chmod 600) 에서 읽는다.
"""
import argparse, json, os, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

MEMBER = "https://api.member.sparkplus.co"
APP = "https://api.app.sparkplus.co"
KST = timezone(timedelta(hours=9))
# 브라우저 UA를 고정한다. 401/403이 나면 Chrome major 버전을 올려 본다.
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36"
ENV_FILE = os.path.expanduser("~/.config/sparkplus/env")


def load_env():
    if os.path.exists(ENV_FILE):
        for line in open(ENV_FILE):
            k, _, v = line.strip().partition("=")
            if k and not k.startswith("#"):
                os.environ.setdefault(k.removeprefix("export ").strip(), v.strip().strip("'\""))


def creds():
    load_env()
    i, p = os.environ.get("SPARKPLUS_ID"), os.environ.get("SPARKPLUS_PASSWORD")
    if not (i and p):
        sys.exit(f"SPARKPLUS_ID / SPARKPLUS_PASSWORD 가 없습니다 (환경변수 또는 {ENV_FILE})")
    return i, p


def call(method, url, token=None, body=None, query=None):
    if query:
        url += "?" + "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in query.items() if v not in (None, ""))
    h = {"User-Agent": UA, "Origin": "https://www.sparkplus.co", "Referer": "https://www.sparkplus.co/",
         "Accept": "application/json"}
    data = None
    if body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json; charset=utf-8"
    if token:
        h["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, h, method=method), timeout=20) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {url} → {e.code}: {e.read().decode(errors='replace')[:500]}")
    j = json.loads(raw or b"null")
    return j.get("data", j) if isinstance(j, dict) else j


def login():
    i, p = creds()
    d = call("POST", f"{MEMBER}/login", body={"id": i, "password": p})
    tok = (d or {}).get("accessToken")
    if not tok:
        sys.exit(f"로그인 응답에 accessToken 없음: keys={list((d or {}).keys())}")
    # 새 토큰은 멤버십 미선택 상태라 예약 API가 401 MEMBERSHIP_REQUIRED를 준다. 웹의 멤버십 선택과 같은 호출.
    # 쓸 수 있는 첫 멤버십을 고른다. 멤버십이 여러 개인 계정은 지원하지 않는다.
    ms = [m for m in call("GET", f"{APP}/member/membership", tok)["membershipList"] if m["membershipStatus"] == "available"]
    if not ms:
        sys.exit("사용 가능한 멤버십이 없습니다")
    m = ms[0]
    call("PUT", f"{APP}/member/membership-choice/{m['memberId']}/{m['membershipId']}", tok,
         query={"accessDomain": m["accessDomain"]})
    return tok


def kst_iso(date, hhmm):
    return datetime.fromisoformat(f"{date}T{hhmm}:00").replace(tzinfo=KST).astimezone(timezone.utc) \
        .isoformat(timespec="milliseconds").replace("+00:00", "Z")


def hm(s):
    return s[11:16]


def cmd_login(a):
    tok = login()
    me = call("GET", f"{MEMBER}/user", tok)
    print("로그인 OK. user keys:", sorted(me.keys()) if isinstance(me, dict) else type(me).__name__)


def branch_id(a):
    load_env()
    b = a.branch or os.environ.get("SPARKPLUS_BRANCH")
    if not b:
        sys.exit(f"지점 번호가 없습니다. --branch 를 붙이거나 {ENV_FILE} 에 SPARKPLUS_BRANCH 를 넣으세요 (찾는 법: README)")
    return int(b)


def cmd_rooms(a):
    branch = branch_id(a)
    tok = login()
    d = call("GET", f"{APP}/reservation/workmodule/{branch}/meetingroom", tok,
             query={"reservationDate": a.date, "floorType": a.floor, "meetingroomType": a.type})
    print(d["branchInfo"]["branchName"].strip(), a.date)
    for r in d["branchMeetingroomWorkModuleList"]:
        res = r.get("reservationList") or []
        if a.mine:
            res = [x for x in res if x.get("myReservationYn") == "Y"]
            if not res:
                continue
        busy = ", ".join(f"{hm(x['reservationStartDatetime'])}-{hm(x['reservationEndDatetime'])}"
                         + ("(내 예약 #%s)" % x["reservationId"] if x.get("myReservationYn") == "Y" else "")
                         for x in res) or "비어 있음"
        print(f"[{r['meetingroomId']:>4}] {r['meetingRoomName']:<14} {r['seatCount']:>2}석 "
              f"{r['paymentCreditAmountPerHour']}cr/h (피크 {r['peakStartTime'][:5]}-{r['peakEndTime'][:5]} "
              f"{r['paymentCreditAmountPerPeakHour']}cr) | {busy}")


def cmd_book(a):
    body = {"meetingroomId": a.room, "reservationStartDate": kst_iso(a.date, a.start),
            "reservationEndDate": kst_iso(a.date, a.end)}
    print("요청:", json.dumps(body, ensure_ascii=False))
    if not a.yes:
        print("dry-run 입니다. 실제 예약은 --yes 를 붙이세요 (크레딧 차감).")
        return
    print(json.dumps(call("POST", f"{APP}/reservation/meetingroom", login(), body), ensure_ascii=False, indent=1))


def cmd_cancel(a):
    if not a.yes:
        print(f"dry-run: 예약 #{a.id} 취소. 실제 취소는 --yes 를 붙이세요.")
        return
    print(json.dumps(call("DELETE", f"{APP}/reservation/meetingroom/{a.id}", login(),
                          query={"accessDomain": "direct"}), ensure_ascii=False, indent=1))


def main():
    today = datetime.now(KST).date().isoformat()
    ap = argparse.ArgumentParser(prog="sparkplus")
    ap.add_argument("--branch", type=int, help="지점 번호 (기본 SPARKPLUS_BRANCH)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("login").set_defaults(f=cmd_login)
    p = sp.add_parser("rooms"); p.set_defaults(f=cmd_rooms)
    p.add_argument("--date", default=today); p.add_argument("--floor", help="4,5,6 (쉼표)")
    p.add_argument("--type", help="meeting-room 등"); p.add_argument("--mine", action="store_true")
    p = sp.add_parser("book"); p.set_defaults(f=cmd_book)
    p.add_argument("room", type=int); p.add_argument("start", help="HH:MM"); p.add_argument("end", help="HH:MM")
    p.add_argument("--date", default=today); p.add_argument("--yes", action="store_true")
    p = sp.add_parser("cancel"); p.set_defaults(f=cmd_cancel)
    p.add_argument("id", type=int); p.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    assert kst_iso("2026-11-17", "10:00") == "2026-11-17T01:00:00.000Z"  # 시각 변환 자체 검사
    main()
