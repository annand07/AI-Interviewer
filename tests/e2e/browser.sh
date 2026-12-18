export DATABASE_PATH=/tmp/browser.db LIVEKIT_URL=ws://127.0.0.1:7880 LIVEKIT_API_KEY=devkey LIVEKIT_API_SECRET=devsecret PYTHONPATH=.
rm -f $DATABASE_PATH
${LIVEKIT_SERVER:-livekit-server} --dev --bind 127.0.0.1 >/tmp/lks.log 2>&1 & S=$!
python tests/e2e/stub_agent.py start >/tmp/agent.log 2>&1 & A=$!
python -m uvicorn app.main:app --port 8000 >/tmp/api.log 2>&1 & B=$!
python -m streamlit run frontend/app.py --server.headless true >/tmp/st.log 2>&1 & U=$!
for i in $(seq 90); do grep -q "registered worker" /tmp/agent.log 2>/dev/null && break; sleep 1; done; sleep 3; timeout 200 python tests/e2e/browser.py; code=$?
kill -9 $S $(pgrep -P $A) $A ${B:-} ${U:-} 2>/dev/null; wait 2>/dev/null; exit $code

