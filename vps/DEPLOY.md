# AdverSe VPS Deployment Checklist

Do in order. Do not skip demo stage.

## 1. Buy VPS
- Contabo Cloud VPS 4: 4 vCPU, 8GB RAM, 100GB SSD
- Location: Germany
- Image: Windows Server 2022
- Billing: monthly
- Pay: Airtel Global Pay card, load extra for setup fee + exchange

## 2. Connect from phone
- Install Microsoft Windows App (Remote Desktop)
- Add PC: VPS IP, username Administrator, password from Contabo email
- Change Administrator password immediately

## 3. Install software on VPS
- Python 3.12 from python.org, tick "Add Python to PATH"
- Git from git-scm.com
- MT5 from Exness, install TWICE:
    - C:\AdverSe\MT5-Real
    - C:\AdverSe\MT5-Demo
  Second install: change folder name during setup

## 4. Get AdverSe code
Open PowerShell:
  cd C:\
  git clone https://github.com/YOUR-USERNAME/AdverSe.git
  cd AdverSe\vps
  pip install -r requirements.txt

## 5. Configure, VPS only, never commit
Edit config.py:
- MODE = "LAB" first
- DEMO_LOGIN, DEMO_PASSWORD, DEMO_SERVER from Exness demo account
- DASHBOARD_PASSWORD = strong password
- Check SYMBOLS match Exness Market Watch exactly
Leave REAL fields blank during lab stage.

## 6. First run, lab only
  python engine.py
Watch logs: DEMO SCAN lines every minute, LAB trades when score >= 65.
Check demo account in MT5 phone app for trades with comment AdverSe|...

## 7. Dashboard
New PowerShell window:
  cd C:\AdverSe\vps
  uvicorn dashboard:app --host 0.0.0.0 --port 8000
Phone browser: http://VPS-IP:8000/?password=YOUR_PASSWORD
If page does not load, open Windows Firewall port 8000 inbound.

## 8. Auto-start on reboot
Task Scheduler > Create Task:
- Trigger: At startup
- Action: python.exe, arguments engine.py, start in C:\AdverSe\vps
Repeat for dashboard uvicorn command.

## 9. Go LIVE, only after lab proof
Requirements: 100+ lab trades, profit factor above 1.3,
drawdown below 8%, minimum 2 weeks lab data.
Then fill REAL_LOGIN/PASSWORD/SERVER, set MODE = "LIVE",
restart engine, watch first live trade manually.
Risk stays 0.25% per trade. No exceptions.

## Emergency
Phone dashboard > KILL SWITCH closes all real AdverSe trades.
Or MT5 phone app close trades manually.
Or stop engine in PowerShell with Ctrl+C.
