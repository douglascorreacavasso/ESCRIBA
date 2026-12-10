#!/bin/sh
set -eu
cd "$(dirname "$0")/PROGRAMA"
exec .venv/bin/python main.py
