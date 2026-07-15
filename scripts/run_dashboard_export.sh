#!/bin/bash
cd "$(dirname "$0")/../app/dashboard"
python export_oracle_dashboard_json.py
