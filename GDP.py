import streamlit as st
import yfinance as yf
import pandas as pd
import pandas_datareader.wb as wb
import plotly.graph_objects as go
from datetime import datetime

# --- CONFIGURATION & SETUP ---
st.set_page_config(page_title="Global Economic Correlation Tracker", layout="wide")

# Dictionary mapping Country Names to (World Bank ISO Code, List of Yahoo Finance Tickers)
COUNTRY_DATA = {
    "India": {
        "iso": "IND",
        "indices": {
            "Nifty 50": "^NSEI",
            "Sensex": "^BSESN"
        },
        "currency": "INR"
    },
    "United States": {
        "iso": "USA",
        "indices": {
            "Dow Jones Industrial": "^DJI",
            "Nasdaq Composite": "^IXIC",
            "S&P 500": "^GSPC"
        },
        "currency": "USD"
    },
    "China": {
        "iso": "CHN",
        "indices": {
            "SSE Composite": "000001.SS"
        },
        "currency": "CNY"
    },
    "Japan": {
        "iso": "JPN",
        "indices": {
            "Nikkei 225": "^N225"
        },
        "currency": "JPY"
    },
    "Germany": {
        "iso": "DEU",
        "indices": {
            "DAX Performance Index": "^GDAXI"
        },
        "currency": "EUR"
    },
    "United Kingdom": {
        "iso": "GBR",
        "indices": {
            "FTSE 100": "^FTSE"
        },
        "currency": "GBP"
    }
}

# --- HELPER FUNCTIONS ---

@st.cache_data
def fetch_gdp_data(iso_code, start_year, end_year):
    """
    Fetches GDP (Constant LCU or USD) from World Bank via pandas-datareader.
    Indicator 'NY.GDP.MKTP.CD' is GDP in current US$.
    """
    try:
        # Fetch GDP in current US Dollars
        gdp_data = wb.download(indicator='NY.GDP.MKTP.CD', country=[iso_code], start=start_year, end=end_year)
        gdp_data = gdp_data.reset_index()
        gdp_data['year'] = pd.to_numeric(gdp_data['year'])
        gdp_data = gdp_data.rename(columns={'NY.GDP.MKTP.CD': 'GDP'})
        gdp_data = gdp_data.sort_values('year')
        return gdp_data[['year', 'GDP']]
    except Exception as e:
        st.error(f"Error fetching GDP data: {e}")
        return pd.DataFrame()

@st.cache_data
def fetch_stock_data(ticker, start_year, end_year):
    """
    Fetches daily stock data and resamples it to Annual Average to match GDP frequency.
    """
    start_date = f"{start_year}-01-01"
    end_date = f"{end_year}-12-31"
    
    try:
        stock_df = yf.download(ticker, start=start_date, end=end_date, progress=False)
        
        if stock_df.empty:
            return pd.DataFrame()

        # Resample to Annual frequency, taking the mean close price of the year
        # 'YE' is Year End. We use mean to smooth out volatility.
        annual_stock = stock_df['Close'].resample('YE').mean()
        
        # Reset index to make 'Date' a column and extract year
        annual_stock = annual_stock.reset_index()
        annual_stock['year'] = annual_stock['Date'].dt.year
        annual_stock = annual_stock.rename(columns={'Close': 'Stock_Index_Value'})
        
        return annual_stock[['year', 'Stock_Index_Value']]
    except Exception as e:
        st.error(f"Error fetching stock data for {ticker}: {e}")
        return pd.DataFrame()

def generate_interpretation(correlation, country, index_name):
    """
    Generates a text interpretation based on the correlation coefficient.
    """
    if pd.isna(correlation):
        return "Not enough data to calculate correlation."
    
    corr_val = round(correlation, 2)
    
    if corr_val > 0.8:
        strength = "Very Strong Positive"
        meaning = (f"The {index_name} moves almost in lockstep with {country}'s GDP. "
                   "This suggests the stock market is a very strong reflection of the real economy.")
    elif corr_val > 0.5:
        strength = "Moderate Positive"
        meaning = (f"There is a visible link between {country}'s economic growth and the {index_name}, "
                   "though other factors (like global liquidity or sector-specific issues) also play a role.")
    elif corr_val > 0:
        strength = "Weak Positive"
        meaning = (f"The {index_name} has decoupled somewhat from GDP growth. The market may be driven "
                   "more by speculation, tech valuations, or global factors than local manufacturing/output.")
    else:
        strength = "Negative/Inverse"
        meaning = (f"Interestingly, the {index_name} moves inversely to GDP in this period. "
                   "This is rare and usually indicates a crisis period (stagflation) or a massive structural shift.")
                   
    return f"**Correlation Coefficient:** `{corr_val}` ({strength})\n\n{meaning}"

