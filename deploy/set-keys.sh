#!/usr/bin/env bash
# Write the server's env file by asking for each value. Run it on the server:
#   ssh -t deploy@HOST /srv/cited/app/deploy/set-keys.sh
# Keys are not shown while typed and never reach the shell history.
set -euo pipefail

FILE=${ENV_FILE:-/srv/cited/.env}
umask 077

current() { [ ! -f "$FILE" ] || sed -n "s/^$1=//p" "$FILE" | tail -1; }

# ask NAME PROMPT DEFAULT [secret]
ask() {
    local value fallback hint
    fallback=$(current "$1")
    fallback=${fallback:-$3}
    if [ "${4:-}" = secret ]; then
        hint=${fallback:+" (Enter keeps the saved one)"}
        read -rsp "$2$hint: " value
        echo >&2
    else
        read -rp "$2${fallback:+ [$fallback]}: " value
    fi
    printf '%s=%s\n' "$1" "${value:-$fallback}"
}

# The database keeps the password it was created with, so make one only once.
password=$(current POSTGRES_PASSWORD)
password=${password:-$(openssl rand -hex 24)}

new=$(mktemp "$FILE.XXXXXX")
trap 'rm -f "$new"' EXIT
{
    # No default: the machine's own name is often an internal one that no certificate
    # can be issued for.
    ask SITE_ADDRESS "Public host name of the site, such as cited.example.com" ""
    echo "POSTGRES_PASSWORD=$password"
    echo "LLM_PROVIDERS=groq,gemini"
    ask GROQ_API_KEY "Groq API key" "" secret
    ask GEMINI_API_KEY "Gemini API key" "" secret
    ask GEMINI_MODEL "Gemini model" "gemini-3.5-flash-lite"
    ask DEMO_ANSWERS_PER_DAY "Model answers per day, for all visitors" "150"
} > "$new"
grep -q '^SITE_ADDRESS=.' "$new" || { echo "a host name is needed; nothing saved" >&2; exit 1; }
mv "$new" "$FILE"
echo "saved $FILE"
