"""
Generate realistic sample datasets for TrustAI Platform
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os


def generate_stock_data(n_days=500):
    """Generate synthetic stock market data"""
    
    print("Generating stock market dataset...")
    
    np.random.seed(42)
    
    # Date range
    start_date = datetime(2023, 1, 1)
    dates = [start_date + timedelta(days=i) for i in range(n_days)]
    
    # Stock price with realistic patterns
    # Base trend
    trend = np.linspace(100, 180, n_days)
    
    # Monthly seasonality
    seasonality_monthly = 15 * np.sin(2 * np.pi * np.arange(n_days) / 30)
    
    # Weekly pattern (stronger on Fridays)
    day_of_week = np.array([d.weekday() for d in dates])
    weekly_effect = np.where(day_of_week == 4, 5, 0)  # Friday boost
    
    # Random walk component
    random_walk = np.cumsum(np.random.normal(0, 2, n_days))
    
    # Combine all
    price = trend + seasonality_monthly + weekly_effect + random_walk
    price = np.maximum(price, 50)  # Ensure positive prices
    
    # Volume (inversely correlated with price changes)
    price_changes = np.abs(np.diff(price, prepend=price[0]))
    volume_base = 2000000
    volume = volume_base + (price_changes * 100000) + np.random.normal(0, 500000, n_days)
    volume = np.maximum(volume, 1000000).astype(int)
    
    # Technical indicators
    # Moving averages
    ma_7 = pd.Series(price).rolling(7).mean().fillna(price)
    ma_30 = pd.Series(price).rolling(30).mean().fillna(price)
    
    # RSI (simplified)
    gains = np.where(price_changes > 0, price_changes, 0)
    losses = np.where(price_changes < 0, -price_changes, 0)
    avg_gain = pd.Series(gains).rolling(14).mean().fillna(0)
    avg_loss = pd.Series(losses).rolling(14).mean().fillna(1)
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    # Volatility
    volatility = pd.Series(price).rolling(20).std().fillna(1)
    
    # Target: next day price
    next_day_price = np.roll(price, -1)
    
    # Introduce some missing values (realistic)
    missing_indices = np.random.choice(n_days, size=int(n_days * 0.02), replace=False)
    volume_with_missing = volume.copy().astype(float)
    volume_with_missing[missing_indices] = np.nan
    
    # Introduce some outliers
    outlier_indices = np.random.choice(n_days, size=int(n_days * 0.01), replace=False)
    price_with_outliers = price.copy()
    price_with_outliers[outlier_indices] *= np.random.uniform(1.5, 2.0, len(outlier_indices))
    
    df = pd.DataFrame({
        'date': dates,
        'open': price * np.random.uniform(0.98, 1.0, n_days),
        'high': price * np.random.uniform(1.0, 1.05, n_days),
        'low': price * np.random.uniform(0.95, 1.0, n_days),
        'close': price_with_outliers,
        'volume': volume_with_missing,
        'ma_7': ma_7,
        'ma_30': ma_30,
        'rsi': rsi,
        'volatility': volatility,
        'day_of_week': day_of_week,
        'next_day_price': next_day_price
    })
    
    # Remove last row (no target)
    df = df[:-1]
    
    # Add some duplicates
    duplicate_rows = df.sample(n=10, random_state=42)
    df = pd.concat([df, duplicate_rows], ignore_index=True)
    
    # Save
    os.makedirs('data/sample', exist_ok=True)
    df.to_csv('data/sample/stock_data.csv', index=False)
    
    print(f"✓ Stock data saved: {len(df)} rows, {len(df.columns)} columns")
    print(f"  - Missing values: {df.isnull().sum().sum()}")
    print(f"  - Duplicates: {df.duplicated().sum()}")
    
    return df


def generate_customer_churn_data(n_customers=5000):
    """Generate customer churn prediction dataset"""
    
    print("\nGenerating customer churn dataset...")
    
    np.random.seed(42)
    
    # Customer IDs
    customer_ids = [f"CUST_{i:05d}" for i in range(n_customers)]
    
    # Demographics
    age = np.random.normal(45, 15, n_customers).clip(18, 80).astype(int)
    gender = np.random.choice(['M', 'F', 'Other'], n_customers, p=[0.48, 0.48, 0.04])
    
    # Account info
    tenure_months = np.random.exponential(24, n_customers).clip(1, 72).astype(int)
    monthly_charges = np.random.normal(70, 30, n_customers).clip(20, 150)
    total_charges = monthly_charges * tenure_months * np.random.uniform(0.9, 1.1, n_customers)
    
    # Service usage
    num_products = np.random.choice([1, 2, 3, 4], n_customers, p=[0.4, 0.3, 0.2, 0.1])
    has_internet = np.random.choice([0, 1], n_customers, p=[0.3, 0.7])
    has_phone = np.random.choice([0, 1], n_customers, p=[0.2, 0.8])
    
    # Customer service
    num_support_calls = np.random.poisson(2, n_customers)
    num_complaints = np.random.poisson(0.5, n_customers)
    satisfaction_score = np.random.normal(7, 2, n_customers).clip(1, 10)
    
    # Engagement
    days_since_last_login = np.random.exponential(7, n_customers).clip(0, 90).astype(int)
    avg_session_minutes = np.random.gamma(2, 15, n_customers).clip(1, 120)
    
    # Target: Churn (affected by multiple factors)
    churn_prob = (
        0.1 +  # Base rate
        0.15 * (satisfaction_score < 5) +  # Low satisfaction
        0.10 * (num_complaints > 2) +  # Many complaints
        0.08 * (days_since_last_login > 30) +  # Inactive
        0.05 * (tenure_months < 6) +  # New customers
        -0.05 * (num_products > 2)  # Multiple products reduce churn
    )
    
    churn_prob = np.clip(churn_prob, 0, 1)
    churn = (np.random.random(n_customers) < churn_prob).astype(int)
    
    # Introduce class imbalance (realistic)
    # Keep only some churned customers to create 20% churn rate
    churn_indices = np.where(churn == 1)[0]
    keep_churn = np.random.choice(churn_indices, size=int(n_customers * 0.2), replace=False)
    churn_mask = np.isin(np.arange(n_customers), keep_churn)
    churn = np.where(churn_mask | (churn == 0), churn, 0)
    
    df = pd.DataFrame({
        'customer_id': customer_ids,
        'age': age,
        'gender': gender,
        'tenure_months': tenure_months,
        'monthly_charges': monthly_charges,
        'total_charges': total_charges,
        'num_products': num_products,
        'has_internet': has_internet,
        'has_phone': has_phone,
        'num_support_calls': num_support_calls,
        'num_complaints': num_complaints,
        'satisfaction_score': satisfaction_score,
        'days_since_last_login': days_since_last_login,
        'avg_session_minutes': avg_session_minutes,
        'churn': churn
    })
    
    # Introduce missing values
    missing_cols = ['satisfaction_score', 'avg_session_minutes']
    for col in missing_cols:
        missing_mask = np.random.random(n_customers) < 0.05
        df.loc[missing_mask, col] = np.nan
    
    # Save
    df.to_csv('data/sample/customer_churn.csv', index=False)
    
    print(f"✓ Customer churn data saved: {len(df)} rows, {len(df.columns)} columns")
    print(f"  - Churn rate: {churn.mean():.1%}")
    print(f"  - Missing values: {df.isnull().sum().sum()}")
    
    return df


def generate_sales_forecast_data(n_days=730):
    """Generate sales forecasting dataset"""
    
    print("\nGenerating sales forecast dataset...")
    
    np.random.seed(42)
    
    # Date range (2 years)
    start_date = datetime(2022, 1, 1)
    dates = [start_date + timedelta(days=i) for i in range(n_days)]
    
    # Extract time features
    day_of_week = np.array([d.weekday() for d in dates])
    month = np.array([d.month for d in dates])
    is_weekend = (day_of_week >= 5).astype(int)
    
    # Seasonal patterns
    # Yearly trend (growing business)
    yearly_trend = np.linspace(1000, 1500, n_days)
    
    # Monthly seasonality (peak in Dec, low in Feb)
    monthly_pattern = 200 * np.sin(2 * np.pi * (month - 3) / 12)
    
    # Weekly pattern (higher on weekends)
    weekly_pattern = np.where(is_weekend, 300, 0)
    
    # Holiday effects
    holidays = []
    for year in [2022, 2023]:
        holidays.extend([
            datetime(year, 1, 1),  # New Year
            datetime(year, 7, 4),  # Independence Day
            datetime(year, 11, 24),  # Thanksgiving
            datetime(year, 12, 25),  # Christmas
        ])
    
    holiday_effect = np.array([500 if d in holidays else 0 for d in dates])
    
    # Marketing campaigns (random events)
    campaign_days = np.random.choice(n_days, size=50, replace=False)
    campaign_effect = np.zeros(n_days)
    campaign_effect[campaign_days] = np.random.uniform(200, 500, len(campaign_days))
    
    # Weather effect (temperature)
    temperature = 60 + 20 * np.sin(2 * np.pi * (np.arange(n_days) % 365) / 365) + np.random.normal(0, 5, n_days)
    temp_effect = np.where(temperature > 75, 100, np.where(temperature < 40, -50, 0))
    
    # Combine all effects
    base_sales = (
        yearly_trend +
        monthly_pattern +
        weekly_pattern +
        holiday_effect +
        campaign_effect +
        temp_effect +
        np.random.normal(0, 50, n_days)  # Random noise
    )
    
    sales = np.maximum(base_sales, 500)  # Minimum sales floor
    
    # Store traffic (correlated with sales)
    store_traffic = (sales / 5 + np.random.normal(0, 20, n_days)).clip(100, 500).astype(int)
    
    # Inventory level (affects sales)
    inventory = 1000 + np.random.normal(0, 200, n_days)
    out_of_stock_days = inventory < 800
    sales[out_of_stock_days] *= 0.7  # Reduce sales when low inventory
    
    # Competitor pricing
    competitor_price = 50 + np.random.normal(0, 5, n_days)
    own_price = 48 + np.random.normal(0, 3, n_days)
    
    # Target: next week sales
    next_week_sales = np.roll(sales, -7)
    
    df = pd.DataFrame({
        'date': dates,
        'sales': sales,
        'store_traffic': store_traffic,
        'temperature': temperature,
        'inventory_level': inventory,
        'competitor_price': competitor_price,
        'own_price': own_price,
        'is_weekend': is_weekend,
        'is_holiday': (holiday_effect > 0).astype(int),
        'has_campaign': (campaign_effect > 0).astype(int),
        'day_of_week': day_of_week,
        'month': month,
        'next_week_sales': next_week_sales
    })
    
    # Remove last 7 days (no target)
    df = df[:-7]
    
    # Introduce some data quality issues
    # Missing values (realistic - data collection failures)
    missing_dates = np.random.choice(len(df), size=int(len(df) * 0.03), replace=False)
    df.loc[missing_dates, 'store_traffic'] = np.nan
    
    # Outliers (data entry errors)
    outlier_dates = np.random.choice(len(df), size=int(len(df) * 0.01), replace=False)
    df.loc[outlier_dates, 'sales'] *= 3
    
    # Save
    df.to_csv('data/sample/sales_forecast.csv', index=False)
    
    print(f"✓ Sales forecast data saved: {len(df)} rows, {len(df.columns)} columns")
    print(f"  - Average daily sales: ${df['sales'].mean():.2f}")
    print(f"  - Missing values: {df.isnull().sum().sum()}")
    
    return df


def main():
    """Generate all sample datasets"""
    
    print("=" * 60)
    print("TrustAI Platform - Sample Data Generator")
    print("=" * 60)
    print()
    # Generate datasets
    stock_df = generate_stock_data()
    churn_df = generate_customer_churn_data()
    sales_df = generate_sales_forecast_data()

    print()
    print("=" * 60)
    print("  ✅ All sample datasets generated successfully!")
    print("=" * 60)
    print()
    print("Datasets created:")
    print("  1. data/sample/stock_data.csv - Stock market prediction")
    print("  2. data/sample/customer_churn.csv - Customer churn prediction")
    print("  3. data/sample/sales_forecast.csv - Sales forecasting")
    print()
    print("You can now upload these files in the TrustAI Platform.")
    print()
    
if __name__ == "main":
    main()