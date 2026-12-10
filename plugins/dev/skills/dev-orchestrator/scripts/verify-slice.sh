#!/usr/bin/env bash
# Universal deterministic mechanical verification gate for vertical slices.
# Language-agnostic core (Diff / Slice Budget / Secret Guard) + stack auto-detection
# (Go / Node-TS / Python / Rust) + optional project hook (.agents/verify-project.sh).
# Compatible with macOS default Bash 3.2+ and Linux Bash.
#
# Usage:
#   verify-slice.sh                       # auto-detect stack & changed scope
#   verify-slice.sh --all                 # verify entire repository
#   verify-slice.sh --min-cover 90        # enforce >= 90% coverage (default)
#   verify-slice.sh --stack go ./pkg/...  # explicit stack & scope
#   verify-slice.sh --real-infra          # mark REAL-INFRA VERIFIED run

set -euo pipefail

MIN_COVER="${MIN_COVER:-90.0}"
MAX_SLICE_FILES="${MAX_SLICE_FILES:-8}"
STACK="auto"
RUN_ALL=0
HOOK_ONLY=0
REAL_INFRA=0
EXPLICIT_TARGETS=()

usage() {
  cat <<'EOF'
Usage: verify-slice.sh [options] [targets...]

Options:
  --all                 Verify entire repository instead of only changed scope
  --min-cover <pct>     Minimum required coverage % (default: 90.0)
  --max-files <n>       Warn if changed production files exceed N (default: 8)
  --stack <name>        Force stack: auto | go | node | python | rust | none
  --hook-only           Run only universal telemetry + .agents/verify-project.sh
  --real-infra          Tag report as REAL-INFRA VERIFIED (use only with real deps)
  -h, --help            Show this help message
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --all) RUN_ALL=1; shift ;;
    --min-cover) MIN_COVER="$2"; shift 2 ;;
    --max-files) MAX_SLICE_FILES="$2"; shift 2 ;;
    --stack) STACK="$2"; shift 2 ;;
    --hook-only) HOOK_ONLY=1; shift ;;
    --real-infra) REAL_INFRA=1; shift ;;
    -h|--help) usage; exit 0 ;;
    --) shift; while [ "$#" -gt 0 ]; do EXPLICIT_TARGETS+=("$1"); shift; done ;;
    -*) echo "[ERROR] Unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) EXPLICIT_TARGETS+=("$1"); shift ;;
  esac
done

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

if [ "$REAL_INFRA" -eq 1 ]; then
  VERIFY_MODE="REAL-INFRA VERIFIED"
else
  VERIFY_MODE="OFFLINE-MOCK ONLY"
fi

if [ "$STACK" = "auto" ]; then
  if [ -f "go.mod" ]; then
    STACK="go"
  elif [ -f "Cargo.toml" ]; then
    STACK="rust"
  elif [ -f "pyproject.toml" ] || [ -f "pytest.ini" ] || [ -f "setup.py" ]; then
    STACK="python"
  elif [ -f "package.json" ]; then
    STACK="node"
  else
    STACK="none"
  fi
fi

echo "================================================================"
echo " Universal Mechanical Slice Gate"
echo " Stack: $STACK | Mode: $VERIFY_MODE | Min Coverage: ${MIN_COVER}%"
echo "================================================================"

echo ""
echo "[1/3] Diff, Slice Budget & Secret Telemetry"

HAS_HEAD=0
if git rev-parse --verify HEAD >/dev/null 2>&1; then
  HAS_HEAD=1
fi

CHANGED_FILES="$(
  {
    if [ "$HAS_HEAD" -eq 1 ]; then
      git diff --name-only HEAD 2>/dev/null || true
    fi
    git ls-files --others --exclude-standard 2>/dev/null || true
  } | awk 'NF && !seen[$0]++'
)"

PROD_COUNT=0
if [ -n "$CHANGED_FILES" ]; then
  PROD_COUNT="$(
    printf '%s\n' "$CHANGED_FILES" \
      | grep -Ev '(^docs/|^\.agents/|^\.claude/|^\.pi/|^\.codex/|\.md$|_test\.[^/]+$|\.test\.[^/]+$|\.spec\.[^/]+$|(^|/)test_[^/]+\.py$)' \
      | awk 'NF' | wc -l | tr -d ' '
  )"
