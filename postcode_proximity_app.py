"""
Postcode Proximity Finder - Web Interface
A simple web app to find billboard locations within a specified distance of stores

Run with: streamlit run postcode_proximity_app.py
"""

import streamlit as st
import pandas as pd
import requests
import time
from math import radians, sin, cos, sqrt, atan2
from datetime import datetime
import io

# Page config
st.set_page_config(
    page_title="Postcode Proximity Finder",
    page_icon="📍",
    layout="wide"
)

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two points in kilometers"""
    R = 6371  # Earth's radius in kilometers
    
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    distance = R * c
    
    return distance

def geocode_postcode(postcode):
    """Convert UK postcode to coordinates using postcodes.io API"""
    try:
        postcode = str(postcode).strip().upper()
        url = f"https://api.postcodes.io/postcodes/{postcode}"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data['status'] == 200 and data['result']:
                return data['result']['latitude'], data['result']['longitude']
        
        return None, None
    except Exception:
        return None, None

def process_proximity(stores_df, billboards_df, max_distance_km, 
                     store_postcode_col, store_name_col,
                     billboard_postcode_col, billboard_name_col):
    """Process the proximity analysis"""
    
    results = []
    
    # Progress tracking
    total_stores = len(stores_df)
    total_billboards = len(billboards_df)
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # Geocode stores
    status_text.text(f"Geocoding {total_stores} store postcodes...")
    store_coords = []
    failed_stores = []
    
    for i, row in stores_df.iterrows():
        postcode = row[store_postcode_col]
        lat, lon = geocode_postcode(postcode)
        store_coords.append((lat, lon))
        
        if lat is None:
            failed_stores.append(postcode)
        
        progress = (i + 1) / (total_stores + total_billboards) * 0.5
        progress_bar.progress(progress)
        time.sleep(0.2)
    
    # Geocode billboards
    status_text.text(f"Geocoding {total_billboards} billboard postcodes...")
    billboard_coords = []
    failed_billboards = []
    
    for i, row in billboards_df.iterrows():
        postcode = row[billboard_postcode_col]
        lat, lon = geocode_postcode(postcode)
        billboard_coords.append((lat, lon))
        
        if lat is None:
            failed_billboards.append(postcode)
        
        progress = 0.5 + ((i + 1) / total_billboards) * 0.5
        progress_bar.progress(progress)
        time.sleep(0.2)
    
    # Calculate distances
    status_text.text("Calculating distances...")
    
    for store_idx, (store_lat, store_lon) in enumerate(store_coords):
        if store_lat is None:
            continue
        
        store_row = stores_df.iloc[store_idx]
        store_postcode = store_row[store_postcode_col]
        store_name = store_row[store_name_col] if store_name_col else f"Store {store_idx + 1}"
        
        for billboard_idx, (billboard_lat, billboard_lon) in enumerate(billboard_coords):
            if billboard_lat is None:
                continue
            
            billboard_row = billboards_df.iloc[billboard_idx]
            
            distance = haversine_distance(store_lat, store_lon, billboard_lat, billboard_lon)
            
            if distance <= max_distance_km:
                billboard_name = billboard_row[billboard_name_col] if billboard_name_col else f"Billboard {billboard_idx + 1}"
                billboard_postcode = billboard_row[billboard_postcode_col]
                
                results.append({
                    'Store Name': store_name,
                    'Store Postcode': store_postcode,
                    'Billboard Name': billboard_name,
                    'Billboard Postcode': billboard_postcode,
                    'Distance (km)': round(distance, 2)
                })
    
    progress_bar.progress(1.0)
    status_text.text("Complete!")
    
    results_df = pd.DataFrame(results)
    if len(results_df) > 0:
        results_df = results_df.sort_values(['Store Name', 'Distance (km)'])
    
    return results_df, failed_stores, failed_billboards

# Main app
st.title("📍 Postcode Proximity Finder")
st.markdown("Find billboard locations within a specified distance of your stores")

# Instructions
with st.expander("📖 How to Use This Tool"):
    st.markdown("""
    1. **Upload your CSV files** - one for stores, one for billboards
    2. **Select the column names** for postcodes and names (optional)
    3. **Set your distance** (in kilometers)
    4. **Click 'Find Matches'** and wait for processing
    5. **Download your results** as a CSV file
    
    **Your CSV files should have:**
    - A column with UK postcodes (e.g., W1D 1BS, NW1 8AB)
    - Optionally, a column with names/IDs for each location
    """)

# File uploads
col1, col2 = st.columns(2)

with col1:
    st.subheader("🏪 Stores")
    stores_file = st.file_uploader("Upload stores CSV", type=['csv', 'xlsx'], key='stores')
    
with col2:
    st.subheader("🪧 Billboards")
    billboards_file = st.file_uploader("Upload billboards CSV", type=['csv', 'xlsx'], key='billboards')

# Only proceed if both files are uploaded
if stores_file and billboards_file:
    
    # Load data
    try:
        if stores_file.name.endswith('.csv'):
            stores_df = pd.read_csv(stores_file)
        else:
            stores_df = pd.read_excel(stores_file)
        
        if billboards_file.name.endswith('.csv'):
            billboards_df = pd.read_csv(billboards_file)
        else:
            billboards_df = pd.read_excel(billboards_file)
        
        # Clean column names
        stores_df.columns = stores_df.columns.str.strip()
        billboards_df.columns = billboards_df.columns.str.strip()
        
        st.success("✅ Files uploaded successfully!")
        
        # Show data previews
        with st.expander("👀 Preview Stores Data"):
            st.dataframe(stores_df.head())
        
        with st.expander("👀 Preview Billboards Data"):
            st.dataframe(billboards_df.head())
        
        # Column selection
        st.subheader("⚙️ Configuration")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**Store Columns:**")
            store_postcode_col = st.selectbox(
                "Postcode column",
                options=stores_df.columns.tolist(),
                key='store_postcode'
            )
            store_name_col = st.selectbox(
                "Name column (optional)",
                options=['None'] + stores_df.columns.tolist(),
                key='store_name'
            )
            if store_name_col == 'None':
                store_name_col = None
        
        with col2:
            st.markdown("**Billboard Columns:**")
            billboard_postcode_col = st.selectbox(
                "Postcode column",
                options=billboards_df.columns.tolist(),
                key='billboard_postcode'
            )
            billboard_name_col = st.selectbox(
                "Name column (optional)",
                options=['None'] + billboards_df.columns.tolist(),
                key='billboard_name'
            )
            if billboard_name_col == 'None':
                billboard_name_col = None
        
        # Distance setting
        max_distance = st.slider(
            "Maximum distance (km)",
            min_value=0.1,
            max_value=10.0,
            value=1.0,
            step=0.1,
            help="Billboards within this distance of stores will be included"
        )
        
        # Process button
        if st.button("🔍 Find Matches", type="primary", use_container_width=True):
            
            with st.spinner("Processing..."):
                results_df, failed_stores, failed_billboards = process_proximity(
                    stores_df, billboards_df, max_distance,
                    store_postcode_col, store_name_col,
                    billboard_postcode_col, billboard_name_col
                )
            
            # Display results
            st.subheader("📊 Results")
            
            if len(results_df) > 0:
                # Summary metrics
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Total Matches", len(results_df))
                with col2:
                    st.metric("Stores with Matches", results_df['Store Name'].nunique())
                with col3:
                    st.metric("Unique Billboards", results_df['Billboard Name'].nunique())
                
                # Show results table
                st.dataframe(results_df, use_container_width=True)
                
                # Download button
                csv = results_df.to_csv(index=False)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                
                st.download_button(
                    label="📥 Download Results CSV",
                    data=csv,
                    file_name=f"proximity_results_{timestamp}.csv",
                    mime="text/csv",
                    type="primary",
                    use_container_width=True
                )
                
            else:
                st.warning("⚠️ No billboards found within the specified distance")
            
            # Show any failed geocoding
            if failed_stores or failed_billboards:
                with st.expander("⚠️ Geocoding Warnings"):
                    if failed_stores:
                        st.warning(f"Could not geocode {len(failed_stores)} store postcode(s):")
                        st.write(failed_stores)
                    if failed_billboards:
                        st.warning(f"Could not geocode {len(failed_billboards)} billboard postcode(s):")
                        st.write(failed_billboards)
    
    except Exception as e:
        st.error(f"❌ Error loading files: {str(e)}")
        st.info("Please check that your files are properly formatted CSV or Excel files")

else:
    st.info("👆 Please upload both stores and billboards files to begin")

# Footer
st.markdown("---")
st.markdown("💡 **Tip:** Make sure your postcodes are in UK format (e.g., W1D 1BS, NW1 8AB)")
