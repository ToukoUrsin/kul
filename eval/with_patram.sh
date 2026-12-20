#!/usr/bin/env bash
# Run a command against a Patram 1.5 server. Set PATRAM_URL (and PATRAM_API_KEY if your server has one) first;
# serving/modal_app.py deploys one (vLLM with BharatGen's patch on one L40S) and prints its URL.
: "${PATRAM_URL:?set PATRAM_URL to your Patram 1.5 server}"
exec nice -n 10 "$@"