fi

if [ "$HAS_HEAD" -eq 1 ]; then
  DIFF_STATS="$(git diff --numstat HEAD 2>/dev/null | awk '$1 ~ /^[0-9]+$/ {add+=$1; del+=$2} END {printf "+%d / -%d (net %+d)", add+0, del+0, (add+0)-(del+0)}')"
else
  DIFF_STATS="n/a (no HEAD commit yet)"
fi

echo "  Changed production files : $PROD_COUNT (slice budget <= $MAX_SLICE_FILES)"
echo "  Git diff net lines       : $DIFF_STATS"

if [ "$PROD_COUNT" -gt "$MAX_SLICE_FILES" ]; then
  echo "  [WARN] Slice touches $PROD_COUNT production files (> $MAX_SLICE_FILES). Consider vertical slicing or ablation review."
fi

if git diff --cached --name-only 2>/dev/null | grep -Eq '(^|/)\.env(\.|$)'; then
  echo "  [FAIL] .env file is staged for commit!" >&2
  exit 1
fi

if [ "$HAS_HEAD" -eq 1 ]; then
  if git diff HEAD -- ':!docs/**' ':!.agents/**' ':!*verify-slice.sh' 2>/dev/null \
    | grep -E '^\+' \
    | grep -Eq '(BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16})'; then
    echo "  [FAIL] Potential private key or AWS access key detected in added diff lines!" >&2
    exit 1
  fi
fi

