export DATABASE_PATH=${DATABASE_PATH:-/tmp/e2e.db} LIVEKIT_URL=ws://127.0.0.1:7880 LIVEKIT_API_KEY=devkey LIVEKIT_API_SECRET=devsecret PYTHONPATH=. SILENCE_NUDGE_SECONDS=${SILENCE_NUDGE_SECONDS:-6}
${LIVEKIT_SERVER:-livekit-server} --dev --bind 127.0.0.1 >/tmp/lks.log 2>&1 & S=$!
python tests/e2e/stub_agent.py start >/tmp/agent.log 2>&1 & A=$!
for i in $(seq 90); do grep -q "registered worker" /tmp/agent.log 2>/dev/null && break; sleep 1; done; timeout 250 python tests/e2e/run.py; code=$?
kill -9 $S $(pgrep -P $A) $A ${B:-} ${U:-} 2>/dev/null; wait 2>/dev/null; exit $code

