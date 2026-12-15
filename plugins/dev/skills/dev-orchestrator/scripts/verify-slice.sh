#!/usr/bin/env bash
# Universal deterministic mechanical verification gate for vertical slices (V2).
# Language-agnostic core (Path-Driven REAL-INFRA Gate / Anti-Reward-Hacking /
# --test-only / Slice Budget / Secret Guard) + stack auto-detection
# (Go / Node-TS / Python / Rust) + diff-level mutation testing + optional
# project hooks (.agents/verify-project.sh, .agents/real-infra-paths).
# Compatible with macOS default Bash 3.2+ and Linux Bash.
#
# Usage:
#   verify-slice.sh                          # auto-detect stack & changed scope
#   verify-slice.sh --all                    # verify entire repository
#   verify-slice.sh --test-only              # fail if any production file changed
#   verify-slice.sh --strict                 # fail if stack linter/coverage tool missing
#   verify-slice.sh --mutate --diff-base HEAD # run diff-level mutation testing
#   verify-slice.sh --real-infra             # mark REAL-INFRA VERIFIED run

set -euo pipefail

MIN_COVER="${MIN_COVER:-90.0}"
MAX_SLICE_FILES="${MAX_SLICE_FILES:-8}"
DIFF_BASE="${DIFF_BASE:-HEAD}"
STACK="auto"
RUN_ALL=0
HOOK_ONLY=0
REAL_INFRA=0
ALLOW_OFFLINE_MOCK=0
TEST_ONLY=0
RUN_MUTATE=0
STRICT_MODE=0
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
  --real-infra          Tag report as REAL-INFRA VERIFIED (required on real-infra paths)
  --allow-offline-mock  Local WIP escape hatch for real-infra paths (NOT MERGEABLE)
  --test-only           Fail if diff/untracked files touch any production file
  --mutate              Run diff-level mutation testing (gremlins/stryker/mutmut/cargo-mutants)
  --diff-base <ref>     Git ref for diff/anti-cheat/mutation checks (default: HEAD)
  --strict              Fail if required stack linter or coverage tool is missing
  -h, --help            Show this help message
EOF
}

require_arg() {
  if [ "$#" -lt 2 ] || [ -z "$2" ]; then
    echo "[ERROR] Option $1 requires a value." >&2
    usage >&2
    exit 2
  fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --all) RUN_ALL=1; shift ;;
    --min-cover) require_arg "$1" "${2:-}"; MIN_COVER="$2"; shift 2 ;;
    --max-files) require_arg "$1" "${2:-}"; MAX_SLICE_FILES="$2"; shift 2 ;;
    --stack) require_arg "$1" "${2:-}"; STACK="$2"; shift 2 ;;
    --hook-only) HOOK_ONLY=1; shift ;;
    --real-infra) REAL_INFRA=1; shift ;;
    --allow-offline-mock) ALLOW_OFFLINE_MOCK=1; shift ;;
    --test-only) TEST_ONLY=1; shift ;;
    --mutate) RUN_MUTATE=1; shift ;;
    --diff-base) require_arg "$1" "${2:-}"; DIFF_BASE="$2"; shift 2 ;;
    --strict) STRICT_MODE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    --) shift; while [ "$#" -gt 0 ]; do EXPLICIT_TARGETS+=("$1"); shift; done ;;
    -*) echo "[ERROR] Unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) EXPLICIT_TARGETS+=("$1"); shift ;;
  esac
done

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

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

HAS_BASE=0
if git rev-parse --verify "$DIFF_BASE" >/dev/null 2>&1; then
  HAS_BASE=1
fi

CHANGED_FILES="$(
  {
    if [ "$HAS_BASE" -eq 1 ]; then
      git diff --name-only "$DIFF_BASE" 2>/dev/null || true
    fi
    git ls-files --others --exclude-standard 2>/dev/null || true
  } | awk 'NF && !seen[$0]++'
)"

