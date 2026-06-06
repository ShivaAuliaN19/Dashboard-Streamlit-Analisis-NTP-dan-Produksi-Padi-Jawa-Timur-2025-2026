import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import streamlit as st
import plotly.graph_objects as go
import folium
import json
import requests
import geopandas as gpd
import zipfile
import gdown
from streamlit_folium import st_folium
from streamlit_option_menu import option_menu
from folium.elements import MacroElement
from jinja2 import Template

# ════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG
# ════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="NTP & Produksi Padi Jawa Timur",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }

[data-testid="stSidebar"] { background: #1a2e1a; border-right: 1px solid #2d4a2d; }
[data-testid="stSidebar"] * { color: #d4e8d4 !important; }
[data-testid="stSidebar"] h2 { color: #7fdf7f !important; }

[data-testid="stMetric"] {
    background: #f0f7f0; border: 1px solid #c8e0c8;
    border-radius: 12px; padding: 1rem 1.2rem !important;
}
[data-testid="stMetricLabel"] { color: #4a6b4a !important; font-size: 0.75rem !important; text-transform: uppercase; letter-spacing: 0.06em; }
[data-testid="stMetricValue"] { color: #1a5c1a !important; font-weight: 800 !important; font-size: 1.6rem !important; }
[data-testid="stMetricDelta"] { font-size: 0.85rem !important; }

[data-baseweb="tab-list"] { gap: 6px; border-bottom: 2px solid #c8e0c8; background: transparent; }
[data-baseweb="tab"] { background: #f0f7f0; border-radius: 8px 8px 0 0; color: #4a6b4a !important; font-weight: 600; padding: 0.5rem 1.2rem; }
[aria-selected="true"][data-baseweb="tab"] { background: #1a5c1a; color: #ffffff !important; border-bottom: 3px solid #1a5c1a; }

h1 { font-weight: 800; color: #1a5c1a; font-size: 1.9rem !important; }
h2 { font-weight: 700; color: #1a5c1a; font-size: 1.2rem !important; }
h3 { font-weight: 600; color: #2d7a2d; font-size: 1rem !important; }

.stDataFrame { border: 1px solid #c8e0c8; border-radius: 8px; }
div[data-testid="stExpander"] { background: #f7fbf7; border: 1px solid #c8e0c8; border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════════════════
# PATHS
# ════════════════════════════════════════════════════════════════════════════
BASE = ""

FILES = {
    "ntp_2025":          "Nilai_Tukar_Petani__2025.csv",
    "subsektor_bulanan": "Nilai_Tukar_Petani_Menurut_Subsektor__2025__4_.csv",
    "subsektor_rata":    "NTP_Subsektor_dan_Perubahan_dari_2024.csv",
    "ntp_2026":          "NTP_tahun_2026.csv",
    "produksi":          "produksi_padi_2025.csv",
    "clustering":        "hasil_clustering_padi_jawa_timur_(3).csv",
    "korelasi":          "korelasi_ntp_dan_produksi_padi.csv",
}

def format_indo(angka, desimal=2):
    return f"{angka:,.{desimal}f}".replace(",", "X").replace(".", ",").replace("X", ".")

# ════════════════════════════════════════════════════════════════════════════
# LOAD & CLEAN DATA
# ════════════════════════════════════════════════════════════════════════════
@st.cache_data
def load_all():
    def rd(name):
        return pd.read_csv(os.path.join(BASE, FILES[name]), sep=";", encoding="utf-8")

    # NTP 2025 bulanan
    raw = rd("ntp_2025")
    ntp25 = raw.dropna(subset=[raw.columns[0]]).copy()
    ntp25.columns = ["Bulan", "NTP"]
    ntp25 = ntp25[~ntp25["Bulan"].str.strip().isin(["Nilai Tukar Petani", "2025"])]
    ntp25["NTP"] = ntp25["NTP"].astype(str).str.replace(",", ".").astype(float)
    ntp25 = ntp25.reset_index(drop=True)

    # Subsektor bulanan
    sub_bl = rd("subsektor_bulanan")
    sub_bl.columns = ["Bulan"] + list(sub_bl.columns[1:])
    sub_bl = sub_bl[sub_bl["Bulan"].notna() & ~sub_bl["Bulan"].astype(str).str.strip().eq("NaN")]
    sub_bl = sub_bl[sub_bl["Bulan"].astype(str).str.strip() != "-"].head(10)
    for c in sub_bl.columns[1:]:
        sub_bl[c] = sub_bl[c].astype(str).str.replace(",", ".").replace("-", None)
        sub_bl[c] = pd.to_numeric(sub_bl[c], errors="coerce")
    sub_bl = sub_bl.reset_index(drop=True)

    # Subsektor rata-rata & perubahan
    sub_rt = rd("subsektor_rata")
    sub_rt.columns = ["Subsektor", "Rata-rata NTP", "Perubahan vs 2024"]
    sub_rt["Rata-rata NTP"] = sub_rt["Rata-rata NTP"].astype(str).str.replace(",", ".").astype(float)
    sub_rt["Perubahan vs 2024"] = sub_rt["Perubahan vs 2024"].astype(str).str.replace("%", "").str.replace(",", ".").astype(float)

    # NTP 2026
    raw26 = rd("ntp_2026")
    ntp26 = raw26.dropna(subset=[raw26.columns[0]]).copy()
    ntp26.columns = ["Bulan", "NTP", "Perubahan"]
    ntp26 = ntp26[~ntp26["Bulan"].astype(str).str.strip().eq("2026")]
    ntp26["NTP"] = ntp26["NTP"].astype(str).str.replace(",", ".").astype(float)
    ntp26["Perubahan"] = ntp26["Perubahan"].astype(str).str.replace("%", "").str.replace(",", ".").astype(float)
    ntp26 = ntp26.reset_index(drop=True)

    # Produksi padi
    raw_p = rd("produksi")
    prod = raw_p.iloc[1:].copy()
    prod.columns = ["Bulan", "Luas_Panen", "Produksi"]
    prod["Luas_Panen"] = pd.to_numeric(prod["Luas_Panen"], errors="coerce")
    prod["Produksi"]   = pd.to_numeric(prod["Produksi"],   errors="coerce")
    prod = prod.dropna().reset_index(drop=True)

    # Clustering
    clust = rd("clustering")
    clust.columns = ["Wilayah", "Produksi_Ton", "Luas_Panen_Ha", "Cluster_Baru"]
    clust["Produksi_Ton"] = clust["Produksi_Ton"].astype(str).str.replace(".", "").str.replace(",", ".").astype(float)
    clust["Luas_Panen_Ha"] = clust["Luas_Panen_Ha"].astype(str).str.replace(".", "").str.replace(",", ".").astype(float)

    klaster_map = {
    0: "Kelompok 1",
    1: "Kelompok 2",
    2: "Kelompok 3",
    3: "Kelompok 4"
    }
    clust["Cluster_Baru"] = clust["Cluster_Baru"].map(klaster_map)

    # Korelasi
    kor = rd("korelasi")
    kor.columns = ["Bulan", "NTP_Jatim", "NTP_TanPangan"]

    return ntp25, sub_bl, sub_rt, ntp26, prod, clust, kor

ntp25, sub_bl, sub_rt, ntp26, prod, clust, kor = load_all()
st.cache_data.clear() 

# ════════════════════════════════════════════════════════════════════════════
# MATPLOTLIB STYLE
# ════════════════════════════════════════════════════════════════════════════
BG    = "#f7fbf7"
AX    = "#eef6ee"
GREEN = "#1a5c1a"
LGRN  = "#4caf50"
YLGRN = "#8bc34a"
ORANGE= "#ff9800"
RED   = "#e53935"
BLUE  = "#1976d2"
GRID  = "#c8e0c8"
TEXT  = "#2d3a2d"

def style(ax, fig):
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(AX)
    ax.tick_params(colors=TEXT, labelsize=9)
    ax.xaxis.label.set_color(TEXT)
    ax.yaxis.label.set_color(TEXT)
    ax.title.set_color(TEXT)
    for sp in ax.spines.values(): sp.set_color(GRID)
    ax.yaxis.grid(True, color=GRID, linewidth=0.5, linestyle="--")
    ax.set_axisbelow(True)

# ════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.image("judul_sidebar9.png", use_container_width=True)
    st.markdown("""
    <p style="color: white; font-size: 0.85rem; font-weight: 800;">
        Dashboard ini menyajikan data Nilai Tukar Petani (NTP) dan Produksi Padi 
        Jawa Timur Tahun 2025-2026 secara interaktif.
    </p>
""", unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════════════════
# HEADER
# ════════════════════════════════════════════════════════════════════════════
st.title("🌾 Dashboard Nilai Tukar Petani & Produksi Padi Jawa Timur Tahun 2025-2026")

# ════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    menu = option_menu(
        menu_title="Menu",
        options=[
            "Overview",
            "Nilai Tukar Petani di Jawa Timur tahun 2025",
            "Nilai Tukar Petani per Subsektor di Jawa Timur tahun 2025",
            "Nilai Tukar Petani di Jawa Timur tahun 2026",
            "Korelasi Nilai Tukar Petani & Produksi Padi",
            "Produksi Padi di Jawa Timur tahun 2025",
            "Klaster Produksi Padi di Jawa Timur tahun 2025",
        ],
        icons=[
            "bar-chart",
            "clipboard-data",
            "flower1",
            "calendar3",
            "link",
            "tree",
            "map",
        ],
        menu_icon="cast",
        default_index=0,
        styles={
            "container": {
                "padding": "5px",
                "background-color": "#1a5c1a"
            },
            "menu-title": {                  # ← TAMBAH INI
            "color": "white",
            "font-size": "18px",
            "font-weight": "700",
            "color": "white"
            },
            "icon": {
                "color": "#b7ffb7",
                "font-size": "18px"
            },
            "nav-link": {
                "font-size": "16px",
                "text-align": "left",
                "margin": "4px",
                "border-radius": "10px",
                "padding": "12px",
                "color" : "white",
            },
            "nav-link-selected": {
                "background-color": "#2d7a2d",
                "color": "white",
            },
        }
    )

# ─── SIDEBAR 1: Overview ────────────────────────────────────────────────────────
if menu == "Overview":
# Overview metrics
    st.markdown("""
    <style>
    [data-testid="stMetricLabel"] p {
        font-size: 0.7rem !important;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
    }
    [data-testid="stMetric"] {
        height: 110px !important;
    }
    </style>
    """, unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("NTP Tertinggi 2025 (Desember)", format_indo(ntp25['NTP'].max()),)
    c2.metric("NTP Terendah 2025 (Mei)", format_indo(ntp25['NTP'].min()),)
    c3.metric("NTP Tertinggi Jan–Mei 2026 (Mei)", format_indo(ntp26['NTP'].max()))
    c4.metric("NTP Terendah Jan–Mei 2026 (Januari)", format_indo(ntp26['NTP'].min()))
    c5, c6, c7 = st.columns(3)
    c5.metric("NTP Subsektor Tertinggi (Hortikultura)", format_indo(sub_rt['Rata-rata NTP'].max()))
    c6.metric("Total Produksi 2025", format_indo(10.44), "Juta Ton (GKG)")
    c7.metric("Produksi Tertinggi (Kab. Lamongan)", format_indo(clust['Produksi_Ton'].max(), 0), "Ton")
    
    c1, c2, = st.columns(2)
    # ── DIAGRAM KIRI: Line Chart NTP ──────────────────────────
    with c1:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=ntp25["Bulan"],
            y=ntp25["NTP"],
            mode="lines+markers+text",
            line=dict(color=GREEN, width=2.5),
            marker=dict(color=GREEN, size=7),
            text=[format_indo(v) for v in ntp25["NTP"]],
            textposition="top center",
            textfont=dict(color=GREEN, size=8),
            name="NTP"
        ))
        
        fig.add_hline(y=100, line_dash="dash", line_color=RED, 
                    line_width=1, opacity=0.6, annotation_text="NTP = 100")
        
        fig.update_layout(
            title=dict(
                text="Perkembangan NTP Jawa Timur Tahun 2025",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="NTP",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            legend=dict(
                bgcolor=AX,
                font=dict(color="#2d3a2d")
            ),
            margin=dict(l=40, r=20, t=50, b=40),
            height=400
        )
        st.plotly_chart(fig, use_container_width=True)
        
    # ── DIAGRAM KANAN: Bar Chart Produksi ─────────────────────
    with c2:
        top5 = clust.sort_values(by="Produksi_Ton", ascending=False).head(5)
        top5["Produksi_Format"] = top5["Produksi_Ton"].apply(
            lambda x: format_indo(x, 0)
        )

        fig2 = go.Figure()

        fig2.add_trace(go.Bar(
            x=top5["Wilayah"],
            y=top5["Produksi_Ton"],
            marker_color=GREEN,

            # ubah ini
            text=top5["Produksi_Format"],

            textposition="outside",
            textfont=dict(color="#2d3a2d", size=8),
        ))

        fig2.update_layout(
            title=dict(
                text="5 Kabupaten Produksi Padi Tertinggi Tahun 2025",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="Produksi Padi",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            margin=dict(l=40, r=20, t=50, b=40),
            height=400,
            showlegend=False
        )

        st.plotly_chart(fig2, width="stretch")

    c1, c2, = st.columns(2)
    # ── DIAGRAM KIRI: Bar Chart NTP Subsektor ─────────────────────
    with c1:
        top3 = sub_rt.sort_values(by="Rata-rata NTP", ascending=False).head(3)
        top3["Produksi_Format"] = top3["Rata-rata NTP"].apply(
            lambda x: format_indo(x, 2)
        )
        fig1 = go.Figure()

        fig1.add_trace(go.Bar(
            x=top3["Subsektor"],
            y=top3["Rata-rata NTP"],
            marker_color=GREEN,
            # ubah ini
            text=top3["Produksi_Format"],
            textposition="outside",
            textfont=dict(color="#2d3a2d", size=8),
        ))

        fig1.update_layout(
            title=dict(
                text="3 Subsektor dengan Rata-rata NTP Tertinggi 2025",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="Rata-rata NTP",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            margin=dict(l=40, r=20, t=50, b=40),
            height=400,
            showlegend=False
        )

        st.plotly_chart(fig1, use_container_width=True)

    # ── DIAGRAM KANAN: 5 Kabupaten produksi rendah ─────────────────────
    with c2:
        top5 = clust.sort_values(by="Produksi_Ton", ascending=True).head(5)
        top5["Produksi_Format"] = top5["Produksi_Ton"].apply(
            lambda x: format_indo(x, 0)
        )

        fig2 = go.Figure()

        fig2.add_trace(go.Bar(
            x=top5["Wilayah"],
            y=top5["Produksi_Ton"],
            marker_color=GREEN,
            # ubah ini
            text=top5["Produksi_Format"],
            textposition="outside",
            textfont=dict(color="#2d3a2d", size=8),
        ))

        fig2.update_layout(
            title=dict(
                text="5 Kabupaten Produksi Padi Terendah Tahun 2025",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="Produksi Padi",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            margin=dict(l=40, r=20, t=50, b=40),
            height=400,
            showlegend=False
        )

        st.plotly_chart(fig2, use_container_width=True)
        st.divider()
    st.markdown("## 🗺️ Peta Klaster Produksi Padi Jawa Timur")
    pilih_cluster = st.multiselect(
        "Pilih Kelompok",
        options=[
            "Kelompok 1",
            "Kelompok 2",
            "Kelompok 3",
            "Kelompok 4"
        ],
        default=[
            "Kelompok 1",
            "Kelompok 2",
            "Kelompok 3",
            "Kelompok 4"
        ]
    )
    cluster_colors = {
        "Kelompok 1": "#1a5c1a",  # sangat tinggi
        "Kelompok 2": "#ffeb3b",  # tinggi
        "Kelompok 3": "#e53935",  # sedang
        "Kelompok 4": "#7b1fa2",  # rendah
    }

    if not os.path.exists("gadm_IDN/gadm41_IDN_2.shp"):
        # download zip dari Google Drive
        gdown.download("https://drive.google.com/file/d/1Hi3FVW1fH2J4ZuwxEhMwYmPKuL__BXKC/view?usp=sharing", "gadm41_IDN_shp.zip", quiet=False)
        
        # ekstrak zip
        with zipfile.ZipFile("gadm41_IDN_shp.zip", "r") as z:
            z.extractall("gadm_IDN")

    gdf = gpd.read_file("gadm_IDN/gadm41_IDN_2.shp")

    jatim = gdf[
        gdf["NAME_1"] == "Jawa Timur"
    ].copy()
    jatim["Wilayah"] = (
        jatim["NAME_2"]
        .astype(str)
        .str.lower()
        .str.strip()
    )
    clust_peta = clust.copy()
    clust_peta["Wilayah"] = (
        clust_peta["Wilayah"]
        .astype(str)
        .str.lower()
        .str.replace(
            "kabupaten ",
            "",
            regex=False
        )
        .str.replace(
            "kota surabaya",
            "surabaya",
            regex=False
        )
        .str.replace(
            "kota batu",
            "batu",
            regex=False
        )
        .str.strip()
    )
    clust_peta["Kelompok"] = (
        clust_peta["Cluster_Baru"]
    )
    csv_set = set(clust_peta["Wilayah"])
    shape_set = set(jatim["Wilayah"])
    jatim = jatim.merge(
        clust_peta[
            ["Wilayah", "Kelompok"]
        ].drop_duplicates(),
        on="Wilayah",
        how="left"
    )
    m = folium.Map(
        location=[-7.5, 112.5],
        zoom_start=8,
        tiles="CartoDB positron"
    )
    for _, row in jatim.iterrows():

        cluster = row["Kelompok"]

        if pd.isna(cluster):
            warna = "#cccccc"

        else:

            if cluster not in pilih_cluster:
                continue

            warna = cluster_colors.get(
                cluster,
                "#cccccc"
            )

        folium.GeoJson(
            row["geometry"].__geo_interface__,

            style_function=lambda x, w=warna: {
                "fillColor": w,
                "color": "white",
                "weight": 1.5,
                "fillOpacity": 0.85,
            },

            highlight_function=lambda x: {
                "weight": 3,
                "color": "black",
            },

            tooltip=folium.Tooltip(
                f"""
                Wilayah: {row['NAME_2']}
                <br>
                {cluster if pd.notna(cluster)
                else 'Tidak ada data'}
                """
            )

        ).add_to(m)
    legend_html = """
    <div style="
    position: fixed;
    bottom: 40px;
    left: 40px;
    z-index: 9999;
    background-color: white;
    padding: 12px;
    border-radius: 10px;
    border:2px solid #cccccc;
    font-size:14px;
    box-shadow:2px 2px 8px rgba(0,0,0,0.2);
    ">

    <b>Klaster Produksi Padi</b><br><br>

    🟢 Kelompok 1<br>
    🟡 Kelompok 2<br>
    🔴 Kelompok 3<br>
    🟣 Kelompok 4

    </div>
    """

    m.get_root().html.add_child(
        folium.Element(legend_html)
    )
    st_folium(
        m,
        width="stretch",
        height=750,
        key="peta_klaster"
    )

    st.markdown(
    "Sumber: "
    "[Statistik Nilai Tukar Petani Provinsi Jawa Timur 2025](https://jatim.bps.go.id/id/publication/2026/02/27/422931e42368e4cd7b929305/statistik-nilai-tukar-petani-provinsi-jawa-timur-2025.html), "
    "[Data NTP per bulan Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NTYjMg==/nilai-tukar-petani--mei-2026.html), "
    "[Infografis produksi padi dan luas panen padi Jatim 2025 oleh OpenData Jatim](https://opendata.jatimprov.go.id/infografik/jawa-timur-konsisten-sebagai-lumbung-pangan-nasional-), "
    "[Data produksi padi berdasarkan Kab/Kota di Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NDQ2IzI=/produksi-padi-jawa-timur--2025.html), "
    "[Hasil Clustering](https://github.com/ShivaAuliaN19/Analisis-Clustering-Produksi-Padi-di-Jawa-Timur), "
    "[NTP Subsektor Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NjEzIzI=/nilai-tukar-petani-menurut-subsektor.html)"
    )

# ─── SIDEBAR 2: Nilai Tukar Petani di Jawa Timur tahun 2025 ────────────────────────────────────────────────────────
elif menu == "Nilai Tukar Petani di Jawa Timur tahun 2025":
    c1, c2 = st.columns(2)
    # ── KOTAK KIRI: Penjelasan NTP ─────────────────────
    with c1:
        st.markdown("""
        <div style="
            background: #f0f7f0;
            border: 1px solid #c8e0c8;
            border-radius: 12px;
            padding: 1.2rem 1.5rem;
            height: 100%;
        ">
            <h3 style="color: #1a5c1a; margin-top: 0;">Apa itu Nilai Tukar Petani (NTP)?</h3>
            <p style="color: #2d3a2d; font-size: 0.9rem;">
                Nilai Tukar Petani (NTP) menurut BPS adalah rasio antara indeks harga 
                yang diterima petani (<i>It</i>) dan indeks harga yang dibayar petani 
                (<i>Ib</i>), yang mengukur kemampuan tukar produk hasil pertanian dengan 
                barang/jasa untuk konsumsi rumah tangga dan produksi.
            </p>
        </div>
        """, unsafe_allow_html=True)

    # ── KOTAK KANAN: Penjelasan NTUP ─────────────────────
    with c2:
        st.markdown("""
        <div style="
            background: #f0f7f0;
            border: 1px solid #c8e0c8;
            border-radius: 12px;
            padding: 1.2rem 1.5rem;
            height: 100%;
        ">
            <h3 style="color: #1a5c1a; margin-top: 0;">Apa itu Nilai Tukar Usaha Petani (NTUP)?</h3>
            <p style="color: #2d3a2d; font-size: 0.9rem;">
                NTUP (Nilai Tukar Usaha Pertanian) adalah indikator yang menunjukkan 
                tingkat keuntungan usaha pertanian, yaitu perbandingan antara harga yang 
                diterima petani dari hasil pertanian dengan biaya produksi dan penambahan 
                barang modal (BPMP) yang dikeluarkan untuk menjalankan usaha tani.
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    c1, c2 = st.columns(2)
    # ── KOTAK KIRI: Penjelasan NTP TERTINGGI ─────────────────────
    with c1:
        html_c1 = (
            '<div style="background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #1a5c1a;">'
            '<div style="font-size:0.8rem; color:#4a6b4a; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">🏆 NTP Tertinggi 2025</div>'
            '<div style="font-size:0.85rem; color:#4a6b4a; text-align:center;">📅 Bulan Desember</div>'
            '<div style="font-size:2.5rem; font-weight:800; color:#1a5c1a; line-height:1.2; text-align:center;">118,96</div>'
            '<div style="color:#2d7a2d; font-size:0.9rem; margin-bottom:0.8rem; text-align:center;">▲ naik 3,95% dari November</div>'
            '<hr style="border-color:#a5d6a7;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #1a5c1a;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700;">It — Indeks harga yang diterima</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a;">▲ 4,99%</div>'
            '<div style="font-size:0.75rem; color:#2d3a2d;">Penyumbang kenaikan It : cabai rawit, bawang merah & gabah</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #2d7a2d;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700;">Ib — Indeks harga yang dibayar</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a;">▲ 1,00%</div>'
            '<div style="font-size:0.75rem; color:#2d3a2d;">Penyumbang kenaikan Ib : cabai rawit, bawang merah & gabah</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #1a5c1a;">'
            '💡 Desember menjadi puncak NTP 2025 didorong kenaikan harga gabah & hortikultura menjelang akhir tahun.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c1, unsafe_allow_html=True)

    # ── KOTAK KANAN: Penjelasan NTP TERENDAH ─────────────────────
    with c2:
        html_c2 = (
            '<div style="background:linear-gradient(135deg, #ffebee, #fce4ec); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #e53935;">'
            '<div style="font-size:0.8rem; color:#b71c1c; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">📉 NTP Terendah 2025</div>'
            '<div style="font-size:0.85rem; color:#b71c1c; text-align:center;">📅 Bulan Mei</div>'
            '<div style="font-size:2.5rem; font-weight:800; color:#c62828; line-height:1.2; text-align:center;">109,38</div>'
            '<div style="color:#e53935; font-size:0.9rem; margin-bottom:0.8rem; text-align:center;">▼ turun 0,09% dari April</div>'
            '<hr style="border-color:#ef9a9a;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #e53935;">'
            '<div style="font-size:0.75rem; color:#b71c1c; font-weight:700;">It — Indeks harga yang diterima</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#e53935;">▼ 0,35%</div>'
            '<div style="font-size:0.70rem; color:#2d3a2d;">Penyumbang penurunan It : Cabai rawit, bawang merah & cabai merah</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #c62828;">'
            '<div style="font-size:0.75rem; color:#b71c1c; font-weight:700;">Ib — Indeks harga yang dibayar</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#e53935;">▼ 0,27%</div>'
            '<div style="font-size:0.70rem; color:#2d3a2d;">Penyumbang penurunan Ib : Cabai rawit, bawang merah & cabai merah</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #e53935;">'
            '💡 Mei menjadi titik terendah NTP 2025 akibat penurunan harga cabai rawit & bawang merah di musim panen raya.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c2, unsafe_allow_html=True)
    st.markdown("---")
    
    # ── DIAGRAM : Perkembangan NTP ─────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
            x=ntp25["Bulan"],
            y=ntp25["NTP"],
            mode="lines+markers+text",
            line=dict(color=GREEN, width=2.5),
            marker=dict(color=GREEN, size=7),
            text=[format_indo(v) for v in ntp25["NTP"]],
            textposition="top center",
            textfont=dict(color=GREEN, size=8),
            name="NTP"
        ))
        
    fig.add_hline(y=100, line_dash="dash", line_color=RED, 
                    line_width=1, opacity=0.6, annotation_text="NTP = 100")
        
    fig.update_layout(
            title=dict(
                text="Perkembangan NTP Jawa Timur Tahun 2025",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="NTP",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            legend=dict(
                bgcolor=AX,
                font=dict(color="#2d3a2d")
            ),
            margin=dict(l=40, r=20, t=50, b=40),
            height=400
        )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
    "Sumber: "
    "[Statistik Nilai Tukar Petani Provinsi Jawa Timur 2025](https://jatim.bps.go.id/id/publication/2026/02/27/422931e42368e4cd7b929305/statistik-nilai-tukar-petani-provinsi-jawa-timur-2025.html), "
    "[Data NTP per bulan Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NTYjMg==/nilai-tukar-petani--mei-2026.html), "
    "[NTP Desember Jatim 2025](https://jatim.bps.go.id/id/pressrelease/2026/01/05/1539/nilai-tukar-petani--ntp--provinsi-jawa-timur-bulan-desember-2025-sebesar-118-96-atau-naik-3-95-persen.html), "
    "[NTP Mei Jatim 2025](https://jatim.bps.go.id/id/pressrelease/2025/06/02/1499/nilai-tukar-petani--ntp--provinsi-jawa-timur-bulan-mei-2025-sebesar-109-38-atau-turun-0-09-persen.html), "
    )

# ─── SIDEBAR 3: Nilai Tukar Petani per Subsektor di Jawa Timur tahun 2025 ────────────────────────────────────────────────────
elif menu == "Nilai Tukar Petani per Subsektor di Jawa Timur tahun 2025": 
    st.markdown("<h2 style='text-align:center;'>Nilai Tukar Petani per Subsektor Jawa Timur 2025</h2>", unsafe_allow_html=True)

    # Metric cards per subsektor
    sub_rt["Perubahan vs 2024"] = (
        sub_rt["Perubahan vs 2024"]
        .astype(str)
        .str.replace("%", "", regex=False)
        .str.replace(",", ".", regex=False)
        .str.strip()
        .astype(float)
    )

    cols_sub = st.columns(5)

    for i, row in sub_rt.iterrows():
        perubahan = row["Perubahan vs 2024"]

        if perubahan >= 0:
            delta = f"+{format_indo(perubahan)}% vs 2024"
        else:
            delta = f"{format_indo(perubahan)}% vs 2024"

        cols_sub[i % 5].metric(
            row["Subsektor"],

            # ubah ini
            format_indo(row["Rata-rata NTP"]),

            delta,
            delta_color="normal"
        )
        
    st.markdown("---")
    top3 = sub_rt.sort_values(by="Rata-rata NTP", ascending=False).head(3)
    top3["Produksi_Format"] = top3["Rata-rata NTP"].apply(
            lambda x: format_indo(x, 2)
        )
    fig1 = go.Figure()

    fig1.add_trace(go.Bar(
            x=top3["Subsektor"],
            y=top3["Rata-rata NTP"],
            marker_color=GREEN,
            # ubah ini
            text=top3["Produksi_Format"],
            textposition="outside",
            textfont=dict(color="#2d3a2d", size=8),
        ))

    fig1.update_layout(
            title=dict(
                text="3 Subsektor dengan Rata-rata NTP Tertinggi 2025",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="Rata-rata NTP",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            margin=dict(l=40, r=20, t=50, b=40),
            height=400,
            showlegend=False
        )

    st.plotly_chart(fig1, use_container_width=True)

    st.markdown("---")

    st.subheader("📉 Pola Bulanan per Subsektor (Jan–Okt 2025)")

    subsektor_cols = [
    c for c in sub_bl.columns
    if c != "Bulan"
    ]

    selected_subs = st.multiselect(
    "Pilih subsektor:",
    options=subsektor_cols,
    default=subsektor_cols[:4]
    )
    if selected_subs:

        palette = [
            GREEN,
            LGRN,
            YLGRN,
            BLUE,
            ORANGE,
            RED,
            "#9c27b0"
        ]

        fig3 = go.Figure()

        for i, col in enumerate(selected_subs):

            fig3.add_trace(
                go.Scatter(
                    x=sub_bl["Bulan"],
                    y=sub_bl[col],
                    mode="lines+markers",
                    name=col,
                    line=dict(
                        color=palette[i % len(palette)],
                        width=2.5
                    ),
                    marker=dict(size=7),

                    # hover format Indonesia
                    customdata=[
                        format_indo(v) for v in sub_bl[col]
                    ],

                    hovertemplate=
                    "<b>%{fullData.name}</b><br>" +
                    "Bulan: %{x}<br>" +
                    "NTP: %{customdata}<extra></extra>"
                )
            )

        # Garis NTP = 100
        fig3.add_hline(
            y=100,
            line_dash="dash",
            line_color=RED,
            line_width=1,
            opacity=0.5,
            annotation_text="NTP = 100"
        )

        fig3.update_layout(
            title=dict(
                text="Pola Bulanan NTP per Subsektor Tahun 2025",
                x=0.5,
                xanchor="center",
                font=dict(size=14)
            ),
            xaxis=dict(
                tickangle=30,
                title=""
            ),
            yaxis=dict(
                title="NTP Subsektor",
                gridcolor=GRID
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            margin=dict(
                l=40,
                r=20,
                t=60,
                b=40
            ),
            height=450,
            legend=dict(
                orientation="h",
                y=1.12,
                x=0
            ),
            hovermode="x unified"
        )

        st.plotly_chart(
            fig3,
            use_container_width=True
        )
    st.markdown(
    "Sumber: "
    "[Statistik Nilai Tukar Petani Provinsi Jawa Timur 2025](https://jatim.bps.go.id/id/publication/2026/02/27/422931e42368e4cd7b929305/statistik-nilai-tukar-petani-provinsi-jawa-timur-2025.html), "
    "[NTP Subsektor Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NjEzIzI=/nilai-tukar-petani-menurut-subsektor.html), "
    )

# ─── SIDEBAR 3: NTP 2026 ────────────────────────────────────────────────────────
elif menu == "Nilai Tukar Petani di Jawa Timur tahun 2026":
    st.markdown("<h2 style='text-align:center;'>Perkembangan NTP Jawa Timur 2026</h2>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    c1.metric("NTP Tertinggi sepanjang Jan-Mei 2026 (Mei)", format_indo(ntp26['NTP'].max()))
    c2.metric("NTP Terendah sepanjang Jan-Mei 2026 (Januari)", format_indo(ntp25['NTP'].min()))

    st.markdown("---")
    c1, c2 = st.columns(2)
    # ── KOTAK KIRI: Penjelasan NTP TERTINGGI ─────────────────────
    with c1:
        html_c1 = (
            '<div style="background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #1a5c1a;">'
            '<div style="font-size:0.8rem; color:#4a6b4a; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">🏆 NTP Tertinggi sepanjang Januari - Mei 2026</div>'
            '<div style="font-size:0.85rem; color:#4a6b4a; text-align:center;">📅 Bulan Mei</div>'
            '<div style="font-size:2.5rem; font-weight:800; color:#1a5c1a; line-height:1.2; text-align:center;">120,33</div>'
            '<div style="color:#2d7a2d; font-size:0.9rem; margin-bottom:0.8rem; text-align:center;">▲ naik 3,32% dari April</div>'
            '<hr style="border-color:#a5d6a7;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #1a5c1a;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700;">It — Indeks harga yang diterima</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a;">▲ 3,76%</div>'
            '<div style="font-size:0.75rem; color:#2d3a2d;">Penyumbang kenaikan It : bawang merah, bakalan sapi (umur > 12 bulan) dan cabai rawit</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #2d7a2d;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700;">Ib — Indeks harga yang dibayar</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a;">▲ 0,43%</div>'
            '<div style="font-size:0.75rem; color:#2d3a2d;">Penyumbang kenaikan Ib : gabah, cabai rawit dan bawang merah</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #1a5c1a;">'
            '💡 Mei menjadi puncak NTP di sepanjang Januari - Mei 2026 didorong kenaikan harga gabah, hortikultura dan bakalan sapi.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c1, unsafe_allow_html=True)

    # ── KOTAK KANAN: Penjelasan NTP TERENDAH ─────────────────────
    with c2:
        html_c2 = (
            '<div style="background:linear-gradient(135deg, #ffebee, #fce4ec); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #e53935;">'
            '<div style="font-size:0.8rem; color:#b71c1c; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">📉 NTP Terendah sepanjang Januari - Mei 2026</div>'
            '<div style="font-size:0.85rem; color:#b71c1c; text-align:center;">📅 Bulan Januari</div>'
            '<div style="font-size:2.5rem; font-weight:800; color:#c62828; line-height:1.2; text-align:center;">113,71</div>'
            '<div style="color:#e53935; font-size:0.9rem; margin-bottom:0.8rem; text-align:center;">▼ turun 4,42% dari Desember 2025</div>'
            '<hr style="border-color:#ef9a9a;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #e53935;">'
            '<div style="font-size:0.75rem; color:#b71c1c; font-weight:700;">It — Indeks harga yang diterima</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#e53935;">▼ 5,14%</div>'
            '<div style="font-size:0.70rem; color:#2d3a2d;">Penyumbang penurunan It : Cabai rawit, bawang merah & gabah</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #c62828;">'
            '<div style="font-size:0.75rem; color:#b71c1c; font-weight:700;">Ib — Indeks harga yang dibayar</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#e53935;">▼ 0,76%</div>'
            '<div style="font-size:0.70rem; color:#2d3a2d;">Penyumbang penurunan Ib : Cabai rawit, bawang merah & cabai merah</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #e53935;">'
            '💡 Januari menjadi titik terendah NTP sepanjang Januari - Mei 2026 akibat penurunan harga cabai rawit, bawang merah dan cabai merahdi musim panen raya.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c2, unsafe_allow_html=True)

    st.markdown("---")
    # ── DIAGRAM : Perkembangan NTP 2026 ─────────────────────
    fig = go.Figure()
    fig.add_trace(go.Scatter(
            x=ntp26["Bulan"],
            y=ntp26["NTP"],
            mode="lines+markers+text",
            line=dict(color=GREEN, width=2.5),
            marker=dict(color=GREEN, size=7),
            text=[format_indo(v) for v in ntp26["NTP"]],
            textposition="top center",
            textfont=dict(color=GREEN, size=8),
            name="NTP"
        ))
        
    fig.add_hline(y=100, line_dash="dash", line_color=RED, 
                    line_width=1, opacity=0.6, annotation_text="NTP = 100")
        
    fig.update_layout(
            title=dict(
                text="Perkembangan NTP Jawa Timur sepanjang Jan-Mei Tahun 2026",
                font=dict(size=13, color="#2d3a2d"),
                x=0.5,
                xanchor="center"
            ),
            yaxis=dict(
                title="NTP",
                title_font=dict(color="#2d3a2d"),
                tickfont=dict(color="#2d3a2d"),
                gridcolor=GRID,
            ),
            xaxis=dict(
                tickfont=dict(color="#2d3a2d"),
                tickangle=30,
            ),
            plot_bgcolor=AX,
            paper_bgcolor=AX,
            legend=dict(
                bgcolor=AX,
                font=dict(color="#2d3a2d")
            ),
            margin=dict(l=40, r=20, t=50, b=40),
            height=400
        )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
    "Sumber: "
    "[Data NTP per bulan Jatim 2026](https://jatim.bps.go.id/id/statistics-table/2/NTYjMg==/nilai-tukar-petani--mei-2026.html), "
    "[NTP Mei Jatim 2026](https://jatim.bps.go.id/id/pressrelease/2026/06/02/1570/nilai-tukar-petani--ntp--provinsi-jawa-timur-bulan-mei-2026-sebesar-120-33-atau-naik-sebesar-3-32-persen.html), "
    )


# ─── SIDEBAR 4: KORELASI ────────────────────────────────────────────────────────
elif menu == "Korelasi Nilai Tukar Petani & Produksi Padi":
    st.markdown("<h2 style='text-align:center;'>Korelasi Nilai Tukar Petani & Produksi Padi</h2>", unsafe_allow_html=True)

    fig7 = go.Figure()

    # NTP Jawa Timur
    fig7.add_trace(
        go.Scatter(
            x=kor["Bulan"],
            y=kor["NTP_Jatim"],
            mode="lines+markers",
            name="NTP Jawa Timur",
            line=dict(color=GREEN, width=3),
            marker=dict(
                size=8,
                color=LGRN,
                symbol="circle"
            )
        )
    )

    # NTP Tanaman Pangan
    fig7.add_trace(
        go.Scatter(
            x=kor["Bulan"],
            y=kor["NTP_TanPangan"],
            mode="lines+markers",
            name="NTP Tanaman Pangan",
            line=dict(
                color=BLUE,
                width=3,
                dash="dash"
            ),
            marker=dict(
                size=8,
                color="#64b5f6",
                symbol="square"
            )
        )
    )

    fig7.update_layout(
        title=dict(
            text="Korelasi NTP Jawa Timur dan NTP Tanaman Pangan (Jan–Okt 2025)",
            x=0.5,
            xanchor="center",
            font=dict(size=14)
        ),
        xaxis=dict(
            tickangle=30,
            title=""
        ),
        yaxis=dict(
            title="NTP",
            gridcolor=GRID
        ),
        plot_bgcolor=AX,
        paper_bgcolor=AX,
        legend=dict(
            orientation="h",
            y=1.08,
            x=0
        ),
        margin=dict(l=40, r=20, t=60, b=40),
        height=400,
    )

    st.plotly_chart(
        fig7,
        use_container_width=True
    )

    st.markdown("### 💡 Insight")
    st.success(
            "NTP Jawa Timur dan NTP Tanaman Pangan memiliki korelasi positif pada bulan Agustus - Oktober dimana semakin tinggi NTP Tanaman Pangan maka NTP juga akan semakin tinggi, dilihat juga pada bulan September kenaikan NTP Jawa Timur dipengaruhi oleh It yang naik karena gabah naik 0,54%. Kenaikan NTP subsektor tanaman pangan mengindikasikan bahwa produksi padi sebagai komoditas utama tanaman pangan turut mendukung peningkatan NTP Jawa Timur."
        )
    st.markdown(
    "Sumber: "
    "[Data NTP per bulan Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NTYjMg==/nilai-tukar-petani--mei-2026.html), "
    "[Statistik Nilai Tukar Petani Provinsi Jawa Timur 2025](https://jatim.bps.go.id/id/publication/2026/02/27/422931e42368e4cd7b929305/statistik-nilai-tukar-petani-provinsi-jawa-timur-2025.html), "
    "[NTP Subsektor Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NjEzIzI=/nilai-tukar-petani-menurut-subsektor.html), "
    )

# ─── SIDEBAR 4: PRODUKSI PADI ────────────────────────────────────────────────────
elif menu == "Produksi Padi di Jawa Timur tahun 2025":
    st.markdown("<h2 style='text-align:center;'>Produksi Padi di Jawa Timur Tahun 2025</h2>", unsafe_allow_html=True)
    st.markdown("""
    <style>
    [data-testid="stMetricLabel"] p {
        font-size: 0.7rem !important;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
    }
    [data-testid="stMetric"] {
        height: 110px !important;
    }
    </style>
    """, unsafe_allow_html=True)
    c1, c2, c3, = st.columns(3)
    c1.metric("Total Produksi Padi 2025", "10,44 Juta Ton GKG")
    c2.metric("Luas Panen Padi 2025", "1,84 Juta Hektare")
    c3.metric("Produksi Padi Tertinggi (Bulan Maret)",  "2,04 Juta Ton GKG")

    c1, c2, = st.columns(2)
    c1.metric("Kabupaten Produksi Tertinggi 2025(Lamongan)", format_indo(clust['Produksi_Ton'].max()), "Ton")
    c2.metric("Kota Produksi Terendah 2025 (Mojokerto)", format_indo(clust['Produksi_Ton'].min()), "Ton")

    st.markdown("---")

    c1, c2 = st.columns(2)
    with c1:

        fig5 = go.Figure()

        # Bar - Produksi
        fig5.add_trace(go.Bar(
            x=prod["Bulan"],
            y=prod["Produksi"],
            name="Produksi (Juta Ton)",
            marker_color=LGRN,
            opacity=0.7,
            yaxis="y1",
            hovertemplate="<b>%{x}</b><br>Produksi: %{customdata} Juta Ton GKG<extra></extra>",
            customdata=[format_indo(v) for v in prod["Produksi"]],
        ))

        # Line - Luas Panen
        fig5.add_trace(go.Scatter(
            x=prod["Bulan"],
            y=prod["Luas_Panen"],
            name="Luas Panen (Juta Ha)",
            line=dict(color=GREEN, width=2.5),
            marker=dict(size=6),
            yaxis="y2",
            hovertemplate="<b>%{x}</b><br>Luas Panen: %{customdata} Juta Ha<extra></extra>",
            customdata=[format_indo(v) for v in prod["Luas_Panen"]],
        ))

        fig5.update_layout(
            title=dict(                    # ← pakai dict
            text="Perkembangan Luas Panen dan Produksi Padi Jawa Timur 2025",
            x=0.5,
            xanchor="center"
            ), 
            title_font=dict(color=TEXT),
            plot_bgcolor=AX,
            paper_bgcolor=BG,
            font=dict(color=TEXT),
            legend=dict(
                font=dict(color=TEXT),
                bgcolor=AX,
            ),
            xaxis=dict(
                tickangle=30,
                gridcolor="#333",
                color=TEXT,
            ),
            yaxis=dict(
                title="Produksi (Juta Ton GKG)",
                title_font=dict(color=LGRN),
                tickfont=dict(color=LGRN),
                tickformat=",.",          # format plotly
                gridcolor="#333",
            ),
            yaxis2=dict(
                title="Luas Panen (Juta Ha)",
                title_font=dict(color=GREEN),
                tickfont=dict(color=GREEN),
                overlaying="y",
                side="right",
                tickformat=",.",
                gridcolor="#333",
            ),
            hovermode="x unified",
            height=400,
            bargap=0.4,
        )

        st.plotly_chart(fig5, use_container_width=True)
    
    with c2:

        fig6 = go.Figure()

        fig6.add_trace(go.Scatter(
            x=prod["Luas_Panen"],
            y=prod["Produksi"],
            mode="markers+text",
            text=prod["Bulan"],
            textposition="top center",
            textfont=dict(color=TEXT, size=10),
            marker=dict(
                color=GREEN,
                size=12,
                line=dict(color=LGRN, width=1.5)
            ),
            hovertemplate=(
                "<b>%{text}</b><br>"
                "Luas Panen: %{customdata[0]} Juta Ha<br>"
                "Produksi: %{customdata[1]} Juta Ton<br>"
                "<extra></extra>"
            ),
            customdata=list(zip(
                [format_indo(v) for v in prod["Luas_Panen"]],
                [format_indo(v) for v in prod["Produksi"]],
            )),
        ))

        fig6.update_layout(
            title=dict(
                text="Diagram Pencar Luas Panen vs Produksi Padi Jawa Timur 2025",
                x=0.5,
                xanchor="center"
            ),
            title_font=dict(color=TEXT),
            plot_bgcolor=AX,
            paper_bgcolor=BG,
            font=dict(color=TEXT),
            xaxis=dict(
                title="Luas Panen (Juta Ha)",
                title_font=dict(color=TEXT),
                tickfont=dict(color=TEXT),
                gridcolor="#333",
                color=TEXT,
            ),
            yaxis=dict(
                title="Produksi (Juta Ton GKG)",
                title_font=dict(color=TEXT),
                tickfont=dict(color=TEXT),
                gridcolor="#333",
                color=TEXT,
            ),
            height=400,
        )

        st.plotly_chart(fig6, use_container_width=True)
    
    c1, c2 = st.columns(2)
    with c1:

        fig5 = go.Figure()

        # Bar - Produksi
        fig5.add_trace(go.Bar(
            x=clust["Wilayah"],
            y=clust["Produksi_Ton"],
            name="Produksi (on)",
            marker_color=LGRN,
            opacity=0.7,
            yaxis="y1",
            hovertemplate="<b>%{x}</b><br>Produksi: %{customdata} Juta Ton GKG<extra></extra>",
            customdata=[format_indo(v) for v in clust["Produksi_Ton"]],
        ))

        # Line - Luas Panen
        fig5.add_trace(go.Scatter(
            x=clust["Wilayah"],
            y=clust["Luas_Panen_Ha"],
            name="Luas Panen (Ha)",
            line=dict(color=GREEN, width=2.5),
            marker=dict(size=6),
            yaxis="y2",
            hovertemplate="<b>%{x}</b><br>Luas Panen: %{customdata} Juta Ha<extra></extra>",
            customdata=[format_indo(v) for v in clust["Luas_Panen_Ha"]],
        ))

        fig5.update_layout(
            title=dict(                    # ← pakai dict
            text="Perkembangan Luas Panen dan Produksi Padi Kabupaten/Kota di Jawa Timur 2025",
            x=0.5,
            xanchor="center",
            font=dict(color=TEXT, size=14),
            ), 
            title_font=dict(color=TEXT),
            plot_bgcolor=AX,
            paper_bgcolor=BG,
            font=dict(color=TEXT),
            legend=dict(
                font=dict(color=TEXT),
                bgcolor=AX,
            ),
            xaxis=dict(
                tickangle=30,
                gridcolor="#333",
                color=TEXT,
            ),
            yaxis=dict(
                title="Produksi (Ton)",
                title_font=dict(color=LGRN),
                tickfont=dict(color=LGRN),
                tickformat=",.",          # format plotly
                gridcolor="#333",
            ),
            yaxis2=dict(
                title="Luas Panen (Ha)",
                title_font=dict(color=GREEN),
                tickfont=dict(color=GREEN),
                overlaying="y",
                side="right",
                tickformat=",.",
                gridcolor="#333",
            ),
            hovermode="x unified",
            height=400,
            bargap=0.4,
        )

        st.plotly_chart(fig5, use_container_width=True)
    
    with c2:

        fig6 = go.Figure()

        fig6.add_trace(go.Scatter(
            x=clust["Luas_Panen_Ha"],
            y=clust["Produksi_Ton"],
            mode="markers+text",
            text=clust["Wilayah"],
            textposition="top center",
            textfont=dict(color=TEXT, size=10),
            marker=dict(
                color=GREEN,
                size=12,
                line=dict(color=LGRN, width=1.5)
            ),
            hovertemplate=(
                "<b>%{text}</b><br>"
                "Luas Panen: %{customdata[0]} Ha<br>"
                "Produksi: %{customdata[1]} Ton<br>"
                "<extra></extra>"
            ),
            customdata=list(zip(
                [format_indo(v) for v in clust["Luas_Panen_Ha"]],
                [format_indo(v) for v in clust["Produksi_Ton"]],
            )),
        ))

        fig6.update_layout(
            title=dict(
                text="Diagram Pencar Luas Panen vs Produksi Padi Kabupaten/Kota di Jawa Timur 2025",
                x=0.5,
                xanchor="center",
                font=dict(color=TEXT, size=14),
            ),
            title_font=dict(color=TEXT),
            plot_bgcolor=AX,
            paper_bgcolor=BG,
            font=dict(color=TEXT),
            xaxis=dict(
                title="Luas Panen (Ha)",
                title_font=dict(color=TEXT),
                tickfont=dict(color=TEXT),
                gridcolor="#333",
                color=TEXT,
            ),
            yaxis=dict(
                title="Produksi (Ton)",
                title_font=dict(color=TEXT),
                tickfont=dict(color=TEXT),
                gridcolor="#333",
                color=TEXT,
            ),
            height=400,
        )

        st.plotly_chart(fig6, use_container_width=True)

    st.markdown("### 💡 Insight")
    st.success(
            "Dilihat dari diagram batang dan diagram pencar dapat diketahui bahwa luas panen dan produksi padi kabupaten/kota di Jawa Timur memiliki korelasi positif karena diagram pencar mengarah ke kanan dan naik. Korelasi tersebut jika dihitung sebesar 99% yang artinya memilki korelasi sangat kuat."
    )

    prod_tampil = prod[["Bulan", "Luas_Panen", "Produksi"]].copy()
    prod_tampil["Luas_Panen"] = prod_tampil["Luas_Panen"].apply(format_indo)
    prod_tampil["Produksi"] = prod_tampil["Produksi"].apply(format_indo)

    with st.expander("📄 Lihat Tabel Produksi Padi setiap Bulan di Jawa Timur"):
        st.dataframe(prod_tampil, use_container_width=True)
    
    clust_tampil = clust[["Wilayah", "Produksi_Ton", "Luas_Panen_Ha"]].copy()
    clust_tampil["Produksi_Ton"] = clust_tampil["Produksi_Ton"].apply(format_indo)
    clust_tampil["Luas_Panen_Ha"] = clust_tampil["Luas_Panen_Ha"].apply(format_indo)

    with st.expander("📄 Lihat Tabel Produksi Padi Kabupaten/Kota di Jawa Timur"):
        st.dataframe(clust_tampil, use_container_width=True)
    
    st.markdown(
    "Sumber: "
    "[Infografis produksi padi dan luas panen padi Jatim 2025 oleh BPS Jatim](https://jatim.bps.go.id/id/pressrelease/2025/11/03/1521/pada-2025--luas-panen-padi-provinsi-jawa-timur-diperkirakan-sebesar-1-84-juta-hektare-dengan--produksi-padi-sekitar-10-53-juta-ton-gabah-kering-giling--gkg-.html), "
    "[Infografis produksi padi dan luas panen padi Jatim 2025 oleh OpenData Jatim](https://opendata.jatimprov.go.id/infografik/jawa-timur-konsisten-sebagai-lumbung-pangan-nasional-), "
    "[Data produksi padi berdasarkan Kab/Kota di Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NDQ2IzI=/produksi-padi-jawa-timur--2025.html), "
    )

# ─── SIDEBAR 5: KLASTER ────────────────────────────────────────────────────────
elif menu == "Klaster Produksi Padi di Jawa Timur tahun 2025":
    st.markdown("<h2 style='text-align:center;'>Klaster Produksi Padi Kabupaten/Kota Jawa Timur 2025</h2>", unsafe_allow_html=True)

    st.markdown("## 🗺️ Peta Klaster Produksi Padi Jawa Timur")

    # =====================================================
    # FILTER KLASTER
    # =====================================================

    pilih_cluster = st.multiselect(
        "Pilih Kelompok",
        options=[
            "Kelompok 1",
            "Kelompok 2",
            "Kelompok 3",
            "Kelompok 4"
        ],
        default=[
            "Kelompok 1",
            "Kelompok 2",
            "Kelompok 3",
            "Kelompok 4"
        ]
    )

    # =====================================================
    # WARNA KLASTER
    # =====================================================

    cluster_colors = {
        "Kelompok 1": "#1a5c1a",  # sangat tinggi
        "Kelompok 2": "#ffeb3b",  # tinggi
        "Kelompok 3": "#e53935",  # sedang
        "Kelompok 4": "#7b1fa2",  # rendah
    }

    # =====================================================
    # LOAD SHAPEFILE
    # =====================================================

    if not os.path.exists("gadm_IDN/gadm41_IDN_2.shp"):
        # download zip dari Google Drive
        gdown.download("https://drive.google.com/file/d/1Hi3FVW1fH2J4ZuwxEhMwYmPKuL__BXKC/view?usp=sharing", "gadm41_IDN_shp.zip", quiet=False)
        
        # ekstrak zip
        with zipfile.ZipFile("gadm41_IDN_shp.zip", "r") as z:
            z.extractall("gadm_IDN")

    gdf = gpd.read_file("gadm_IDN/gadm41_IDN_2.shp")

    # ambil Jawa Timur
    jatim = gdf[
        gdf["NAME_1"] == "Jawa Timur"
    ].copy()

    # =====================================================
    # RAPIIKAN SHAPEFILE
    # =====================================================

    jatim["Wilayah"] = (
        jatim["NAME_2"]
        .astype(str)
        .str.lower()
        .str.strip()
    )

    # =====================================================
    # DATA CLUSTER
    # =====================================================

    clust_peta = clust.copy()

    # rapikan nama wilayah CSV
    clust_peta["Wilayah"] = (
        clust_peta["Wilayah"]
        .astype(str)
        .str.lower()
        .str.replace(
            "kabupaten ",
            "",
            regex=False
        )
        .str.replace(
            "kota surabaya",
            "surabaya",
            regex=False
        )
        .str.replace(
            "kota batu",
            "batu",
            regex=False
        )
        .str.strip()
    )

    # =====================================================
    # MAPPING CLUSTER
    # =====================================================
    clust_peta["Kelompok"] = (
        clust_peta["Cluster_Baru"]
    )

    # =====================================================
    # DEBUG KECocokan
    # =====================================================

    csv_set = set(clust_peta["Wilayah"])
    shape_set = set(jatim["Wilayah"])


    # =====================================================
    # MERGE DATA
    # =====================================================

    jatim = jatim.merge(
        clust_peta[
            ["Wilayah", "Kelompok"]
        ].drop_duplicates(),
        on="Wilayah",
        how="left"
    )


    # =====================================================
    # BUAT PETA
    # =====================================================

    m = folium.Map(
        location=[-7.5, 112.5],
        zoom_start=8,
        tiles="CartoDB positron"
    )

    for _, row in jatim.iterrows():

        cluster = row["Kelompok"]

        if pd.isna(cluster):
            warna = "#cccccc"

        else:

            if cluster not in pilih_cluster:
                continue

            warna = cluster_colors.get(
                cluster,
                "#cccccc"
            )

        folium.GeoJson(
            row["geometry"].__geo_interface__,

            style_function=lambda x, w=warna: {
                "fillColor": w,
                "color": "white",
                "weight": 1.5,
                "fillOpacity": 0.85,
            },

            highlight_function=lambda x: {
                "weight": 3,
                "color": "black",
            },

            tooltip=folium.Tooltip(
                f"""
                Wilayah: {row['NAME_2']}
                <br>
                {cluster if pd.notna(cluster)
                else 'Tidak ada data'}
                """
            )

        ).add_to(m)

    # =====================================================
    # LEGENDA
    # =====================================================

    legend_html = """
    <div style="
    position: fixed;
    bottom: 40px;
    left: 40px;
    z-index: 9999;
    background-color: white;
    padding: 12px;
    border-radius: 10px;
    border:2px solid #cccccc;
    font-size:14px;
    box-shadow:2px 2px 8px rgba(0,0,0,0.2);
    ">

    <b>Klaster Produksi Padi</b><br><br>

    🟢 Kelompok 1<br>
    🟡 Kelompok 2<br>
    🔴 Kelompok 3<br>
    🟣 Kelompok 4

    </div>
    """

    m.get_root().html.add_child(
        folium.Element(legend_html)
    )

    # =====================================================
    # TAMPILKAN PETA
    # =====================================================

    st_folium(
        m,
        width="stretch",
        height=750,
        key="peta_klaster"
    )

    CLUSTER_COLORS = {
    "Kelompok 1": "#1a5c1a",  # sangat tinggi
    "Kelompok 2": "#ffeb3b",  # tinggi
    "Kelompok 3": "#e53935",  # sedang
    "Kelompok 4": "#7b1fa2", 
    }

    # Pilihan sumbu Y
    col_y = st.radio(
        "Pilih sumbu y:",
        options=["Produksi_Ton", "Luas_Panen_Ha"],
        format_func=lambda x: "Produksi Padi (Ton)" if x == "Produksi_Ton" else "Luas Panen (Ha)",
        horizontal=True,  # tampil sejajar
    )

    # Label dinamis
    label_y = "Produksi (Ton)" if col_y == "Produksi_Ton" else "Luas Panen (Ha)"

    fig6 = go.Figure()

    for cluster_id in sorted(clust["Cluster_Baru"].unique()):
        df_c = clust[clust["Cluster_Baru"] == cluster_id]
        color = CLUSTER_COLORS.get(cluster_id, "#FFFFFF")

        fig6.add_trace(go.Scatter(
            x=df_c["Wilayah"],
            y=df_c[col_y],          # ← pakai variabel pilihan
            mode="markers+text",
            name=f"Kelompok {cluster_id}",
            text=df_c["Wilayah"],
            textposition="top center",
            textfont=dict(color=TEXT, size=10),
            marker=dict(
                color=color,
                size=12,
                line=dict(color="white", width=1.5)
            ),
            hovertemplate=(
                "<b>%{text}</b><br>"
                f"{label_y}: " + "%{customdata[0]}<br>"
                "Cluster: %{customdata[1]}<br>"
                "<extra></extra>"
            ),
            customdata=list(zip(
                [format_indo(v) for v in df_c[col_y]],   # ← ikut pilihan
                [f"Cluster {c}" for c in df_c["Cluster_Baru"]],
            )),
        ))

    fig6.update_layout(
        title=dict(
            text=f"Diagram Pencar {label_y} Kabupaten/Kota di Jawa Timur 2025",  # ← judul ikut pilihan
            x=0.5,
            xanchor="center",
            font=dict(color=TEXT, size=14),
        ),
        plot_bgcolor=AX,
        paper_bgcolor=BG,
        font=dict(color=TEXT),
        xaxis=dict(
            title="Kabupaten/Kota",
            type="category",
            title_font=dict(color=TEXT),
            tickfont=dict(color=TEXT, size=9),
            tickangle=-45,
            gridcolor="#333",
            color=TEXT,
        ),
        yaxis=dict(
            title=label_y,          # ← label Y ikut pilihan
            title_font=dict(color=TEXT),
            tickfont=dict(color=TEXT),
            gridcolor="#333",
            color=TEXT,
        ),
        legend=dict(
            font=dict(color=TEXT),
            bgcolor="rgba(0,0,0,0)",
            bordercolor="#444",
            borderwidth=1,
        ),
        height=800,
    )

    st.plotly_chart(fig6, use_container_width=True)

    c1, c2, = st.columns(2)
    with c1:
        html_c1 = (
            '<div style="background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #1a5c1a;">'
            '<div style="font-size:1.1rem; color:#4a6b4a; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">🗺️ Kelompok 1 🗺️</div>'
            '<hr style="border-color:#a5d6a7;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #1a5c1a;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range produksi padi:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">686.594 - 904.928 Ton</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #2d7a2d;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range luas panen:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">129.013 - 160.748 Ha</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #1a5c1a;">'
            '💡 Kabupaten dalam Kelompok Produksi Padi 1 merupakan daerah dengan produksi padi tertinggi di Jawa Timur. Tingginya produksi didukung oleh berbagai upaya, seperti penggunaan benih unggul dan pola tanam adaptif di Bojonegoro, percepatan tanam di Ngawi, program LTT, bantuan alsintan, asuransi petani, dan pelatihan di Lamongan, serta program OPLAH di Jember.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c1, unsafe_allow_html=True)
    with c2:
        html_c1 = (
            '<div style="background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #1a5c1a;">'
            '<div style="font-size:1.1rem; color:#4a6b4a; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">🗺️ Kelompok 2 🗺️</div>'
            '<hr style="border-color:#a5d6a7;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #1a5c1a;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range produksi padi:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">375.229- 592.002 Ton</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #2d7a2d;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range luas panen:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">62.003 - 96.992 Ha</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #1a5c1a;">'
            '💡 Kelompok ini terdiri dari kabupaten dengan tingkat produksi padi dan luas panen pada kategori menengah–tinggi, dengan produksi sebesar 375.229–592.002 ton dan luas panen 62.003–96.992 hektare. Tingginya produksi didukung oleh kondisi iklim dan curah hujan yang stabil di Jombang, penggunaan bibit unggul serta metode persemaian luar lahan di Ponorogo, dan penerapan Program Agrosolution di Banyuwangi yang membantu meningkatkan produktivitas pertanian.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c1, unsafe_allow_html=True)
    
    st.markdown("---")

    c1, c2, = st.columns(2)
    with c1:
        html_c1 = (
            '<div style="background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #1a5c1a;">'
            '<div style="font-size:1.1rem; color:#4a6b4a; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">🗺️ Kelompok 3 🗺️</div>'
            '<hr style="border-color:#a5d6a7;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #1a5c1a;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range produksi padi:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">131.384 - 312.544 Ton</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #2d7a2d;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range luas panen:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">24.130 - 56.112 Ha</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #1a5c1a;">'
            '💡 Kelompok ini terdiri dari kabupaten dengan tingkat produksi padi dan luas panen pada kategori sedang, dengan rentang produksi sebesar 131.384–312.544 ton dan luas panen 24.130–56.112 hektare. Produksi padi di kelompok ini didukung oleh upaya peningkatan sarana dan prasarana pertanian, seperti di Kabupaten Blitar. Namun, luas panen yang cenderung tidak terlalu besar menyebabkan jumlah produksi padi lebih rendah dibandingkan kelompok 1 dan 2.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c1, unsafe_allow_html=True)
    with c2:
        html_c1 = (
            '<div style="background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:12px; padding:1.2rem 1.5rem; border-left:5px solid #1a5c1a;">'
            '<div style="font-size:1.1rem; color:#4a6b4a; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; text-align:center;">🗺️ Kelompok 4 🗺️</div>'
            '<hr style="border-color:#a5d6a7;">'
            '<div style="display:flex; gap:0.8rem;">'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #1a5c1a;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range produksi padi:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">3.067 - 11.069 Ton</div>'
            '</div>'
            '<div style="flex:1; background:#ffffffaa; border-radius:8px; padding:0.6rem; border-left:3px solid #2d7a2d;">'
            '<div style="font-size:0.75rem; color:#4a6b4a; font-weight:700; text-align:center;">Range luas panen:</div>'
            '<div style="font-size:1.1rem; font-weight:800; color:#1a5c1a; text-align:center;">6.615 - 513 Ha</div>'
            '</div>'
            '</div>'
            '<div style="margin-top:0.8rem; background:#ffffffaa; border-radius:8px; padding:0.6rem; font-size:0.8rem; color:#2d3a2d; border-left:3px solid #1a5c1a;">'
            '💡 Kelompok ini terdiri dari wilayah dengan tingkat produksi padi dan luas panen relatif rendah, dengan produksi sebesar 3.067–11.069 ton dan luas panen 513–6.615 hektare. Kelompok ini didominasi wilayah perkotaan, seperti Surabaya, Malang, dan Kediri, yang memiliki keterbatasan lahan pertanian akibat urbanisasi dan dominasi lahan nonpertanian. Akibatnya, produksi padi di kelompok ini relatif lebih rendah dibandingkan daerah sentra pertanian, meskipun tetap berkontribusi terhadap ketahanan pangan lokal melalui pemanfaatan lahan yang tersedia.'
            '</div>'
            '</div>'
        )
        st.markdown(html_c1, unsafe_allow_html=True)

    klaster_order = ["Kelompok 1", "Kelompok 2", "Kelompok 3", "Kelompok 4"]
    klaster_colors = {"Kelompok 1": GREEN, "Kelompok 2": LGRN, "Kelompok 3": ORANGE, "Kelompok 4": RED}

    # Tabel per klaster
    st.subheader("📋 Daftar Wilayah per Klaster")
    selected_k = st.selectbox("Pilih Klaster:", klaster_order)
    df_k = clust[clust["Cluster_Baru"] == selected_k][["Wilayah", "Produksi_Ton", "Luas_Panen_Ha"]].reset_index(drop=True)  # ← ganti Kategori
    df_k["Produksi_Ton"] = df_k["Produksi_Ton"].apply(format_indo)  # ← pakai format_indo
    df_k["Luas_Panen_Ha"] = df_k["Luas_Panen_Ha"].apply(format_indo)
    df_k.columns = ["Wilayah", "Produksi (Ton GKG)", "Luas Panen (Ha)"]
    st.dataframe(df_k, use_container_width=True)
    st.markdown(
    "Sumber: "
    "[Infografis produksi padi dan luas panen padi Jatim 2025 oleh BPS Jatim](https://jatim.bps.go.id/id/pressrelease/2025/11/03/1521/pada-2025--luas-panen-padi-provinsi-jawa-timur-diperkirakan-sebesar-1-84-juta-hektare-dengan--produksi-padi-sekitar-10-53-juta-ton-gabah-kering-giling--gkg-.html), "
    "[Infografis produksi padi dan luas panen padi Jatim 2025 oleh OpenData Jatim](https://opendata.jatimprov.go.id/infografik/jawa-timur-konsisten-sebagai-lumbung-pangan-nasional-), "
    "[Data produksi padi berdasarkan Kab/Kota di Jatim 2025](https://jatim.bps.go.id/id/statistics-table/2/NDQ2IzI=/produksi-padi-jawa-timur--2025.html), "
    "[Hasil Clustering](https://github.com/ShivaAuliaN19/Analisis-Clustering-Produksi-Padi-di-Jawa-Timur), "
    )