# TrustAI Platform - PostgreSQL Setup Guide

## PostgreSQL Installation

### Windows
```powershell
# Download PostgreSQL installer from https://www.postgresql.org/download/windows/
# Or use Chocolatey
choco install postgresql

# Set environment variables
$env:PGPASSWORD = "trustai_password"
```

### Linux/Mac
```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib

# Mac (using Homebrew)
brew install postgresql
brew services start postgresql
```

## Database Setup

### 1. Create Database and User

```sql
-- Connect to PostgreSQL as superuser
psql -U postgres

-- Create database
CREATE DATABASE trustai_db;

-- Create user
CREATE USER trustai_user WITH PASSWORD 'trustai_password';

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE trustai_db TO trustai_user;

-- Connect to trustai_db
\c trustai_db

-- Grant schema privileges
GRANT ALL ON SCHEMA public TO trustai_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO trustai_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO trustai_user;

\q
```

### 2. Configure Environment

Create `.env` file in `backend/` directory:

```env
DATABASE_URL=postgresql://trustai_user:trustai_password@localhost:5432/trustai_db
```

### 3. Initialize Schema

The schema will be automatically initialized when you start the backend:

```bash
cd backend
source venv/bin/activate  # On Windows: venv\Scripts\activate
python run.py
```

Alternatively, run schema manually:

```bash
psql -U trustai_user -d trustai_db -f database/schema.sql
```

## Verify Installation

```bash
# Connect to database
psql -U trustai_user -d trustai_db

# List tables
\dt

# Should see:
# - projects
# - datasets
# - data_health_reports
# - models
# - predictions
# - trust_scores
# - audit_logs
# - shap_history
# - fairness_metrics
# - user_feedback
# - alerts

# Check a table
SELECT * FROM projects LIMIT 5;

\q
```

## Troubleshooting

### Connection Issues

```bash
# Check PostgreSQL is running
sudo service postgresql status  # Linux
brew services list  # Mac
Get-Service postgresql*  # Windows

# Start PostgreSQL
sudo service postgresql start  # Linux
brew services start postgresql  # Mac
Start-Service postgresql*  # Windows
```

### Permission Issues

```sql
-- Grant all necessary permissions
GRANT ALL ON SCHEMA public TO trustai_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO trustai_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO trustai_user;
```

### Reset Database

```bash
# Drop and recreate database
psql -U postgres
DROP DATABASE trustai_db;
CREATE DATABASE trustai_db;
GRANT ALL PRIVILEGES ON DATABASE trustai_db TO trustai_user;
\q

# Re-run schema
psql -U trustai_user -d trustai_db -f backend/database/schema.sql
```

## Configuration Options

### Using Different Credentials

Update `DATABASE_URL` in `.env`:

```env
DATABASE_URL=postgresql://your_user:your_password@your_host:your_port/your_db
```

### Using Docker PostgreSQL

```bash
# Run PostgreSQL in Docker
docker run --name trustai-postgres \
  -e POSTGRES_DB=trustai_db \
  -e POSTGRES_USER=trustai_user \
  -e POSTGRES_PASSWORD=trustai_password \
  -p 5432:5432 \
  -d postgres:15

# Wait for container to start
sleep 5

# Initialize schema
docker exec -i trustai-postgres psql -U trustai_user -d trustai_db < backend/database/schema.sql
```

## Next Steps

After PostgreSQL is set up:

1. Install Python dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

2. Start backend:
   ```bash
   cd backend
   python run.py
   ```

3. Verify API:
   - Open http://localhost:8000
   - Check http://localhost:8000/docs for API documentation

4. Test database integration:
   - Upload a file via API
   - Check database: `SELECT * FROM datasets;`
