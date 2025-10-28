import streamlit as st
import requests
import pandas as pd
import plotly.express as px
from datetime import datetime

# Configuration
CENSUS_API_KEY = "76295326fce772a658b18e16b6cc203f0b6c7ec7"
ARIZONA_STATE_CODE = "04"

# Economic indicator variables from ACS
ECONOMIC_INDICATORS = {
    "Median Household Income": "B19013_001E",
    "Per Capita Income": "B19301_001E",
    "Poverty Rate (%)": "DP03_0119PE",
    "Unemployment Rate (%)": "DP03_0005PE",
    "Total Population": "B01003_001E",
    "Median Home Value": "B25077_001E",
    "Labor Force Participation Rate (%)": "DP03_0002PE",
    "Bachelor's Degree or Higher (%)": "DP02_0065PE"
}

def fetch_acs_data(year, variables, dataset="acs1"):
    """
    Fetch data from Census ACS API
    """
    # Determine which profile to use based on variables
    if any(var.startswith("DP") for var in variables.values()):
        endpoint = f"https://api.census.gov/data/{year}/acs/{dataset}/profile"
    else:
        endpoint = f"https://api.census.gov/data/{year}/acs/{dataset}"
    
    # Build variable list
    var_list = ",".join(["NAME"] + list(variables.values()))
    
    # Build query
    params = {
        "get": var_list,
        "for": f"state:{ARIZONA_STATE_CODE}",
        "key": CENSUS_API_KEY
    }
    
    try:
        response = requests.get(endpoint, params=params, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        # Convert to DataFrame
        df = pd.DataFrame(data[1:], columns=data[0])
        df['year'] = year
        
        return df
    
    except requests.exceptions.RequestException as e:
        st.error(f"Error fetching data for {year}: {str(e)}")
        return None

def process_data(df_list, selected_indicators):
    """
    Process and combine data from multiple years
    """
    if not df_list:
        return None
    
    # Combine all years
    combined_df = pd.concat(df_list, ignore_index=True)
    
    # Rename columns to friendly names
    rename_dict = {v: k for k, v in ECONOMIC_INDICATORS.items() if k in selected_indicators}
    combined_df = combined_df.rename(columns=rename_dict)
    
    # Convert year to int and indicator values to float
    combined_df['year'] = combined_df['year'].astype(int)
    
    for indicator in selected_indicators:
        if indicator in combined_df.columns:
            combined_df[indicator] = pd.to_numeric(combined_df[indicator], errors='coerce')
    
    # Sort by year
    combined_df = combined_df.sort_values('year')
    
    return combined_df

# Streamlit App
st.set_page_config(
    page_title="Arizona Economic Indicators",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Arizona Economic Indicators Dashboard")
st.markdown("**Data Source:** U.S. Census Bureau American Community Survey (ACS)")

# Sidebar configuration
st.sidebar.header("Configuration")

# Year selection
years = st.sidebar.multiselect(
    "Select Years",
    options=[2020, 2021, 2022, 2023, 2024],
    default=[2020, 2021, 2022, 2023]
)

# Indicator selection
selected_indicators = st.sidebar.multiselect(
    "Select Economic Indicators",
    options=list(ECONOMIC_INDICATORS.keys()),
    default=["Median Household Income", "Unemployment Rate (%)", "Poverty Rate (%)"]
)

# Dataset type
dataset_type = st.sidebar.radio(
    "Dataset Type",
    options=["acs1", "acs5"],
    format_func=lambda x: "1-Year Estimates" if x == "acs1" else "5-Year Estimates",
    help="1-Year: Most current but less reliable for small areas. 5-Year: More reliable but less current."
)

# Fetch data button
if st.sidebar.button("Fetch Data", type="primary"):
    if not years:
        st.warning("Please select at least one year.")
    elif not selected_indicators:
        st.warning("Please select at least one economic indicator.")
    else:
        with st.spinner("Fetching data from Census API..."):
            # Build variables dictionary for selected indicators
            selected_vars = {k: v for k, v in ECONOMIC_INDICATORS.items() if k in selected_indicators}
            
            # Fetch data for each year
            df_list = []
            progress_bar = st.progress(0)
            
            for idx, year in enumerate(years):
                st.info(f"Fetching data for {year}...")
                df = fetch_acs_data(year, selected_vars, dataset_type)
                
                if df is not None:
                    df_list.append(df)
                
                progress_bar.progress((idx + 1) / len(years))
            
            if df_list:
                # Process data
                processed_df = process_data(df_list, selected_indicators)
                
                # Store in session state
                st.session_state['data'] = processed_df
                st.session_state['indicators'] = selected_indicators
                
                st.success(f"✅ Successfully fetched data for {len(df_list)} year(s)!")

# Display data if available
if 'data' in st.session_state and st.session_state['data'] is not None:
    df = st.session_state['data']
    indicators = st.session_state['indicators']
    
    # Summary statistics
    st.header("Summary Statistics")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric(
            "Years Analyzed",
            len(df['year'].unique())
        )
    
    with col2:
        st.metric(
            "Indicators Tracked",
            len(indicators)
        )
    
    with col3:
        latest_year = df['year'].max()
        st.metric(
            "Latest Year",
            int(latest_year)
        )
    
    # Data table
    st.header("Data Table")
    
    # Prepare display dataframe
    display_cols = ['year', 'NAME'] + indicators
    display_df = df[display_cols].copy()
    
    # Format numbers
    for col in indicators:
        if "Rate" in col or "%" in col:
            display_df[col] = display_df[col].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A")
        elif "Income" in col or "Value" in col:
            display_df[col] = display_df[col].apply(lambda x: f"${x:,.0f}" if pd.notna(x) else "N/A")
        else:
            display_df[col] = display_df[col].apply(lambda x: f"{x:,.0f}" if pd.notna(x) else "N/A")
    
    st.dataframe(display_df, use_container_width=True)
    
    # Download button
    csv = df.to_csv(index=False)
    st.download_button(
        label="📥 Download Data as CSV",
        data=csv,
        file_name=f"arizona_economic_indicators_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv"
    )
    
    # Visualizations
    st.header("Visualizations")
    
    # Create tabs for different visualizations
    tab1, tab2 = st.tabs(["📈 Trend Analysis", "📊 Year-over-Year Comparison"])
    
    with tab1:
        for indicator in indicators:
            if indicator in df.columns:
                fig = px.line(
                    df,
                    x='year',
                    y=indicator,
                    title=f"{indicator} Trend (Arizona)",
                    markers=True,
                    labels={'year': 'Year', indicator: indicator}
                )
                
                fig.update_layout(
                    hovermode='x unified',
                    xaxis=dict(dtick=1),
                    template='plotly_white'
                )
                
                st.plotly_chart(fig, use_container_width=True)
    
    with tab2:
        if len(indicators) > 1:
            # Create normalized comparison (percentage change from first year)
            st.subheader("Indexed Comparison (Base Year = 100)")
            
            indexed_df = df.copy()
            for indicator in indicators:
                if indicator in indexed_df.columns:
                    base_value = indexed_df[indexed_df['year'] == indexed_df['year'].min()][indicator].iloc[0]
                    if pd.notna(base_value) and base_value != 0:
                        indexed_df[f"{indicator}_indexed"] = (indexed_df[indicator] / base_value) * 100
            
            # Plot indexed values
            indexed_cols = [col for col in indexed_df.columns if col.endswith('_indexed')]
            
            if indexed_cols:
                melted_df = indexed_df.melt(
                    id_vars=['year'],
                    value_vars=indexed_cols,
                    var_name='Indicator',
                    value_name='Index Value'
                )
                
                melted_df['Indicator'] = melted_df['Indicator'].str.replace('_indexed', '')
                
                fig = px.line(
                    melted_df,
                    x='year',
                    y='Index Value',
                    color='Indicator',
                    title="Multi-Indicator Comparison (Indexed to Base Year)",
                    markers=True
                )
                
                fig.update_layout(
                    hovermode='x unified',
                    xaxis=dict(dtick=1),
                    template='plotly_white',
                    yaxis_title="Index (Base Year = 100)"
                )
                
                st.plotly_chart(fig, use_container_width=True)

else:
    # Initial instructions
    st.info("👈 Use the sidebar to configure your data request and click 'Fetch Data' to begin.")
    
    st.markdown("""
    ### About This Dashboard
    
    This application retrieves economic indicator data for Arizona from the U.S. Census Bureau's 
    American Community Survey (ACS) API.
    
    **Available Indicators:**
    - Median Household Income
    - Per Capita Income  
    - Poverty Rate
    - Unemployment Rate
    - Total Population
    - Median Home Value
    - Labor Force Participation Rate
    - Educational Attainment (Bachelor's Degree or Higher)
    
    **Data Sources:**
    - **1-Year Estimates:** Most current data, updated annually
    - **5-Year Estimates:** More statistically reliable, represents 5-year averages
    
    **Note:** Not all indicators may be available for all years. The app will fetch available data.
    """)

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <p>Data provided by U.S. Census Bureau | Built with Streamlit | Census API Key Active</p>
</div>
""", unsafe_allow_html=True)
