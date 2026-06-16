#!/usr/bin/env bash
# CyberPulse AI - News Curation Scraper Runner
# Source the venv and run the scraper
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Activate virtual environment
source /home/team/shared/venv/bin/activate

python3 scraper.py "$@"