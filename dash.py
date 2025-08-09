import streamlit as st
import pandas as pd
import json
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np

# Set page config
st.set_page_config(
    page_title="Video Analysis Comparison Dashboard",
    page_icon="📊",
    layout="wide"
)

@st.cache_data
def load_and_process_data(file_path):
    """Load CSV and process the data for comparison"""
    try:
        df = pd.read_csv(file_path)
        
        # Remove empty rows
        df = df.dropna(subset=['video_id'])
        
        # Parse JSON fields
        def safe_json_parse(json_str):
            try:
                return json.loads(json_str) if pd.notna(json_str) else {}
            except:
                return {}
        
        df['structured_analysis_parsed'] = df['structured_analysis'].apply(safe_json_parse)
        df['video_metadata_parsed'] = df['video_metadata'].apply(safe_json_parse)
        
        # Extract caption from video_metadata for matching
        df['caption'] = df['video_metadata_parsed'].apply(lambda x: x.get('caption', ''))
        
        return df
    except Exception as e:
        st.error(f"Error loading data: {str(e)}")
        return None

def match_videos(df):
    """Match videos between old and new prompts"""
    old_videos = df[df['prompt'] == 'old'].copy()
    new_videos = df[df['prompt'] == 'new'].copy()
    
    matched_pairs = []
    
    for _, old_row in old_videos.iterrows():
        # First try to match by video_id
        new_match = new_videos[new_videos['video_id'] == old_row['video_id']]
        
        if not new_match.empty:
            matched_pairs.append({
                'video_id': old_row['video_id'],
                'caption': old_row['caption'][:50] + '...' if len(old_row['caption']) > 50 else old_row['caption'],
                'old_analysis': old_row['structured_analysis_parsed'],
                'new_analysis': new_match.iloc[0]['structured_analysis_parsed']
            })
    
    return matched_pairs

def extract_nested_values(analysis_dict, path):
    """Extract nested values from analysis dictionary"""
    try:
        current = analysis_dict
        for key in path.split('.'):
            current = current[key]
        return current
    except:
        return None

def create_comparison_chart(matched_pairs, category, metric_paths):
    """Create comparison charts for specific metrics"""
    
    fig = make_subplots(
        rows=len(metric_paths), 
        cols=1,
        subplot_titles=[path.split('.')[-1].replace('_', ' ').title() for path in metric_paths],
        vertical_spacing=0.1
    )
    
    for i, path in enumerate(metric_paths, 1):
        old_values = []
        new_values = []
        video_names = []
        
        for pair in matched_pairs:
            old_val = extract_nested_values(pair['old_analysis'], path)
            new_val = extract_nested_values(pair['new_analysis'], path)
            
            if old_val is not None and new_val is not None:
                # Handle different data types
                if isinstance(old_val, (int, float)) and isinstance(new_val, (int, float)):
                    old_values.append(old_val)
                    new_values.append(new_val)
                    video_names.append(pair['caption'])
                elif isinstance(old_val, str) and isinstance(new_val, str):
                    # For categorical data, we'll show changes
                    old_values.append(old_val)
                    new_values.append(new_val)
                    video_names.append(pair['caption'])
        
        if old_values and new_values:
            if all(isinstance(v, (int, float)) for v in old_values + new_values):
                # Numerical comparison
                fig.add_trace(
                    go.Scatter(x=video_names, y=old_values, name=f'Old - {path.split(".")[-1]}', 
                              mode='markers+lines', marker_color='red', opacity=0.7),
                    row=i, col=1
                )
                fig.add_trace(
                    go.Scatter(x=video_names, y=new_values, name=f'New - {path.split(".")[-1]}', 
                              mode='markers+lines', marker_color='blue', opacity=0.7),
                    row=i, col=1
                )
            else:
                # Categorical comparison - show as text
                changes = [f"{old} → {new}" if old != new else "No change" 
                          for old, new in zip(old_values, new_values)]
                
                fig.add_trace(
                    go.Scatter(x=video_names, y=[1]*len(video_names), 
                              text=changes, mode='markers+text', 
                              textposition="middle center", name=f'Changes - {path.split(".")[-1]}'),
                    row=i, col=1
                )
    
    fig.update_layout(height=200*len(metric_paths), title_text=f"{category} Comparison")
    return fig

