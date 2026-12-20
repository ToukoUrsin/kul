#!/usr/bin/env bash
# Run a modal CLI command with the workspace token from the environment.
exec bash -c 'export MODAL_TOKEN_ID=$MODAL_TOKEN_ID MODAL_TOKEN_SECRET=$MODAL_TOKEN_SECRET; exec modal "$@"' modal "$@"
