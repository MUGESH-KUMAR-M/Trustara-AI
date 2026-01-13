# 🛡️ TrustAI Platform

> End-to-End Trustworthy AI with Data Quality, Transparency, and Complete Audit Trails

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Node.js 18+](https://img.shields.io/badge/node-18+-green.svg)](https://nodejs.org/)

---

## 🎯 Problem & Solution

**95% of AI projects fail due to poor data quality and lack of transparency.**

TrustAI Platform is the first unified solution that provides:
- ✅ Automated data quality checking (15+ checks)
- ✅ Smart EDA with natural language queries
- ✅ Explainable AI by default (SHAP + feature importance)
- ✅ Complete audit trails for compliance

---

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 18+
- 8GB RAM minimum

### Option 1: Automated Setup (Recommended)
```bash
# Clone repository
git clone https://github.com/yourusername/trustai-platform.git
cd trustai-platform

# Make setup script executable
chmod +x start-platform.sh

# Run complete setup and startup
./start-platform.sh
```

**That's it!** The platform will:
1. Set up backend (Python virtual environment)
2. Set up frontend (Node.js dependencies)
3. Generate sample datasets
4. Start both servers

Access:
- 🌐 Frontend: http://localhost:3000
- 🔌 Backend API: http://localhost:8000
- 📚 API Docs: http://localhost:8000/docs

---

### Option 2: Manual Setup

#### Backend Setup
```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Generate sample data
python data/sample/generate_samples.py

# Start backend
python run.py
```

#### Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Create environment file
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Start frontend
npm run dev
```

---

### Option 3: Docker
```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

---

## 📖 Usage Guide

### 1. Upload Data
- Click "Upload Data"
- Drop CSV file or click to browse
- Maximum 200MB

### 2. Check Data Health
- Automatic 15-point health check
- Get actionable recommendations
- One-click auto-cleaning

### 3. Explore Data
- AI-generated insights
- Ask questions in plain English
- Interactive visualizations

### 4. Build Model
- Select target variable
- Choose model preference
- Automatic training & comparison

### 5. Explain Predictions
- Make predictions with explanations
- SHAP values for each feature
- Natural language reasoning

### 6. Audit Trail
- Complete operation history
- Compliance reports
- Export in multiple formats

---

## 🏗️ Architecture
```
trustai-platform/
├── backend/          # FastAPI Python backend
│   ├── api/         # API routes & services
│   ├── src/         # Core ML modules
│   ├── data/        # Data storage
│   └── outputs/     # Models & reports
│
└── frontend/         # Next.js frontend
    ├── app/         # Pages
    ├── components/  # UI components
    └── lib/         # API client & utils
```

---

## 🧪 Testing
```bash
# Backend tests
cd backend
source venv/bin/activate
pytest tests/ -v

# Frontend tests
cd frontend
npm test
```

---

## 📦 Sample Datasets

Three realistic datasets included:
1. **stock_data.csv** - Stock price prediction
2. **customer_churn.csv** - Customer churn classification
3. **sales_forecast.csv** - Sales forecasting

Generate with:
```bash
cd backend
python data/sample/generate_samples.py
```

---

## 🤝 Contributing

Contributions welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

---

## 📄 License

MIT License - see [LICENSE](LICENSE) file

---

## 🙏 Acknowledgments

- Built for CS50's Introduction to Computer Science
- Inspired by the need for trustworthy AI in enterprise
- Thanks to the open-source ML community

---

## 📞 Support

- 📧 Email: support@trustai.example.com
- 🐛 Issues: [GitHub Issues](https://github.com/yourusername/trustai-platform/issues)
- 💬 Discussions: [GitHub Discussions](https://github.com/yourusername/trustai-platform/discussions)

---

**Made with ❤️ for trustworthy AI**