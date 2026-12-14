#!/bin/zsh
# Double-click in Finder to run the Pittsburgh map locally.
set -eu
cd "$(dirname "$0")"
url="http://127.0.0.1:8787/"
ready() {
    curl --max-time 2 -fsS "$url" 2>/dev/null | grep -q 'EduEat · Pittsburgh campus map'
}
if ready; then
    open "$url"
    exit 0
fi
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -c 'from backend.map_app import app; import uvicorn' 2>/dev/null; then
    if command -v uv >/dev/null; then
        [[ -x .venv/bin/python ]] || uv venv --python '>=3.11' .venv
        uv pip install --python .venv/bin/python -r backend/map-requirements.txt
    else
        python3 -m venv .venv
        .venv/bin/python -m pip install -r backend/map-requirements.txt
    fi
fi
(
    for n in {1..40}; do
        if ready; then
            open "$url"
            exit 0
        fi
        sleep 0.25
    done
) &
echo "EduEat runs at $url • Press Control-C to stop."
exec .venv/bin/python backend/map_app.py
