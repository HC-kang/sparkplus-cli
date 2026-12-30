# sparkplus-cli

스파크플러스 회의실의 빈 시간을 조회하고, 예약하고, 취소하는 명령줄 도구다. Python 3.9 이상만 있으면 되고 다른 패키지는 필요 없다.

스파크플러스가 만든 도구가 아니다. 웹사이트가 쓰는 비공개 API를 부르므로 예고 없이 동작하지 않을 수 있다. 자기 계정으로만 쓰고, 짧은 간격으로 반복해서 조회하면 안 된다. 예약하면 계정의 크레딧이 차감된다.

## 설치

```bash
chmod +x sparkplus.py
ln -s "$PWD/sparkplus.py" ~/.local/bin/sparkplus
mkdir -p ~/.config/sparkplus
touch ~/.config/sparkplus/env
chmod 600 ~/.config/sparkplus/env
```

`~/.config/sparkplus/env`에 아래 세 줄을 넣는다. 같은 이름의 환경변수가 있으면 환경변수를 쓴다.

```
SPARKPLUS_ID=로그인 아이디
SPARKPLUS_PASSWORD=비밀번호
SPARKPLUS_BRANCH=지점 번호
```

지점 번호를 찾으려면 브라우저에서 로그인하고 그 지점의 회의실 예약 화면을 연다. 개발자 도구의 네트워크 탭에 보이는 `/reservation/workmodule/<번호>/meetingroom` 요청의 숫자가 지점 번호다.

## 사용

```bash
sparkplus login                                   # 로그인만 확인
sparkplus rooms --date 2027-01-05                 # 그날의 회의실과 예약된 시간
sparkplus rooms --date 2027-01-05 --floor 4,5     # 층을 골라서
sparkplus rooms --date 2027-01-05 --mine          # 내 예약만 (예약 번호 포함)
sparkplus book <방번호> 10:00 11:00 --date 2027-01-05          # 요청 내용만 보여 준다
sparkplus book <방번호> 10:00 11:00 --date 2027-01-05 --yes    # 실제로 예약한다
sparkplus cancel <예약번호> --yes                 # 실제로 취소한다
```

- `--date`를 빼면 오늘(한국 시간)이다.
- 다른 지점은 `sparkplus --branch <번호> rooms`처럼 조회한다.
- `book`과 `cancel`은 `--yes`가 없으면 서버에 아무것도 보내지 않는다.

## 에이전트에서 쓰기

`SKILL.md`는 Claude Code 같은 에이전트용 스킬이다. 스킬 폴더의 `sparkplus/SKILL.md`로 복사하거나 링크한다. 회사나 팀에만 맞는 규칙(자주 쓰는 층, 회의 인원)은 `~/.config/sparkplus/notes.md`에 쓴다. 스킬이 이 파일을 함께 읽는다.