# Path-driven mandatory REAL-INFRA gate (extensible via REAL_INFRA_PATH_REGEX or .agents/real-infra-paths)
DEFAULT_INFRA_REGEX='^(migrations|db/migrations|prisma/migrations|deploy|infra|internal/infra|terraform|helm|k8s)(/|$)|(^|/)docker-compose[^/]*\.ya?ml$'
if [ -n "${REAL_INFRA_PATH_REGEX:-}" ]; then
  INFRA_REGEX="$REAL_INFRA_PATH_REGEX"
elif [ -f "$REPO_ROOT/.agents/real-infra-paths" ]; then
  CUSTOM_REGEX="$(awk '!/^[[:space:]]*(#|$)/ { gsub(/^[[:space:]]+|[[:space:]]+$/, ""); if (out != "") out = out "|"; out = out $0 } END { print out }' "$REPO_ROOT/.agents/real-infra-paths")"
  INFRA_REGEX="${CUSTOM_REGEX:-$DEFAULT_INFRA_REGEX}"
else
  INFRA_REGEX="$DEFAULT_INFRA_REGEX"
fi

INFRA_TOUCHED=""
if [ -n "$CHANGED_FILES" ] && [ -n "$INFRA_REGEX" ]; then
  INFRA_TOUCHED="$(printf '%s\n' "$CHANGED_FILES" | grep -E "$INFRA_REGEX" || true)"
fi

if [ "$REAL_INFRA" -eq 1 ]; then
  VERIFY_MODE="REAL-INFRA VERIFIED"
elif [ -n "$INFRA_TOUCHED" ]; then
  if [ "$ALLOW_OFFLINE_MOCK" -eq 1 ]; then
    VERIFY_MODE="OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)"
  else
    echo "[FAIL] BLOCKED_NEEDS_REAL_INFRA: Changes touch real-infrastructure paths without --real-infra:" >&2
    printf '%s\n' "$INFRA_TOUCHED" | sed 's/^/  - /' >&2
    echo "       Re-run with --real-infra against real dependencies," >&2
    echo "       or pass --allow-offline-mock strictly for local WIP (NOT MERGEABLE)." >&2
    exit 1
  fi
elif [ "$ALLOW_OFFLINE_MOCK" -eq 1 ]; then
  VERIFY_MODE="OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)"
else
  VERIFY_MODE="OFFLINE-MOCK ONLY"
fi

echo "================================================================"
echo " Universal Mechanical Slice Gate (V2)"
echo " Stack: $STACK | Mode: $VERIFY_MODE | Min Coverage: ${MIN_COVER}% | Base: $DIFF_BASE"
echo "================================================================"

if [ "$VERIFY_MODE" = "OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)" ]; then
  echo ""
  echo "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!"
  echo "  WARNING: OFFLINE-MOCK WIP ONLY (NOT MERGEABLE)"
  echo "  Real-infra paths changed without --real-infra verification."
  echo "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!"
fi

echo ""
echo "[1/4] Diff, Slice Budget, Secret & Anti-Reward-Hacking Telemetry"

PROD_FILES=""
PROD_COUNT=0
if [ -n "$CHANGED_FILES" ]; then
  PROD_FILES="$(
    printf '%s\n' "$CHANGED_FILES" \
      | grep -Ev '(^docs/|^\.agents/|^\.claude/|^\.pi/|^\.codex/|\.md$|_test\.[^/]+$|\.test\.[^/]+$|\.spec\.[^/]+$|(^|/)tests?/[^/]+$|(^|/)test_[^/]+\.py$|(^|/)conftest\.py$)' \
      | awk 'NF' || true
  )"
  if [ -n "$PROD_FILES" ]; then
    PROD_COUNT="$(printf '%s\n' "$PROD_FILES" | awk 'NF { c++ } END { print c+0 }')"
  fi
fi

if [ "$HAS_BASE" -eq 1 ]; then
  DIFF_STATS="$(git diff --numstat "$DIFF_BASE" 2>/dev/null | awk '$1 ~ /^[0-9]+$/ {add+=$1; del+=$2} END {printf "+%d / -%d (net %+d)", add+0, del+0, (add+0)-(del+0)}')"
else
  DIFF_STATS="n/a (diff base $DIFF_BASE not found)"
fi

echo "  Changed production files : $PROD_COUNT (slice budget <= $MAX_SLICE_FILES)"
echo "  Git diff net lines       : $DIFF_STATS"

