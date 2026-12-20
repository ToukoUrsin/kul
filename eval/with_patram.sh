#!/usr/bin/env bash
# Run a command with our Patram server's URL and key in the environment (key from the environment).
exec bash -c 'export PATRAM_URL=${PATRAM_URL:-https://touko-ursin--patram-serve-serve.us-east.modal.run} PATRAM_API_KEY=$PATRAM_API_KEY; exec nice -n 10 "$@"' run "$@"
