
import streamlit as st


def apply_styles():
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F3F2EF;
            color: #263746;
        }

        [data-testid="stHeader"] {
            background-color: transparent;
        }

        [data-testid="stSidebar"] {
            background-color: #123B5D;
            border-right: 1px solid #0D304D;
        }

        [data-testid="stSidebar"] * {
            color: #FFFFFF;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
            color: #DCEAF5;
            font-size: 13px;
            letter-spacing: 1px;
        }

        [data-testid="stSidebar"] div.stButton > button {
            width: 100%;
            text-align: left;
            background-color: transparent;
            color: #E6EEF5;
            border: 1px solid transparent;
            border-radius: 7px;
            min-height: 38px;
            font-size: 13px;
            font-weight: 550;
        }

        [data-testid="stSidebar"] div.stButton > button:hover {
            background-color: #204F73;
            border-color: #477493;
            color: #FFFFFF;
        }

        [data-testid="stSidebar"] div.stButton > button[kind="primary"] {
            background-color: #0A66C2;
            border-color: #0A66C2;
            color: #FFFFFF;
            text-align: center;
            font-weight: 700;
        }

        [data-testid="stSidebar"] div.stButton > button[kind="primary"]:hover {
            background-color: #267ACB;
            border-color: #267ACB;
        }

        .brand-header {
            background: linear-gradient(110deg, #123B5D, #0A66C2);
            padding: 28px 32px;
            border-radius: 12px;
            margin-bottom: 25px;
            color: white;
        }

        .brand-header h1 {
            color: white !important;
            font-size: 30px;
            margin-bottom: 5px;
        }

        .brand-header p {
            color: #DCEAF5;
            font-size: 14px;
            margin-bottom: 0;
        }

        .section-label {
            color: #0A66C2;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 1.5px;
            text-transform: uppercase;
            margin-bottom: 5px;
        }

        .panel {
            background: #FFFFFF;
            border: 1px solid #DFE3E8;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 15px;
            height: 100%;
        }

        .panel-title {
            color: #123B5D;
            font-size: 18px;
            font-weight: 650;
            margin-bottom: 7px;
        }

        .muted {
            color: #667788;
            font-size: 13px;
            line-height: 1.6;
        }

        .sidebar-progress {
            display: flex;
            gap: 3px;
            width: 100%;
            margin: 1px 0 11px 0;
        }

        .sidebar-progress-segment {
            height: 5px;
            flex: 1;
            border-radius: 3px;
            background: #42617A;
        }

        .sidebar-progress-segment.complete {
            background: #62C995;
        }

        .sidebar-progress-segment.active {
            background: #65B4F5;
        }

        div.stButton > button {
            border-radius: 7px;
            border: 1px solid #C9D4DE;
            color: #123B5D;
            background-color: #FFFFFF;
            font-weight: 600;
            min-height: 42px;
        }

        div.stButton > button:hover {
            border-color: #0A66C2;
            color: #0A66C2;
            background-color: #F5F9FD;
        }

        div.stButton > button[kind="primary"] {
            background-color: #0A66C2;
            border-color: #0A66C2;
            color: white;
        }

        div.stButton > button[kind="primary"]:hover {
            background-color: #004182;
            border-color: #004182;
            color: white;
        }

        [data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #DFE3E8;
            padding: 15px;
            border-radius: 9px;
        }

        [data-testid="stMetricLabel"] {
            color: #667788;
        }

        [data-testid="stMetricValue"] {
            color: #123B5D;
        }

        [data-testid="stExpander"] {
            background: #FFFFFF;
            border: 1px solid #DFE3E8;
            border-radius: 8px;
        }

        [data-testid="stDataFrame"] {
            border: 1px solid #DFE3E8;
            border-radius: 8px;
        }

        [data-testid="stFileUploader"] {
            background: #FFFFFF;
            border: 1px solid #DFE3E8;
            border-radius: 9px;
            padding: 12px;
        }

        .stTabs [data-baseweb="tab-list"] {
            gap: 12px;
        }

        .stTabs [data-baseweb="tab"] {
            color: #536779;
        }

        .stTabs [aria-selected="true"] {
            color: #0A66C2 !important;
        }

        hr {
            border-color: #DFE3E8;
        }

        footer {
            visibility: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )