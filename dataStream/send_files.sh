#!/usr/bin/env bash
# Usage: ./send_files.sh -f <file_list.txt> -h <user@host> [-d <remote_dir>] [-i <identity_file>] [-p <port>]

set -euo pipefail

# --- Resolve script's own directory (works regardless of where you call it from) ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- Defaults ---
REMOTE_DIR="~"
PORT=22
IDENTITY=""
FILE_LIST="rp-files.txt"           # <-- change to your default txt file
REMOTE_HOST="root@192.168.100.42" # <-- change to your default host

# --- Help ---
usage() {
  cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Sends files listed in a text file to a remote host via SCP.

Options:
  -f <file_list>      Path to the .txt file containing file paths (one per line) [required]
  -h <user@host>      Remote host in user@hostname format [required]
  -d <remote_dir>     Remote destination directory (default: ~)
  -i <identity_file>  SSH private key file (optional)
  -p <port>           SSH port (default: 22)
  --help              Show this help message

Example:
  ./send_files.sh -f files.txt -h alice@192.168.1.10 -d /home/alice/uploads -i ~/.ssh/id_rsa
EOF
  exit 0
}

# --- Parse arguments ---
while [[ $# -gt 0 ]]; do
  case "$1" in
    -f) FILE_LIST="$2"; shift 2 ;;
    -h) REMOTE_HOST="$2"; shift 2 ;;
    -d) REMOTE_DIR="$2"; shift 2 ;;
    -i) IDENTITY="$2"; shift 2 ;;
    -p) PORT="$2"; shift 2 ;;
    --help) usage ;;
    *) echo "Unknown option: $1"; usage ;;
  esac
done

# --- Validate required args ---
if [[ -z "$FILE_LIST" || -z "$REMOTE_HOST" ]]; then
  echo "Error: -f (file list) and -h (remote host) must be set (either via flags or script defaults)."
  usage
fi

# --- Resolve FILE_LIST relative to script directory if not an absolute path ---
[[ "$FILE_LIST" != /* ]] && FILE_LIST="$SCRIPT_DIR/$FILE_LIST"

if [[ ! -f "$FILE_LIST" ]]; then
  echo "Error: File list '$FILE_LIST' not found."
  exit 1
fi

# --- Build SCP options ---
SCP_OPTS="-P $PORT"
if [[ -n "$IDENTITY" ]]; then
  SCP_OPTS="$SCP_OPTS -i $IDENTITY"
fi

# --- Transfer files ---
SUCCESS=0
FAIL=0
SKIP=0

echo "Starting file transfer to $REMOTE_HOST:$REMOTE_DIR"
echo "------------------------------------------------------"

while IFS= read -r filepath || [[ -n "$filepath" ]]; do
  # Skip empty lines and comments
  [[ -z "$filepath" || "$filepath" == \#* ]] && continue

  # Resolve filepath relative to script directory if not absolute
  [[ "$filepath" != /* ]] && filepath="$SCRIPT_DIR/$filepath"

  if [[ ! -e "$filepath" ]]; then
    echo "  [SKIP]  $filepath (not found)"
    ((SKIP++)) || true
    continue
  fi

  echo "  [SEND]  $filepath"
  if scp $SCP_OPTS -r "$filepath" "$REMOTE_HOST:$REMOTE_DIR/"; then
    ((SUCCESS++)) || true
  else
    echo "  [FAIL]  $filepath"
    ((FAIL++)) || true
  fi

done < "$FILE_LIST"

echo "------------------------------------------------------"
echo "Done. Sent: $SUCCESS | Failed: $FAIL | Skipped: $SKIP"

# Exit with error code if any transfers failed
[[ $FAIL -eq 0 ]]
