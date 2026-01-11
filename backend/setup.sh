#!/bin/bash

echo "=================================================="
echo "  TrustAI Platform - Installation Script"
echo "=================================================="
echo ""

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Python version: $python_version"

# Create virtual environment
echo ""
echo "Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip, setuptools, and wheel
echo ""
echo "Upgrading pip, setuptools, and wheel..."
pip install --upgrade pip setuptools wheel

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Create necessary directories
echo ""
echo "Creating project directories..."
mkdir -p data/raw
mkdir -p data/processed
mkdir -p data/sample
mkdir -p outputs/features
mkdir -p outputs/models
mkdir -p outputs/reports
mkdir -p outputs/visualizations
mkdir -p outputs/audit_logs

# Generate sample datasets
echo ""
echo "Generating sample datasets..."
python3 data/sample/generate_samples.py

echo ""
echo "=================================================="
echo "  ✅ Installation Complete!"
echo "=================================================="
echo ""
echo "To start the application:"
echo "  1. Activate environment: source venv/bin/activate"
echo "  2. Run: streamlit run web/app.py"
echo ""