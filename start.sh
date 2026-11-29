#!/bin/sh
cd "$(dirname "$0")"
echo "AI-DLC Framework - Starting..."
python3 server.py
code=$?
echo "AI-DLC server stopped. Exit code: $code"
exit $code