if [ "$TEST_ONLY" -eq 1 ] && [ "$PROD_COUNT" -gt 0 ]; then
  echo "  [FAIL] --test-only violation: production file(s) modified or added:" >&2
  printf '%s\n' "$PROD_FILES" | sed 's/^/    - /' >&2
  exit 1
fi

if [ "$PROD_COUNT" -gt "$MAX_SLICE_FILES" ]; then
  echo "  [WARN] Slice touches $PROD_COUNT production files (> $MAX_SLICE_FILES). Consider vertical slicing or ablation review."
fi

if git diff --cached --name-only 2>/dev/null | grep -Eq '(^|/)\.env(\.|$)'; then
  echo "  [FAIL] .env file is staged for commit!" >&2
  exit 1
fi

if [ "$HAS_BASE" -eq 1 ]; then
  if git diff "$DIFF_BASE" -- ':!docs/**' ':!.agents/**' ':!*verify-slice.sh' ':!*verify-slice_test.sh' 2>/dev/null \
    | grep -E '^\+' \
    | grep -Eq '(BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16})'; then
    echo "  [FAIL] Potential private key or AWS access key detected in added diff lines!" >&2
    exit 1
  fi
fi

# Diff-level Anti-Reward-Hacking scan across Go / JS-TS / Python / Rust
scan_code_line_awk='
function check_line(file, lineno, content,    trimmed, ext) {
  trimmed = content
  sub(/^[[:space:]]+/, "", trimmed)
  if (file ~ /\.(go)$/) {
    if (content ~ /\/\/[[:space:]]*nolint([^[:alnum:]_]|$)/) {
      if (!(content ~ /\/\/[[:space:]]*nolint:[[:alnum:]_,.-]+[[:space:]]*\/\/[[:space:]]*[^[:space:]]/)) {
        printf "  - %s:%d: unjustified //nolint (require //nolint:<linter> // <reason>): %s\n", file, lineno, trimmed
      }
    }
    if (!(trimmed ~ /^\/\//) && content ~ /(^|[^[:alnum:]_])t\.Skip(f|Now)?\(/) {
      if (!(content ~ /\/\/[[:space:]]*skip-approved:[[:space:]]*[^[:space:]]/)) {
        printf "  - %s:%d: unapproved t.Skip* (require // skip-approved: <reason>): %s\n", file, lineno, trimmed
      }
    }
  } else if (file ~ /\.(ts|tsx|js|jsx|mjs|cjs)$/) {
    if (content ~ /\/\/[[:space:]]*eslint-disable(-next-line)?[[:space:]]*$/) {
      printf "  - %s:%d: bare eslint-disable without rule/reason: %s\n", file, lineno, trimmed
    }
    if (!(trimmed ~ /^\/\//) && content ~ /(^|[^[:alnum:]_])((test|it|describe)\.skip|xit|xtest|xdescribe)\(/) {
      if (!(content ~ /\/\/[[:space:]]*skip-approved:[[:space:]]*[^[:space:]]/)) {
        printf "  - %s:%d: unapproved JS/TS test skip (require // skip-approved: <reason>): %s\n", file, lineno, trimmed
      }
    }
  } else if (file ~ /\.py$/) {
    if (content ~ /#[[:space:]]*noqa[[:space:]]*$/) {
      printf "  - %s:%d: bare # noqa without code/reason: %s\n", file, lineno, trimmed
    }
    if (!(trimmed ~ /^#/) && content ~ /(@pytest\.mark\.skip|pytest\.skip\(|@unittest\.skip)/) {
      if (!(content ~ /#[[:space:]]*skip-approved:[[:space:]]*[^[:space:]]/)) {
        printf "  - %s:%d: unapproved Python test skip (require # skip-approved: <reason>): %s\n", file, lineno, trimmed
      }
    }
  } else if (file ~ /\.rs$/) {
    if (!(trimmed ~ /^\/\//) && content ~ /#\[ignore\]/) {
      if (!(content ~ /\/\/[[:space:]]*skip-approved:[[:space:]]*[^[:space:]]/)) {
        printf "  - %s:%d: unapproved Rust #[ignore] (require // skip-approved: <reason>): %s\n", file, lineno, trimmed
      }
    }
  }
}
'

ANTI_CHEAT_HITS=""
if [ "$HAS_BASE" -eq 1 ]; then
  DIFF_CHEAT_HITS="$(
    git diff -U0 "$DIFF_BASE" -- ':!docs/**' ':!.agents/**' ':!.claude/**' ':!.codex/**' ':!.pi/**' 2>/dev/null | awk "
      $scan_code_line_awk
      /^\+\+\+ b\// { file = substr(\$0, 7); next }
      /^@@ / {
        hunk = \$0
        sub(/^.*\+/, \"\", hunk)
        sub(/[, ].*$/, \"\", hunk)
        line = hunk + 0
        next
      }
      /^\+/ && !/^\+\+\+/ {
        check_line(file, line, substr(\$0, 2))
        line++
      }
    "
  )"
  if [ -n "$DIFF_CHEAT_HITS" ]; then
    ANTI_CHEAT_HITS="$DIFF_CHEAT_HITS"
  fi
fi

UNTRACKED_CODE_FILES="$(git ls-files --others --exclude-standard 2>/dev/null | grep -E '\.(go|ts|tsx|js|jsx|mjs|cjs|py|rs)$' | grep -Ev '^(docs|\.agents|\.claude|\.codex|\.pi)/' || true)"
if [ -n "$UNTRACKED_CODE_FILES" ]; then
  while IFS= read -r uf; do
    [ -z "$uf" ] && continue
    [ ! -f "$uf" ] && continue
    hits="$(awk -v file="$uf" "$scan_code_line_awk { check_line(file, FNR, \$0) }" "$uf")"
    if [ -n "$hits" ]; then
      if [ -n "$ANTI_CHEAT_HITS" ]; then
        ANTI_CHEAT_HITS="${ANTI_CHEAT_HITS}
${hits}"
      else
        ANTI_CHEAT_HITS="$hits"
      fi
    fi
  done <<< "$UNTRACKED_CODE_FILES"
fi

if [ -n "$ANTI_CHEAT_HITS" ]; then
  echo "  [FAIL] Anti-reward-hacking scan blocked diff:" >&2
  printf '%s\n' "$ANTI_CHEAT_HITS" >&2
  exit 1
fi

GO_RESOLVED_PKGS=()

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
    if [ "$STRICT_MODE" -eq 1 ] && ! command -v golangci-lint >/dev/null 2>&1; then
      echo "  [FAIL] --strict requires golangci-lint on PATH." >&2
      return 1
    fi
    echo "  [INFO] No changed Go packages detected (pass package patterns or --all to force)."
    return 0
  fi

  GO_RESOLVED_PKGS=("${pkgs[@]}")

  local tmp_dir cover_file test_log test_exit cover_failed total_pct cover_blocks
  tmp_dir="$(mktemp -d "${TMPDIR:-/tmp}/verify-slice.XXXXXX")"
  trap 'rm -rf "$tmp_dir"' RETURN
  cover_file="$tmp_dir/coverage.out"
  test_log="$tmp_dir/test.log"

  # Auto-discover direct reverse-dependent consumer packages
  local rev_deps=()
  if [ "$RUN_ALL" -eq 0 ]; then
    local mod_path primary_file
    mod_path="$(go list -m 2>/dev/null || true)"
    primary_file="$tmp_dir/primary_pkgs.txt"
    go list "${pkgs[@]}" 2>/dev/null | awk 'NF && !seen[$0]++' > "$primary_file" || true
    if [ -s "$primary_file" ] && [ -n "$mod_path" ]; then
      while IFS= read -r rpkg; do
        [ -n "$rpkg" ] && rev_deps+=("$rpkg")
      done < <(
        go list -f '{{.ImportPath}} {{range .Imports}}{{.}} {{end}}' ./... 2>/dev/null | awk -v pfile="$primary_file" -v mod="$mod_path" '
          BEGIN {
            while ((getline p < pfile) > 0) {
              if (p != "") primary[p] = 1
            }
            close(pfile)
            prefix = mod "/"
          }
          {
            pkg = $1
            if (pkg == "" || (pkg in primary)) next
            for (i = 2; i <= NF; i++) {
              if ($i in primary) {
                if (pkg == mod) rel = "."
                else if (index(pkg, prefix) == 1) rel = "./" substr(pkg, length(prefix) + 1)
                else rel = pkg
                if (!seen[rel]++) print rel
                break
              }
            }
          }
        '
      )
    fi
  fi

  echo "  Go target packages        : ${pkgs[*]}"
  if [ "${#rev_deps[@]}" -gt 0 ]; then
    echo "  Reverse-dep consumer pkgs : ${rev_deps[*]}"
  else
    echo "  Reverse-dep consumer pkgs : (none)"
  fi

  go vet "${pkgs[@]}"

  if command -v golangci-lint >/dev/null 2>&1; then
    golangci-lint run "${pkgs[@]}"
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires golangci-lint on PATH." >&2
    return 1
  else
    echo "  [WARN] golangci-lint not found on PATH; skipped (pass --strict to enforce)."
  fi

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

  cover_blocks="$(awk 'NR > 1 && NF { c++ } END { print c+0 }' "$cover_file" 2>/dev/null || echo 0)"
  if [ "$cover_blocks" -gt 0 ]; then
    total_pct="$(go tool cover -func="$cover_file" 2>/dev/null | awk '/^total:/ {gsub("%","",$3); print $3}')"
    if [ -n "$total_pct" ]; then
      echo "  Aggregate statement coverage: ${total_pct}% (required >= ${MIN_COVER}%)"
      if ! awk -v p="$total_pct" -v m="$MIN_COVER" 'BEGIN { exit !(p + 0.0 >= m + 0.0) }'; then
        cover_failed=1
      fi
    fi
  else
    echo "  [INFO] No production statements in target package(s) ([no statements]); coverage % gate N/A."
  fi

  [ "$cover_failed" -eq 0 ] || return 1

  if [ "${#rev_deps[@]}" -gt 0 ]; then
    echo "  Running reverse-dependent consumer tests (-race): ${rev_deps[*]}"
    go test -race -count=1 "${rev_deps[@]}"
  fi
}

run_python_gate() {
  if command -v ruff >/dev/null 2>&1; then
    ruff check .
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires ruff on PATH." >&2
    return 1
  else
    echo "  [WARN] ruff not found on PATH; skipped."
  fi
  if command -v pytest >/dev/null 2>&1; then
    if [ "${#EXPLICIT_TARGETS[@]}" -gt 0 ]; then
      pytest --cov --cov-fail-under="$MIN_COVER" ${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"}
    else
      pytest --cov --cov-fail-under="$MIN_COVER"
    fi
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires pytest on PATH." >&2
    return 1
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
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires a \"lint\" script in package.json." >&2
    return 1
  fi
  if node -e 'const p=require("./package.json"); process.exit(p.scripts && p.scripts.typecheck ? 0 : 1)' 2>/dev/null; then
    "$pm" run typecheck
  fi
  if node -e 'const p=require("./package.json"); process.exit(p.scripts && p.scripts.test ? 0 : 1)' 2>/dev/null; then
    CI=1 "$pm" test
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires a \"test\" script in package.json." >&2
    return 1
  else
    echo "  [WARN] No \"test\" script in package.json; add coverage enforcement in .agents/verify-project.sh."
  fi
}

run_rust_gate() {
  if cargo clippy --version >/dev/null 2>&1; then
    cargo clippy --all-targets -- -D warnings
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires cargo clippy." >&2
    return 1
  fi
  if cargo llvm-cov --version >/dev/null 2>&1; then
    cargo llvm-cov --fail-under-lines "$MIN_COVER"
  elif [ "$STRICT_MODE" -eq 1 ]; then
    echo "  [FAIL] --strict requires cargo-llvm-cov for coverage enforcement." >&2
    return 1
  else
    cargo test
    echo "  [WARN] cargo-llvm-cov not installed; line coverage threshold (${MIN_COVER}%) not enforced automatically."
  fi
}

run_mutation_gate() {
  case "$STACK" in
    go)
      if [ "$RUN_MUTATE" -eq 1 ]; then
        if ! command -v gremlins >/dev/null 2>&1; then
          echo "  [FAIL] --mutate requires gremlins on PATH. Install with:" >&2
          echo "         go install github.com/go-gremlins/gremlins/cmd/gremlins@latest" >&2
          return 1
        fi
        if [ "${#GO_RESOLVED_PKGS[@]}" -gt 0 ]; then
          gremlins unleash --diff "$DIFF_BASE" "${GO_RESOLVED_PKGS[@]}"
        else
          gremlins unleash --diff "$DIFF_BASE" ./...
        fi
      else
        if ! command -v gremlins >/dev/null 2>&1; then
          echo "  [INFO] Mutation testing skipped (gremlins not installed; install via: go install github.com/go-gremlins/gremlins/cmd/gremlins@latest)."
        else
          echo "  [INFO] Mutation testing skipped (pass --mutate to run gremlins unleash --diff $DIFF_BASE)."
        fi
      fi
      ;;
    node)
      if [ "$RUN_MUTATE" -eq 1 ]; then
        if command -v stryker >/dev/null 2>&1; then
          stryker run
        elif [ -x "./node_modules/.bin/stryker" ]; then
          ./node_modules/.bin/stryker run
        else
          echo "  [FAIL] --mutate requires stryker. Install with: npm i -D @stryker-mutator/core" >&2
          return 1
        fi
      else
        echo "  [INFO] Mutation testing skipped (pass --mutate to run stryker)."
      fi
      ;;
    python)
      if [ "$RUN_MUTATE" -eq 1 ]; then
        if ! command -v mutmut >/dev/null 2>&1; then
          echo "  [FAIL] --mutate requires mutmut on PATH. Install with: uv tool install mutmut" >&2
          return 1
        fi
        mutmut run
      else
        echo "  [INFO] Mutation testing skipped (pass --mutate to run mutmut)."
      fi
      ;;
    rust)
      if [ "$RUN_MUTATE" -eq 1 ]; then
        if ! cargo mutants --version >/dev/null 2>&1; then
          echo "  [FAIL] --mutate requires cargo-mutants. Install with: cargo install cargo-mutants" >&2
          return 1
        fi
        cargo mutants --in-diff <(git diff "$DIFF_BASE")
      else
        echo "  [INFO] Mutation testing skipped (pass --mutate to run cargo mutants)."
      fi
      ;;
    *)
      if [ "$RUN_MUTATE" -eq 1 ]; then
        echo "  [INFO] --mutate set on stack=$STACK; enforce mutation testing in .agents/verify-project.sh."
      else
        echo "  [INFO] Mutation testing skipped (pass --mutate when configured)."
      fi
      ;;
  esac
}

echo ""
echo "[2/4] Language Stack Gate ($STACK)"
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
echo "[3/4] Project Overlay Gate (.agents/verify-project.sh)"
if [ -x "$REPO_ROOT/.agents/verify-project.sh" ]; then
  export REPO_ROOT VERIFY_MODE MIN_COVER RUN_ALL REAL_INFRA ALLOW_OFFLINE_MOCK TEST_ONLY RUN_MUTATE STRICT_MODE DIFF_BASE
  "$REPO_ROOT/.agents/verify-project.sh" ${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"}
elif [ -f "$REPO_ROOT/.agents/verify-project.sh" ]; then
  export REPO_ROOT VERIFY_MODE MIN_COVER RUN_ALL REAL_INFRA ALLOW_OFFLINE_MOCK TEST_ONLY RUN_MUTATE STRICT_MODE DIFF_BASE
  bash "$REPO_ROOT/.agents/verify-project.sh" ${EXPLICIT_TARGETS[@]+"${EXPLICIT_TARGETS[@]}"}
else
  echo "  [INFO] No .agents/verify-project.sh overlay found (optional)."
fi

echo ""
echo "[4/4] Diff-Level Mutation Gate"
run_mutation_gate

echo ""
echo "================================================================"
echo " [PASS] ALL SLICE GATES PASSED | $VERIFY_MODE"
echo "================================================================"
