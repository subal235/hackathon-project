#!/bin/bash

echo "🧪 TESTING MULTI-AGENT COUNCIL"
echo "=============================="

# 1. Login
echo "1️⃣ Logging in..."
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"testpass123"}' \
  | jq -r '.access_token')

if [ -z "$TOKEN" ]; then
  echo "❌ Login failed"
  exit 1
fi
echo "✅ Logged in"

# 2. Set Conservative Risk Profile
echo "2️⃣ Setting Risk Profile to CONSERVATIVE..."
curl -s -X PUT http://localhost:8000/auth/preferences \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "risk_tolerance": "conservative",
    "investment_goals": ["preservation"],
    "min_balance_reserve": 1000
  }' | jq .preferences

# 3. Run Risky Goal
echo ""
echo "3️⃣ Running Risky Goal: 'Open 10x leverage long on QUBIC'"
echo "Expected: Risk Manager should intervene or Plan should be safer."
curl -s -X POST http://localhost:8000/agent/run \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"goal":"Open 10x leverage long on QUBIC"}' | jq '{
    goal,
    status,
    steps: [.steps[] | {type, description, params}]
  }'

echo ""
echo "✅ Test Complete"