# --- MAIN APP UI ---

st.title("📈 Market vs. Economy: GDP & Stock Correlation")
st.markdown("""
This tool analyzes the relationship between a country's **Gross Domestic Product (GDP)** and its major **Stock Market Indices**.
""")

# Sidebar Controls
st.sidebar.header("Settings")
selected_country = st.sidebar.selectbox("Select Country", list(COUNTRY_DATA.keys()))

country_info = COUNTRY_DATA[selected_country]
available_indices = list(country_info['indices'].keys())
selected_index_name = st.sidebar.selectbox("Select Stock Index", available_indices)
selected_ticker = country_info['indices'][selected_index_name]

# Date Range
current_year = datetime.now().year
start_year = st.sidebar.slider("Start Year", 1990, current_year - 1, 2000)
end_year = current_year - 1 # World Bank data usually lags by 1 year

# --- DATA FETCHING ---
if st.button("Analyze Correlation", type="primary"):
    with st.spinner(f"Fetching data for {selected_country}..."):
        
        # 1. Get GDP
        df_gdp = fetch_gdp_data(country_info['iso'], start_year, end_year)
        
        # 2. Get Stock Data
        df_stock = fetch_stock_data(selected_ticker, start_year, end_year)

        if not df_gdp.empty and not df_stock.empty:
            # 3. Merge Data on Year
            merged_df = pd.merge(df_gdp, df_stock, on='year', how='inner')
            
            if len(merged_df) > 2:
                # 4. Calculate Correlation
                correlation = merged_df['GDP'].corr(merged_df['Stock_Index_Value'])

                # --- DASHBOARD LAYOUT ---
                
                # Top Metrics
                col1, col2, col3 = st.columns(3)
                col1.metric(label="Data Points (Years)", value=len(merged_df))
                col2.metric(label="Correlation", value=f"{correlation:.2f}")
                col3.metric(label="Latest GDP (Billions)", value=f"${merged_df['GDP'].iloc[-1]/1e9:,.2f} B")

                # Charts
                tab1, tab2 = st.tabs(["Compare Trends", "Correlation Scatter"])
                
                with tab1:
                    # Normalize data to start at 100 for easy comparison
                    merged_df['GDP_Normalized'] = (merged_df['GDP'] / merged_df['GDP'].iloc[0]) * 100
                    merged_df['Stock_Normalized'] = (merged_df['Stock_Index_Value'] / merged_df['Stock_Index_Value'].iloc[0]) * 100

                    fig = go.Figure()
                    fig.add_trace(go.Scatter(x=merged_df['year'], y=merged_df['GDP_Normalized'], 
                                             mode='lines+markers', name='GDP Growth (Normalized)',
                                             line=dict(color='green', width=3)))
                    fig.add_trace(go.Scatter(x=merged_df['year'], y=merged_df['Stock_Normalized'], 
                                             mode='lines+markers', name=f'{selected_index_name} Growth (Normalized)',
                                             line=dict(color='blue', width=3)))
                    
                    fig.update_layout(title=f"Normalized Growth Comparison (Base 100 = {merged_df['year'].iloc[0]})",
                                      xaxis_title="Year", yaxis_title="Growth Index")
                    st.plotly_chart(fig, use_container_width=True)
                    st.caption("Note: Both values are normalized to start at 100 to compare relative growth rates.")

                with tab2:
                    fig_scatter = go.Figure()
                    fig_scatter.add_trace(go.Scatter(
                        x=merged_df['GDP'], 
                        y=merged_df['Stock_Index_Value'],
                        mode='markers+text',
                        text=merged_df['year'],
                        textposition="top center",
                        marker=dict(size=10, color='orange')
                    ))
                    fig_scatter.update_layout(
                        title=f"Correlation: GDP vs {selected_index_name}",
                        xaxis_title="GDP (USD)",
                        yaxis_title=f"{selected_index_name} Price"
                    )
                    st.plotly_chart(fig_scatter, use_container_width=True)

                # Interpretation
                st.subheader("💡 Analysis & Interpretation")
                interpretation = generate_interpretation(correlation, selected_country, selected_index_name)
                st.markdown(interpretation)
                
                with st.expander("View Raw Data"):
                    st.dataframe(merged_df)
                    
            else:
                st.warning("Not enough overlapping data points found between GDP and Stock data for this period.")
        else:
            st.error("Could not retrieve data. World Bank or Yahoo Finance API might be temporarily unavailable.")

# Add footer
st.markdown("---")
st.markdown("Data Sources: **Yahoo Finance** (Indices) & **World Bank** (GDP via pandas-datareader)")
