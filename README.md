# Industrial Operations Suite

[![Checks](https://github.com/PSIMS226/industrial-operations-suite/actions/workflows/checks.yml/badge.svg)](https://github.com/PSIMS226/industrial-operations-suite/actions/workflows/checks.yml)

A full-stack web app for running a factory floor: equipment, maintenance work orders, parts inventory, downtime, production and shift handoffs in one place. It has a Spring Boot REST API, a React frontend, a PostgreSQL database, and Python scripts that analyze the history.

![Dashboard showing equipment status, open work orders, alerts, downtime and overall OEE](screenshots/dashboard.png)

It's built for people on the floor, not for IT. A supervisor or operator can log a breakdown, start a work order or check the day's production using plain language and color-coded statuses.

## Features

| Page | What it does |
| --- | --- |
| **Dashboard** | Equipment online, open work orders, active alerts, ongoing downtime, and production KPIs for the last 30 days |
| **Equipment** | Registry of machines with location, status, manufacturer and maintenance interval |
| **Work Orders** | Create, start, complete and cancel maintenance jobs, with priority, technician and cost |
| **Inventory** | Parts and materials with reorder points; raises an alert when an adjustment leaves an item low |
| **Downtime** | Log and resolve downtime by category, with root cause |
| **Production** | Log production runs; OEE is calculated automatically |
| **Shift Reports** | Shift summaries that go from draft to submitted to approved |
| **Alerts** | Info, warning, critical and emergency alerts to acknowledge and resolve |

**OEE** (Overall Equipment Effectiveness) is the standard measure of manufacturing productivity: Availability × Performance × Quality.

<details>
<summary><strong>More screenshots</strong></summary>

**Equipment**
![Equipment page](screenshots/equipment.png)

**Work Orders**
![Work Orders page](screenshots/workorders.png)

**Inventory**
![Inventory page](screenshots/inventory.png)

**Downtime**
![Downtime page](screenshots/downtime.png)

**Production**
![Production page](screenshots/production.png)

**Shift Reports**
![Shift Reports page](screenshots/shiftreports.png)

**Alerts**
![Alerts page](screenshots/alerts.png)

</details>

## Tech stack

| Layer | Technology |
| --- | --- |
| **Backend** | Java 21, Spring Boot 3.5, Spring Data JPA / Hibernate, Lombok |
| **Frontend** | React 19, Vite, React Router, Recharts, Axios |
| **Database** | PostgreSQL |
| **Analytics** | Python, pandas, Matplotlib, SQLAlchemy |
| **CI** | GitHub Actions: builds both apps, runs the backend tests, and launches the full app on Linux and Windows for every pull request |

## Getting started

You need Java 21+, Node.js 20.19+ (or 22.12+), and PostgreSQL running. Python 3 is only needed for the analytics.

```bash
git clone https://github.com/PSIMS226/industrial-operations-suite.git
cd industrial-operations-suite
```

**macOS / Linux**

```bash
./start.sh
```

**Windows (PowerShell)**

```powershell
.\start.ps1
```

Enter your PostgreSQL password when asked, then open **http://localhost:5173**. Press Ctrl+C to stop.

The script creates the database, starts the backend and frontend, and loads sample data the first time. It also keeps the sample dates recent, so the 30-day dashboard always has something to show. Logs go to `logs/`.

- To run the Python analytics too, add `--analytics` (`-Analytics` on Windows).
- To change the connection, set `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` or `DB_NAME`.

<details>
<summary><strong>Set it up by hand instead</strong></summary>

1. Create the database:

   ```bash
   createdb -U postgres industrial_ops
   ```

2. Create `src/main/resources/application-local.properties`. Git ignores this file, so your password stays on your computer.

   ```properties
   spring.datasource.username=postgres
   spring.datasource.password=your_password
   ```

3. Start the backend. It creates the tables and runs at `http://localhost:8080/api`.

   ```bash
   ./mvnw spring-boot:run
   ```

4. In a second terminal, load the sample data:

   ```bash
   psql -U postgres -d industrial_ops -f database/sample_data.sql
   psql -U postgres -d industrial_ops -f database/refresh_sample_dates.sql
   ```

5. Start the frontend at `http://localhost:5173`:

   ```bash
   cd frontend-react
   npm install
   npm run dev
   ```

</details>

## Tests

```bash
./mvnw test
```

The backend tests cover the OEE calculation and KPI summary, the work order steps, and stock levels with their alerts. They need PostgreSQL running and the app started once, so the database and settings exist. Database changes made by the tests are rolled back.

## Python analytics

The app shows what's happening now. The scripts in [`analytics-python/`](analytics-python/README.md) look for patterns in the history:

- **Predictive maintenance** scores each machine's failure risk from 0 to 100.
- **Downtime analysis** finds the few causes behind most of the lost time (Pareto analysis).
- **Production KPIs** shows whether availability, performance or quality is holding OEE back.

## Project structure

```
industrial-operations-suite/
├── src/main/java/com/industrialops/
│   ├── controller/       REST endpoints, one per module
│   ├── service/          Business logic
│   ├── repository/       Database queries
│   ├── model/            JPA entities
│   ├── dto/              API response objects
│   └── config/           CORS and error handling
├── frontend-react/src/
│   ├── pages/            One folder per page
│   ├── components/       Shared components
│   ├── hooks/            Shared data loading
│   └── services/         API client
├── analytics-python/     Analysis scripts and charts
├── database/             Sample data
├── screenshots/
├── start.sh              Launcher for macOS / Linux
└── start.ps1             Launcher for Windows
```

## Roadmap

- **Orchestration:** an agentic layer that reads operational state through the REST API and takes guarded action, with people supervising the exceptions.

## About

Built by **Paul Sims**, who studies Computer Information Systems and Business Administration/Finance at Colorado State University, as a portfolio project where manufacturing operations meet modern software. It reflects a conviction that the next decade of industrial automation will be won in the operational data and decision layer.

[GitHub: PSIMS226](https://github.com/PSIMS226)