def create_summary_stats(matched_pairs):
    """Create summary statistics of changes"""
    categories = [
        'text_analysis', 'audio_analysis', 'visual_analysis', 
        'pattern_insights', 'content_structure', 'engagement_pattern'
    ]
    
    summary_data = []
    
    for category in categories:
        changes_count = 0
        total_metrics = 0
        
        for pair in matched_pairs:
            old_cat = pair['old_analysis'].get(category, {})
            new_cat = pair['new_analysis'].get(category, {})
            
            for key in set(list(old_cat.keys()) + list(new_cat.keys())):
                total_metrics += 1
                old_val = old_cat.get(key)
                new_val = new_cat.get(key)
                
                if old_val != new_val:
                    changes_count += 1
        
        if total_metrics > 0:
            change_percentage = (changes_count / total_metrics) * 100
            summary_data.append({
                'Category': category.replace('_', ' ').title(),
                'Total Metrics': total_metrics,
                'Changed Metrics': changes_count,
                'Change Percentage': round(change_percentage, 1)
            })
    
    return pd.DataFrame(summary_data)

# Main Streamlit App
def main():
    st.title("📊 Video Analysis Comparison Dashboard")
    st.markdown("Compare analysis results between old and new prompts")
    
    # File upload
    uploaded_file = st.file_uploader("Upload your CSV file", type=['csv'])
    
    if uploaded_file is not None:
        # Load data
        df = load_and_process_data(uploaded_file)
        
        if df is not None:
            st.success(f"Loaded {len(df)} records")
            
            # Show data overview
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Old Prompt Videos", len(df[df['prompt'] == 'old']))
            with col2:
                st.metric("New Prompt Videos", len(df[df['prompt'] == 'new']))
            
            # Match videos
            matched_pairs = match_videos(df)
            st.info(f"Found {len(matched_pairs)} matched video pairs")
            
            if matched_pairs:
                # Create tabs for different analysis categories
                tabs = st.tabs([
                    "📋 Summary", "📝 Text Analysis", "🎵 Audio Analysis", 
                    "👁️ Visual Analysis", "🎯 Pattern Insights", "📊 Engagement"
                ])
                
                with tabs[0]:  # Summary
                    st.subheader("📋 Analysis Changes Summary")
                    summary_df = create_summary_stats(matched_pairs)
                    
                    if not summary_df.empty:
                        # Display summary table
                        st.dataframe(summary_df, use_container_width=True)
                        
                        # Create summary chart
                        fig = px.bar(summary_df, x='Category', y='Change Percentage',
                                   title='Percentage of Changed Metrics by Category',
                                   color='Change Percentage',
                                   color_continuous_scale='RdYlBu_r')
                        st.plotly_chart(fig, use_container_width=True)
                
                with tabs[1]:  # Text Analysis
                    st.subheader("📝 Text Analysis Comparison")
                    text_metrics = [
                        'text_analysis.hook_type',
                        'text_analysis.text_size',
                        'text_analysis.text_amount',
                        'text_analysis.caption_strategy'
                    ]
                    
                    # Show detailed comparison table
                    text_comparison = []
                    for pair in matched_pairs:
                        row = {'Video': pair['caption'][:30] + '...'}
                        for metric in text_metrics:
                            old_val = extract_nested_values(pair['old_analysis'], metric)
                            new_val = extract_nested_values(pair['new_analysis'], metric)
                            row[f"{metric.split('.')[-1]}_old"] = old_val
                            row[f"{metric.split('.')[-1]}_new"] = new_val
                            row[f"{metric.split('.')[-1]}_changed"] = "✅" if old_val != new_val else "❌"
                        text_comparison.append(row)
                    
                    st.dataframe(pd.DataFrame(text_comparison), use_container_width=True)
                
                with tabs[2]:  # Audio Analysis
                    st.subheader("🎵 Audio Analysis Comparison")
                    audio_metrics = [
                        'audio_analysis.audio_tone',
                        'audio_analysis.speech_pacing',
                        'audio_analysis.music_presence'
                    ]
                    
                    audio_comparison = []
                    for pair in matched_pairs:
                        row = {'Video': pair['caption'][:30] + '...'}
                        for metric in audio_metrics:
                            old_val = extract_nested_values(pair['old_analysis'], metric)
                            new_val = extract_nested_values(pair['new_analysis'], metric)
                            row[f"{metric.split('.')[-1]}_old"] = old_val
                            row[f"{metric.split('.')[-1]}_new"] = new_val
                            row[f"{metric.split('.')[-1]}_changed"] = "✅" if old_val != new_val else "❌"
                        audio_comparison.append(row)
                    
                    st.dataframe(pd.DataFrame(audio_comparison), use_container_width=True)
                
                with tabs[3]:  # Visual Analysis
                    st.subheader("👁️ Visual Analysis Comparison")
                    visual_metrics = [
                        'visual_analysis.color_scheme',
                        'visual_analysis.visual_pacing',
                        'visual_analysis.camera_movement',
                        'visual_analysis.lighting_quality'
                    ]
                    
                    visual_comparison = []
                    for pair in matched_pairs:
                        row = {'Video': pair['caption'][:30] + '...'}
                        for metric in visual_metrics:
                            old_val = extract_nested_values(pair['old_analysis'], metric)
                            new_val = extract_nested_values(pair['new_analysis'], metric)
                            row[f"{metric.split('.')[-1]}_old"] = old_val
                            row[f"{metric.split('.')[-1]}_new"] = new_val
                            row[f"{metric.split('.')[-1]}_changed"] = "✅" if old_val != new_val else "❌"
                        visual_comparison.append(row)
                    
                    st.dataframe(pd.DataFrame(visual_comparison), use_container_width=True)
                
                with tabs[4]:  # Pattern Insights
                    st.subheader("🎯 Pattern Insights Comparison")
                    
                    # Compare winning elements and risk factors
                    for pair in matched_pairs:
                        st.write(f"**{pair['caption'][:50]}...**")
                        
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.write("**Winning Elements:**")
                            old_winning = pair['old_analysis'].get('pattern_insights', {}).get('winning_elements', [])
                            new_winning = pair['new_analysis'].get('pattern_insights', {}).get('winning_elements', [])
                            
                            st.write("Old:", old_winning)
                            st.write("New:", new_winning)
                        
                        with col2:
                            st.write("**Risk Factors:**")
                            old_risks = pair['old_analysis'].get('pattern_insights', {}).get('risk_factors', [])
                            new_risks = pair['new_analysis'].get('pattern_insights', {}).get('risk_factors', [])
                            
                            st.write("Old:", old_risks)
                            st.write("New:", new_risks)
                        
                        st.divider()
                
                with tabs[5]:  # Engagement
                    st.subheader("📊 Engagement Pattern Comparison")
                    
                    engagement_data = []
                    for pair in matched_pairs:
                        old_eng = pair['old_analysis'].get('engagement_pattern', {})
                        new_eng = pair['new_analysis'].get('engagement_pattern', {})
                        
                        engagement_data.append({
                            'Video': pair['caption'][:30] + '...',
                            'Performance Tier (Old)': old_eng.get('performance_tier', 'N/A'),
                            'Performance Tier (New)': new_eng.get('performance_tier', 'N/A'),
                            'Engagement Rate (Old)': old_eng.get('engagement_rate', 0),
                            'Engagement Rate (New)': new_eng.get('engagement_rate', 0),
                        })
                    
                    engagement_df = pd.DataFrame(engagement_data)
                    st.dataframe(engagement_df, use_container_width=True)
                    
                    # Show performance tier changes
                    tier_changes = []
                    for row in engagement_data:
                        if row['Performance Tier (Old)'] != row['Performance Tier (New)']:
                            tier_changes.append({
                                'Video': row['Video'],
                                'Change': f"{row['Performance Tier (Old)']} → {row['Performance Tier (New)']}"
                            })
                    
                    if tier_changes:
                        st.write("**Performance Tier Changes:**")
                        st.dataframe(pd.DataFrame(tier_changes), use_container_width=True)
            
            else:
                st.warning("No matched video pairs found. Make sure you have videos with the same video_id in both 'old' and 'new' prompt categories.")
    
    else:
        st.info("Please upload a CSV file to get started.")
        st.markdown("""
        ### Expected CSV format:
        - `video_id`: Unique identifier for videos
        - `prompt`: 'old' or 'new' to indicate which prompt was used
        - `structured_analysis`: JSON string with analysis results
        - `video_metadata`: JSON string with video metadata including caption
        """)

if __name__ == "__main__":
    main()