# AdverSe Dashboard - phone control panel
# Run: uvicorn dashboard:app --host 0.0.0.0 --port 8000
# Phone: http://VPS-IP:8000/?password=YOUR_PASSWORD

import threading
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, JSONResponse

import config
from engine import AdverSeEngine

app = FastAPI(title="AdverSe")
engine = AdverSeEngine()
thread = threading.Thread(target=engine.run, daemon=True)
thread.start()

def authorised(password):
    return config.DASHBOARD_PASSWORD and password == config.DASHBOARD_PASSWORD

@app.get("/", response_class=HTMLResponse)
def home(password: str = Query(default="")):
    if not authorised(password):
        return "<h2>AdverSe</h2><p>Add ?password=YOUR_PASSWORD to the link.</p>"
    return f"""
    <html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>AdverSe</title>
    <style>
      body {{ font-family: sans-serif; background:#0d1117; color:#e6edf3; padding:16px; }}
      button {{ width:100%; padding:16px; margin:8px 0; font-size:18px;
                border:0; border-radius:10px; }}
      .pause {{ background:#d29922; }} .resume {{ background:#238636; color:white; }}
      .kill {{ background:#da3633; color:white; font-weight:bold; }}
      pre {{ background:#161b22; padding:12px; border-radius:10px; overflow:auto; }}
    </style></head><body>
    <h1>AdverSe</h1>
    <p>Mode: <b>{config.MODE}</b></p>
    <button class="pause" onclick="act('pause')">Pause Trading</button>
    <button class="resume" onclick="act('resume')">Resume Trading</button>
    <button class="kill" onclick="if(confirm('Close ALL real trades?')) act('kill')">
      KILL SWITCH - Close All Real Trades</button>
    <h3>Status</h3><pre id="status">loading...</pre>
    <script>
      const pw = "{password}";
      async function act(action) {{
        await fetch("/api/" + action + "?password=" + pw, {{method:"POST"}});
        refresh();
      }}
      async function refresh() {{
        const r = await fetch("/api/status?password=" + pw);
        document.getElementById("status").textContent =
          JSON.stringify(await r.json(), null, 2);
      }}
      refresh(); setInterval(refresh, 15000);
    </script></body></html>
    """

@app.get("/api/status")
def status(password: str = Query(default="")):
    if not authorised(password):
        return JSONResponse({"error": "unauthorised"}, status_code=401)
    return engine.status()

@app.post("/api/pause")
def pause(password: str = Query(default="")):
    if not authorised(password):
        return JSONResponse({"error": "unauthorised"}, status_code=401)
    engine.paused = True
    return {"paused": True}

@app.post("/api/resume")
def resume(password: str = Query(default="")):
    if not authorised(password):
        return JSONResponse({"error": "unauthorised"}, status_code=401)
    engine.paused = False
    return {"paused": False}

@app.post("/api/kill")
def kill(password: str = Query(default="")):
    if not authorised(password):
        return JSONResponse({"error": "unauthorised"}, status_code=401)
    closed = engine.kill_switch()
    return {"closed_real_trades": closed, "paused": True}
