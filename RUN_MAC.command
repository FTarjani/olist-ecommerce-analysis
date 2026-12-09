#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r mac/requirements.txt
python mac/run.py
open results/dashboard.html
