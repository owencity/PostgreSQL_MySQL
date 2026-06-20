# OCI 측정 가이드 (GitHub Actions → SSH)

GitHub Actions가 SSH로 OCI에 접속해 벤치마크를 돌리고 결과를 아티팩트로 회수한다.
DB·측정은 **OCI 하드웨어(4 vCPU/24GB)** 에서 실행 — 호스팅 러너는 트리거(리모컨) 역할만.

```
GitHub Actions (ubuntu-latest)          OCI Ubuntu (<OCI_HOST>)
  ┌──────────────────────┐   SSH/rsync   ┌────────────────────────────┐
  │ checkout → rsync 레포  │ ───────────▶ │ docker compose up           │
  │ ssh run_all.sh        │              │ 데이터 적재 → 5통념 측정      │
  │ rsync 결과 회수        │ ◀─────────── │ results/run_*.log           │
  │ upload-artifact       │              └────────────────────────────┘
  └──────────────────────┘
```

## 1회성 준비

### (a) OCI에 SSH 키 등록 + 부트스트랩
이미 `ssh ubuntu@<OCI_HOST>`로 접속 가능하므로 그 키를 재사용한다.
OCI에 접속해 도구 설치(최초 1회):
```bash
ssh ubuntu@<OCI_HOST>
# 레포를 미리 한 번 받아두거나, Actions의 첫 rsync가 ~/bench 를 만든다.
git clone <레포URL> ~/bench && cd ~/bench   # 또는 Actions 첫 실행 후
bash scripts/oci_bootstrap.sh               # docker/sysbench/python 설치
exit                                        # docker 그룹 반영 위해 재접속
```

### (b) GitHub Secrets 등록
레포 → Settings → Secrets and variables → Actions → New repository secret:

| Secret | 값 |
|---|---|
| `OCI_HOST` | `<OCI_HOST>` |
| `OCI_USER` | `ubuntu` |
| `OCI_SSH_KEY` | **개인키 전체 내용** (`-----BEGIN ... KEY-----` 포함). OCI 접속에 쓰는 그 키. |

> ⚠️ 개인키는 **절대 레포에 커밋하지 않는다**. Secrets에만 넣는다.
> 키가 없다면 로컬에서 `ssh-keygen -t ed25519 -f oci_key` 생성 후 공개키를 OCI의
> `~/.ssh/authorized_keys`에 추가하고, 개인키(`oci_key`)를 `OCI_SSH_KEY`에 넣는다.

## 실행

레포 → Actions → **OCI Benchmark** → Run workflow → scale 선택(medium 권장) → Run.
완료 후 같은 화면 하단 **Artifacts → oci-benchmark-medium** 다운로드 = `results/run_*.log`.

## 로컬에서 동일 파이프라인 (OCI 없이)
```bash
SCALE=small OCI=0 bash scripts/run_all.sh     # 로컬 Windows/Docker
```

## 비용 메모
- `workflow_dispatch`(수동)만 설정 — 필요할 때만 실행.
- 워크플로 마지막 `down` 스텝이 컨테이너를 내려 자원을 회수(데이터 볼륨은 유지).
- 측정 후 OCI 인스턴스를 STOP 하면 컴퓨트 과금이 멈춘다(블록스토리지는 유지).