run_go_gate() {
  local pkgs=()
  if [ "$RUN_ALL" -eq 1 ]; then
    pkgs=("./...")
  elif [ "${#EXPLICIT_TARGETS[@]}" -gt 0 ]; then
    pkgs=(${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"})
  else
    local changed_go
    changed_go="$(printf '%s\n' "$CHANGED_FILES" | grep '\.go$' || true)"
    if [ -n "$changed_go" ]; then
      while IFS= read -r p; do
        [ -n "$p" ] && pkgs+=("$p")
      done < <(printf '%s\n' "$changed_go" | xargs -I{} dirname {} | awk '!seen[$0]++ { if ($0 == ".") print "."; else print "./" $0 }')
    fi
  fi

  if [ "${#pkgs[@]}" -eq 0 ]; then
    echo "  [INFO] No changed Go packages detected (pass package patterns or --all to force)."
    return 0
  fi

  echo "  Go target packages: ${pkgs[*]}"
  go vet "${pkgs[@]}"

  if command -v golangci-lint >/dev/null 2>&1; then
    golangci-lint run "${pkgs[@]}"
  else
    echo "  [WARN] golangci-lint not found on PATH; skipped."
  fi

  local tmp_dir cover_file test_log test_exit cover_failed total_pct
  tmp_dir="$(mktemp -d "${TMPDIR:-/tmp}/verify-slice.XXXXXX")"
  trap 'rm -rf "$tmp_dir"' RETURN
  cover_file="$tmp_dir/coverage.out"
  test_log="$tmp_dir/test.log"

  set +e
  go test -race -count=1 -covermode=atomic -coverprofile="$cover_file" "${pkgs[@]}" 2>&1 | tee "$test_log"
  test_exit=${PIPESTATUS[0]}
  set -e
  [ "$test_exit" -ne 0 ] && return "$test_exit"

  cover_failed=0
  echo "  Per-package coverage summary:"
  while IFS= read -r line; do
    local pkg pct
    pkg="$(printf '%s\n' "$line" | awk '{print $2}')"
    pct="$(printf '%s\n' "$line" | sed -n 's/.*coverage: \([0-9.]*\)% of statements.*/\1/p')"
    [ -z "$pct" ] && continue
    if awk -v p="$pct" -v m="$MIN_COVER" 'BEGIN { exit !(p + 0.0 >= m + 0.0) }'; then
      printf "    [PASS] %-52s %6s%%\n" "$pkg" "$pct"
    else
      printf "    [FAIL] %-52s %6s%% (< %s%%)\n" "$pkg" "$pct" "$MIN_COVER"
      cover_failed=1
    fi
  done < <(grep 'coverage: [0-9.]*% of statements' "$test_log" || true)

  total_pct="$(go tool cover -func="$cover_file" 2>/dev/null | awk '/^total:/ {gsub("%","",$3); print $3}')"
  if [ -n "$total_pct" ]; then
    echo "  Aggregate statement coverage: ${total_pct}% (required >= ${MIN_COVER}%)"
    if ! awk -v p="$total_pct" -v m="$MIN_COVER" 'BEGIN { exit !(p + 0.0 >= m + 0.0) }'; then
      cover_failed=1
    fi
  fi

  [ "$cover_failed" -eq 0 ]
}

run_python_gate() {
  if command -v ruff >/dev/null 2>&1; then
    ruff check .
  fi
  if command -v pytest >/dev/null 2>&1; then
    if [ "${#EXPLICIT_TARGETS[@]}" -gt 0 ]; then
      pytest --cov --cov-fail-under="$MIN_COVER" ${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"}
    else
      pytest --cov --cov-fail-under="$MIN_COVER"
    fi
  else
    echo "  [WARN] pytest not found on PATH; configure .agents/verify-project.sh for custom Python runner."
  fi
}

run_node_gate() {
  local pm="npm"
  if [ -f "pnpm-lock.yaml" ] && command -v pnpm >/dev/null 2>&1; then
    pm="pnpm"
  elif [ -f "yarn.lock" ] && command -v yarn >/dev/null 2>&1; then
    pm="yarn"
  elif [ -f "bun.lockb" ] && command -v bun >/dev/null 2>&1; then
    pm="bun"
  fi
  echo "  Node package manager: $pm"
  if node -e 'const p=require("./package.json"); process.exit(p.scripts && p.scripts.lint ? 0 : 1)' 2>/dev/null; then
    "$pm" run lint
  fi
  if node -e 'const p=require("./package.json"); process.exit(p.scripts && p.scripts.typecheck ? 0 : 1)' 2>/dev/null; then
    "$pm" run typecheck
  fi
  if node -e 'const p=require("./package.json"); process.exit(p.scripts && p.scripts.test ? 0 : 1)' 2>/dev/null; then
    CI=1 "$pm" test
  else
    echo "  [WARN] No \"test\" script in package.json; add coverage enforcement in .agents/verify-project.sh."
  fi
}

run_rust_gate() {
  if cargo clippy --version >/dev/null 2>&1; then
    cargo clippy --all-targets -- -D warnings
  fi
  if cargo llvm-cov --version >/dev/null 2>&1; then
    cargo llvm-cov --fail-under-lines "$MIN_COVER"
  else
    cargo test
    echo "  [WARN] cargo-llvm-cov not installed; line coverage threshold (${MIN_COVER}%) not enforced automatically."
  fi
}

echo ""
echo "[2/3] Language Stack Gate ($STACK)"
if [ "$HOOK_ONLY" -eq 1 ]; then
  echo "  [INFO] --hook-only set; skipping generic stack gate."
else
  case "$STACK" in
    go) run_go_gate ;;
    python) run_python_gate ;;
    node) run_node_gate ;;
    rust) run_rust_gate ;;
    none) echo "  [INFO] No recognized language manifest at repo root; relying on .agents/verify-project.sh if present." ;;
    *) echo "[ERROR] Unsupported stack: $STACK" >&2; exit 2 ;;
  esac
fi

echo ""
echo "[3/3] Project Overlay Gate (.agents/verify-project.sh)"
if [ -x "$REPO_ROOT/.agents/verify-project.sh" ]; then
  export REPO_ROOT VERIFY_MODE MIN_COVER RUN_ALL REAL_INFRA
  "$REPO_ROOT/.agents/verify-project.sh" ${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"}
elif [ -f "$REPO_ROOT/.agents/verify-project.sh" ]; then
  export REPO_ROOT VERIFY_MODE MIN_COVER RUN_ALL REAL_INFRA
  bash "$REPO_ROOT/.agents/verify-project.sh" ${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"}
else
  echo "  [INFO] No .agents/verify-project.sh overlay found (optional)."
fi

echo ""
echo "================================================================"
echo " [PASS] ALL SLICE GATES PASSED | $VERIFY_MODE"
echo "================================================================"
